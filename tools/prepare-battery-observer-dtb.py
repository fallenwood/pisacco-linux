#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Prepare non-deployable observer DTB candidates offline; never phone I/O or activation."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess

from fdt import header, nodes

ROOT = Path(__file__).resolve().parents[1]
RELEASE = '7.3.1-picasso-wifi2'
BUS = '/soc@0/spmi@c440000'
PARENT = BUS + '/pmic@2'
CHILD = PARENT + '/observer@4800'
SOURCE = ROOT / 'dts/sm7250-xiaomi-picasso-battery-observe.dtso'
TOOLS = ROOT / 'out/pon-731/build/kbuild/scripts/dtc'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def stringlist(raw):
    require(isinstance(raw, bytes) and raw.endswith(b'\0'), 'Malformed DT string list')
    return raw[:-1].split(b'\0')


def strict_tree(blob):
    h = header(blob)
    require(h[1] == len(blob) and len(blob) <= 4 * 1024 * 1024, 'One exact bounded DTB required')
    start, entries = h[4], []
    pos = start
    while pos + 16 <= h[1] and len(entries) < 4096:
        address, size = struct.unpack_from('>QQ', blob, pos)
        pos += 16
        if not address and not size:
            break
        require(size and address + size <= 2**64, 'Invalid DT reservation')
        entries.append((address, size))
    else:
        raise ValueError('Missing bounded reservation terminator')
    ranges = sorted(((0, 40), (start, pos), (h[2], h[2] + h[9]), (h[3], h[3] + h[8])))
    require(all(a[1] <= b[0] for a, b in zip(ranges, ranges[1:])), 'Overlapping DT blocks')
    return nodes(blob), {'version': h[5], 'last_compatible_version': h[6],
                         'boot_cpuid_phys': h[7], 'reservations': entries}


def available(tree, path):
    while True:
        if tree[path].get('status', b'okay\0') not in (b'okay\0', b'ok\0'):
            return False
        if path == '/':
            return True
        path = path.rsplit('/', 1)[0] or '/'


def validate_baseline(blob, manifest):
    build = manifest['build']
    require(build['kernel_release'] == RELEASE and build['fdt_sha256'] == digest(blob),
            'Baseline runtime build/DTB binding differs')
    tree, metadata = strict_tree(blob)
    require(b'xiaomi,picasso' in stringlist(tree['/'].get('compatible', b'')), 'Wrong board')
    matches = [p for p, props in tree.items()
               if b'qcom,spmi-pmic-arb' in stringlist(props.get('compatible', b'\0'))]
    require(matches == [BUS] and available(tree, BUS), 'Expected unique available SPMI bus required')
    require(tree[BUS].get('#address-cells') == struct.pack('>I', 2) and
            tree[BUS].get('#size-cells') == struct.pack('>I', 0), 'Different SPMI cells')
    require(PARENT not in tree and CHILD not in tree, 'Observer/parent path already exists')
    for path, props in tree.items():
        if path.rsplit('/', 1)[0] != BUS:
            continue
        raw = props.get('reg', b'')
        require(len(raw) == 8, 'Ambiguous existing SPMI child address')
        sid, address_type = struct.unpack('>II', raw)
        require(address_type == 0 and sid not in (2, 3), 'Existing SID2/3 conflicts; never activate its children')
    return tree, metadata


def expected_nodes(enabled=False):
    status = b'okay\0' if enabled else b'disabled\0'
    return {
        PARENT: {'compatible': b'qcom,pm7250b\0qcom,spmi-pmic\0', 'reg': struct.pack('>II', 2, 0),
                 '#address-cells': struct.pack('>I', 1), '#size-cells': struct.pack('>I', 0), 'status': status},
        CHILD: {'compatible': b'xiaomi,picasso-pm7250b-observe\0', 'reg': struct.pack('>I', 0x4800),
                'xiaomi,diagnostic-read-only': b'', 'status': status},
    }


def validate_delta(before, after, old_metadata, new_metadata, enabled=False):
    additions = expected_nodes(enabled)
    require(old_metadata == new_metadata, 'DT header/boot CPU/reservation map changed')
    require(set(after) == set(before) | set(additions), 'Unexpected DT node addition/removal')
    require([p for p in after if p in before] == list(before), 'Existing DT node order changed')
    require(all(after.get(p) == props for p, props in before.items()), 'Existing DT property changed')
    require(all(after[p] == props for p, props in additions.items()), 'Unapproved PMIC/observer property or child')


def validate_observer_receipt(receipt):
    require(receipt['kind'] == 'observer' and receipt['kernel_release'] == RELEASE and
            receipt['status'] == 'built_offline_dependency_blocked_not_loaded_or_hardware_tested' and
            receipt['built_in_exports_verified'] is True and receipt['ABI_reference_unchanged'] is True and
            receipt['readonly_diagnostic_register_path_implemented'] is True and
            receipt['observer_default_permission'] is False and receipt['phone_IO_or_installation'] is False,
            'Reviewed offline observer receipt required')
    module = protected_path(Path(receipt['module_file']))
    require(digest(module.read_bytes()) == receipt['module_sha256'], 'Observer module differs')
    sources = receipt['source_sha256']
    require(set(sources) == {'pm7250b-observe.h', 'picasso-pm7250b-observe.c'}, 'Observer source set differs')
    for name, sha in sources.items():
        require(digest((ROOT / 'kernel/battery' / name).read_bytes()) == sha, 'Observer source changed')
    require(digest((ROOT / 'tools/build-battery75.py').read_bytes()) == receipt['build_tool_sha256'],
            'Observer build tool changed')
    return module


def protected_path(path):
    path = (ROOT / path).resolve() if not path.is_absolute() else path.resolve()
    require(path.is_relative_to(ROOT / 'out') and path != ROOT / 'out', 'Protected repository out/ path required')
    return path


def prepare(base_path, runtime_path, observer_path, output):
    base_path, runtime_path, observer_path, output = [protected_path(p) for p in
                                                      (base_path, runtime_path, observer_path, output)]
    blob = base_path.read_bytes()
    runtime_bytes = runtime_path.read_bytes()
    runtime = json.loads(runtime_bytes)
    before, old_metadata = validate_baseline(blob, runtime)
    observer_bytes = observer_path.read_bytes()
    module = validate_observer_receipt(json.loads(observer_bytes))
    source = SOURCE.read_text()
    require(source.count('status = "disabled";') == 2, 'Inert overlay template differs')
    require(f'target-path = "{BUS}";' in source, 'Overlay target differs')
    require(all((TOOLS / f).is_file() for f in ('dtc', 'fdtoverlay')), 'Existing host dtc/fdtoverlay required')
    output.mkdir(mode=0o700)
    (output / 'baseline.dtb').write_bytes(blob)
    (output / 'baseline-runtime-manifest.json').write_bytes(runtime_bytes)
    (output / 'observer-build-manifest.json').write_bytes(observer_bytes)
    candidates = {}
    for name, enabled in (('inert', False), ('identity-bound', True)):
        # Enabled variant only prepares a future candidate. Never emits consent,
        # loads the module, or overrides its immutable default read denial.
        text = source.replace('status = "disabled";', 'status = "okay";') if enabled else source
        dts, dtbo, dtb = [output / (name + suffix) for suffix in ('.dtso', '.dtbo', '.dtb')]
        dts.write_text(text)
        with (output / (name + '-dtc.log')).open('w') as log:
            subprocess.run([str(TOOLS / 'dtc'), '-I', 'dts', '-O', 'dtb', '-o', str(dtbo), str(dts)],
                           stdout=log, stderr=log, check=True)
            subprocess.run([str(TOOLS / 'fdtoverlay'), '-i', str(output / 'baseline.dtb'),
                            '-o', str(dtb), str(dtbo)], stdout=log, stderr=log, check=True)
        after, new_metadata = strict_tree(dtb.read_bytes())
        validate_delta(before, after, old_metadata, new_metadata, enabled)
        candidates[name] = {'dtb_sha256': digest(dtb.read_bytes()), 'dtb_file': str(dtb.relative_to(ROOT)),
                            'added_nodes': sorted(expected_nodes(enabled)), 'existing_nodes_properties_unchanged': True,
                            'boot_CPU_header_and_reservation_map_unchanged': True,
                            'new_parent_and_child_enabled': enabled,
                            'new_parent_probe_reads_identity_if_booted': enabled,
                            'observer_read_permission': False}
    receipt = {
        'status': 'offline_DTB_candidates_only_not_bootable_with_existing_authorization_not_deployable',
        'kernel_release': RELEASE, 'baseline_DTB_sha256': digest(blob),
        'baseline_runtime_manifest_sha256': digest(runtime_bytes),
        'observer_build_manifest_sha256': digest(observer_bytes),
        'observer_module_file': str(module.relative_to(ROOT)), 'observer_module_sha256': digest(module.read_bytes()),
        'overlay_source_sha256': digest(SOURCE.read_bytes()), 'preparer_sha256': digest(Path(__file__).read_bytes()),
        'host_tool_sha256': {f: digest((TOOLS / f).read_bytes()) for f in ('dtc', 'fdtoverlay')},
        'candidates': candidates,
        'native_software_passive40_critical110_screen_WLAN65_policies_not_modified': True,
        'ADC_PON_RTC_GPIO_USB_TypeC_regulator_IRQ_charger_nodes_added': False,
        'charger_writes_calibrated_SOC_or75percent_control_implemented': False,
        'runtime_manifests_FDT_pins_probation_proofs_and_consent_rebound': False,
        'parent_generic_fallback_in_current_kernel_SID2_identity_checked_by_observer': True,
        'independent_PID1_lease_watchdog_cleanup_and_temperature_gates_implemented_here': False,
        'phone_IO_installation_boot_flash_NV_or_PM_register_access': False,
        'hardware_sampling_or_boot_permission': False,
        'remaining_before_any_device_use': [
            'Separately explicit bounded identity/diagnostic-only boot and sampling authorization; no PON/RTC/charger writes',
            'Reviewed boot/root/rollback plan and new FDT-bound runtime assets, activation, probation and consent',
            'Preserve closed RF/NV lifecycle before any authorized reboot; never delete live dirty state',
            'Independent PID1 deadline/lease/cleanup and original passive40/critical110/screen-WLAN65 protections',
            'Durable one-attempt record independent of module reload; unknown measurement age remains unknown',
        ],
    }
    (output / 'manifest.json').write_text(json.dumps(receipt, indent=2) + '\n')
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-dtb', type=Path, required=True, help='Existing accepted historical DTB under out/')
    parser.add_argument('--runtime-manifest', type=Path, required=True, help='Matching archived runtime manifest under out/')
    parser.add_argument('--observer-manifest', type=Path, required=True, help='Existing reviewed matching-ABI observer manifest')
    parser.add_argument('--output', type=Path, required=True, help='New exclusive protected directory under out/')
    args = parser.parse_args()
    os.umask(0o077)
    prepare(args.base_dtb, args.runtime_manifest, args.observer_manifest, args.output)
    print('Two offline DTB candidates verified; no phone operations, boot/sampling consent or active75% cap.')


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Build an opt-in battery facade or read-only observer against a genuine7.3.1 ABI, offline."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
RELEASE = '7.3.1-picasso-wifi2'
FORBIDDEN = ('regmap', 'spmi', 'iio', 'irq', 'reboot', 'poweroff', 'power_off', 'restart',
             'kernel_write', 'filp_open', 'gpio', 'request_firmware')
REQUIRED = {'power_supply_get_property', 'power_supply_set_property',
            'devm_power_supply_get_by_reference', 'devm_power_supply_register',
            'device_link_add', 'device_is_bound'}
OBSERVER_REQUIRED = {'regmap_read', 'regmap_bulk_read', 'dev_get_regmap',
                     'device_is_bound', 'qcom_pmic_get'}
OBSERVER_ALLOWED = OBSERVER_REQUIRED | {
    '__dev_fwnode', '__platform_driver_register', '__stack_chk_fail',
    'devm_kmalloc', 'devm_device_add_group', 'devm_device_add_groups',
    'mutex_trylock', 'mutex_unlock', '__mutex_init', 'mutex_init_generic',
    'param_ops_bool', 'ktime_get_with_offset',
    'of_device_is_compatible', 'of_machine_compatible_match', 'of_property_read_bool',
    'of_property_read_variable_u32_array', 'platform_driver_unregister',
    'sysfs_emit', 'strcmp', 'memcmp', '__memcpy', '__memset',
}


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def check_symbols(symbols, kind='facade'):
    if kind == 'observer':
        if not OBSERVER_REQUIRED <= symbols or symbols - OBSERVER_ALLOWED:
            raise ValueError('Unexpected/missing read-only observer import: ' +
                             ', '.join(sorted(symbols - OBSERVER_ALLOWED)))
        return
    if kind != 'facade' or not REQUIRED <= symbols:
        raise ValueError('Missing backend/supplier API')
    bad = {s for s in symbols if any(word in s.lower() for word in FORBIDDEN)}
    if bad:
        raise ValueError('Unexpected raw hardware/power/file import: ' + ', '.join(sorted(bad)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--kbuild', type=Path, required=True, help='Reviewed complete ABI-reference build under out/')
    parser.add_argument('--reference-config', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True, help='New exclusive directory under out/')
    parser.add_argument('--kind', choices=('facade', 'observer'), default='facade')
    args = parser.parse_args()
    os.umask(0o077)
    kb, out, reference = args.kbuild.resolve(), args.output.resolve(), args.reference_config.resolve()
    if (not kb.is_relative_to(ROOT / 'out') or not out.is_relative_to(ROOT / 'out')
            or not reference.is_relative_to(ROOT)):
        parser.error('Build inputs/output must stay in this repository; builds under out/')
    if not (kb / 'vmlinux.o').is_file() or not (kb / 'vmlinux.symvers').is_file():
        raise ValueError('Genuine complete built-in export table required')
    spec = importlib.util.spec_from_file_location('native_config_check', ROOT / 'tools/build-pon731.py')
    config_check = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(config_check)
    config_check.check_config(reference.read_text(), (kb / '.config').read_text())
    if (kb / 'include/config/kernel.release').read_text().strip() != RELEASE:
        raise ValueError('Wrong kernel release')
    if digest(kb / 'Module.symvers') != digest(kb / 'vmlinux.symvers'):
        raise ValueError('Module export table is not the genuine built-in ABI table')
    version = subprocess.check_output(['clang', '--version'], text=True).splitlines()[0]
    if 'clang version 22.1.8 ' not in version:
        raise ValueError('Matching clang22.1.8 required')
    source = ROOT / 'src/linux-7.3.1'
    archive = ROOT / 'downloads/linux-7.3.1.tar.xz'
    pinned = json.loads((ROOT / 'sources-7.3.1.json').read_text())
    expected = next(d['sha256'] for d in pinned['downloads'] if d['file'] == archive.name)
    if digest(archive) != expected:
        raise ValueError('Source archive pin differs')
    series = ROOT / 'kernel/patches/7.3/series'
    patches = {name: digest(series.parent / name) for name in series.read_text().splitlines()
               if name and not name.startswith('#')}
    if json.loads((source / '.picasso-source.json').read_text()) != {'kernel_version': '7.3.1', 'patches': patches}:
        raise ValueError('Prepared source patch receipt differs')
    env = dict(os.environ, KBUILD_BUILD_USER='offline', KBUILD_BUILD_HOST='offline')
    for key in ('KBUILD_MODPOST_WARN', 'KBUILD_EXTRA_SYMBOLS', 'KBUILD_NSDEPS',
                'KCFLAGS', 'KCPPFLAGS', 'CFLAGS_MODULE', 'KCONFIG_CONFIG',
                'KCONFIG_ALLCONFIG', 'MAKEFLAGS', 'MFLAGS'):
        if env.get(key):
            raise ValueError('Unreviewed build override: ' + key)
    watched = {n: digest(kb / n) for n in ('.config', 'Module.symvers', 'vmlinux.symvers',
                                          'include/generated/autoconf.h', 'include/config/kernel.release')}
    out.mkdir(mode=0o700)
    stage = out / 'module'
    stage.mkdir()
    module_name = 'picasso-battery75' if args.kind == 'facade' else 'picasso-pm7250b-observe'
    header = 'battery75-policy.h' if args.kind == 'facade' else 'pm7250b-observe.h'
    files = (header, module_name + '.c')
    (stage / 'Makefile').write_text('obj-m += ' + module_name + '.o\n')
    for name in files:
        shutil.copyfile(ROOT / 'kernel/battery' / name, stage / name)
    subprocess.run(['make', '-s', '-C', str(source), 'O=' + str(kb),
                    'ARCH=arm64', 'LLVM=1', 'LOCALVERSION=', '-j4',
                    'M=' + str(stage), 'modules'], env=env, check=True)
    if watched != {n: digest(kb / n) for n in watched}:
        raise ValueError('ABI-reference files changed')
    module = stage / (module_name + '.ko')
    vermagic = subprocess.check_output(['modinfo', '-F', 'vermagic', str(module)], text=True).strip()
    if vermagic != RELEASE + ' SMP preempt mod_unload aarch64':
        raise ValueError('Module ABI differs')
    undefined = subprocess.check_output(['llvm-nm', '-u', str(module)], text=True)
    symbols = {line.split()[-1] for line in undefined.splitlines() if line.strip()}
    check_symbols(symbols, args.kind)
    exports = {line.split()[1] for line in (kb / 'vmlinux.symvers').read_text().splitlines()}
    if symbols - exports:
        raise ValueError('Import absent from real built-in exports')
    receipt = {'status': 'built_offline_dependency_blocked_not_loaded_or_hardware_tested',
               'kernel_release': RELEASE, 'vermagic': vermagic, 'compiler': version,
               'kind': args.kind,
               'module_file': str(module.relative_to(ROOT)), 'module_sha256': digest(module),
               'source_sha256': {n: digest(stage / n) for n in files},
               'generated_makefile_sha256': digest(stage / 'Makefile'),
               'build_tool_sha256': digest(Path(__file__)),
               'undefined_symbols': sorted(symbols), 'built_in_exports_verified': True,
               'ABI_reference_unchanged': True, 'phone_IO_or_installation': False,
               'native_charge_limit_active': False,
               'QG_SMB5_hardware_backends_implemented_by_this_module': False,
               'readonly_diagnostic_register_path_implemented': args.kind == 'observer',
               'observer_default_permission': False,
               'battery_SOC_calibration_or_charger_control_implemented': False}
    (out / 'manifest.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps(receipt, indent=2))


if __name__ == '__main__':
    main()

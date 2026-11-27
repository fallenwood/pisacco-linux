import copy
import importlib.util
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
spec = importlib.util.spec_from_file_location('observer_dtb', ROOT / 'tools/prepare-battery-observer-dtb.py')
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)


class DTBPolicyTests(unittest.TestCase):
    def setUp(self):
        self.before = {
            '/': {'compatible': b'xiaomi,picasso\0qcom,sm7250\0'},
            '/soc@0': {},
            tool.BUS: {'compatible': b'qcom,spmi-pmic-arb\0', '#address-cells': struct.pack('>I', 2),
                       '#size-cells': struct.pack('>I', 0)},
            tool.BUS + '/pmic@0': {'reg': struct.pack('>II', 0, 0)},
            tool.BUS + '/pmic@0/pon@800': {'reg': struct.pack('>I', 0x800)},
            '/thermal-zones': {},
            '/thermal-zones/test': {'type': b'critical\0', 'temperature': struct.pack('>I', 110000)},
        }
        self.metadata = {'version': 17, 'last_compatible_version': 16,
                         'boot_cpuid_phys': 0, 'reservations': [(0x80000000, 0x1000)]}
        self.after = copy.deepcopy(self.before)
        self.after.update(tool.expected_nodes())

    def validate(self, enabled=False):
        tool.validate_delta(self.before, self.after, self.metadata, self.metadata, enabled)

    def test_exact_inert_two_node_delta(self):
        self.validate()
        self.assertEqual(self.after[tool.PARENT]['status'], b'disabled\0')
        self.assertEqual(self.after[tool.CHILD]['status'], b'disabled\0')

    def test_identity_bound_variant_is_not_mistaken_for_inert(self):
        self.after.update(tool.expected_nodes(True))
        self.validate(True)
        with self.assertRaises(ValueError):
            self.validate()

    def test_existing_screen_wifi_memory_thermal_or_PON_property_edit_rejected(self):
        for path in self.before:
            with self.subTest(path=path):
                self.after = copy.deepcopy(self.before)
                self.after.update(tool.expected_nodes())
                self.after[path]['unsafe-change'] = b'1'
                with self.assertRaises(ValueError):
                    self.validate()

    def test_existing_node_removal_or_reordering_rejected(self):
        del self.after[tool.BUS + '/pmic@0/pon@800']
        with self.assertRaises(ValueError):
            self.validate()
        self.after = dict(reversed(list(self.before.items())))
        self.after.update(tool.expected_nodes())
        with self.assertRaises(ValueError):
            self.validate()

    def test_ADC_PON_RTC_regulator_charger_child_or_property_rejected(self):
        for name in ('adc@3100', 'pon@800', 'rtc@6000', 'charger@1000', 'regulator@1100'):
            self.after = copy.deepcopy(self.before)
            self.after.update(tool.expected_nodes())
            self.after[tool.PARENT + '/' + name] = {'status': b'okay\0'}
            with self.assertRaises(ValueError):
                self.validate()
        self.after = copy.deepcopy(self.before)
        self.after.update(tool.expected_nodes())
        self.after[tool.CHILD]['interrupts'] = struct.pack('>I', 1)
        with self.assertRaises(ValueError):
            self.validate()

    def test_boot_CPU_header_and_reservation_map_changes_rejected(self):
        for key in self.metadata:
            altered = copy.deepcopy(self.metadata)
            altered[key] = [] if key == 'reservations' else 9
            with self.assertRaises(ValueError):
                tool.validate_delta(self.before, self.after, self.metadata, altered)

    def test_disabled_ancestor_is_not_implicitly_enabled(self):
        self.assertTrue(tool.available(self.before, tool.BUS))
        self.before['/soc@0']['status'] = b'disabled\0'
        self.assertFalse(tool.available(self.before, tool.BUS))

    def test_string_lists_and_protected_output_boundaries(self):
        with self.assertRaises(ValueError):
            tool.stringlist(b'xiaomi,picasso')
        for path in (ROOT, ROOT / 'out', ROOT / 'README.md', ROOT / 'out/../../unsafe'):
            with self.assertRaises(ValueError):
                tool.protected_path(path)


@unittest.skipUnless((tool.TOOLS / 'dtc').is_file() and (tool.TOOLS / 'fdtoverlay').is_file(),
                     'Reviewed host dtc/fdtoverlay unavailable')
class RealOverlayTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.dts = '''/dts-v1/;
/memreserve/ 0x80000000 0x1000;
/ {
 compatible = "xiaomi,picasso", "qcom,sm7250";
 #address-cells = <2>; #size-cells = <2>;
 reserved-memory { #address-cells=<2>; #size-cells=<2>; ranges;
  fixture@80000000 { reg=<0 0x80000000 0 0x1000>; no-map; };
 };
 chosen { fixture = "sanitized-example-retain-exactly"; };
 thermal-zones { cpu0-thermal { trips {
  passive { type="passive"; temperature=<90000>; };
  critical { type="critical"; temperature=<110000>; };
 }; }; };
 soc@0 { #address-cells=<2>; #size-cells=<2>; ranges;
  spmi@c440000 { compatible="qcom,spmi-pmic-arb"; reg=<0 0xc440000 0 0x1000>;
   #address-cells=<2>; #size-cells=<0>;
   pmic@0 { reg=<0 0>; #address-cells=<1>; #size-cells=<0>;
    pon@800 { reg=<0x800>; fixture="unchanged-existing-PON-no-new-PON"; };
   };
  };
 };
};'''
        self.blob = self.compile(self.dts, 'base')
        self.runtime = {'build': {'kernel_release': tool.RELEASE, 'fdt_sha256': tool.digest(self.blob)}}

    def tearDown(self):
        self.temp.cleanup()

    def compile(self, text, name):
        src, dst = self.root / (name + '.dts'), self.root / (name + '.dtb')
        src.write_text(text)
        subprocess.run([str(tool.TOOLS / 'dtc'), '-I', 'dts', '-O', 'dtb', '-o', str(dst), str(src)],
                       check=True, capture_output=True)
        return dst.read_bytes()

    def test_real_libfdt_overlay_preserves_every_existing_property_and_reservation(self):
        before, old_metadata = tool.validate_baseline(self.blob, self.runtime)
        source = tool.SOURCE.read_text()
        for name, enabled in (('inert', False), ('identity', True)):
            dtbo = self.root / (name + '.dtb')
            self.compile(source.replace('status = "disabled";', 'status = "okay";') if enabled else source, name)
            dst = self.root / (name + '-applied.dtb')
            subprocess.run([str(tool.TOOLS / 'fdtoverlay'), '-i', str(self.root / 'base.dtb'),
                            '-o', str(dst), str(dtbo)], check=True, capture_output=True)
            after, metadata = tool.strict_tree(dst.read_bytes())
            tool.validate_delta(before, after, old_metadata, metadata, enabled)
            self.assertEqual(len(after) - len(before), 2)
            self.assertEqual(after['/chosen'], before['/chosen'])

    def test_bad_board_baseline_hash_kernel_or_bus_cells_rejected(self):
        cases = [('"xiaomi,picasso"', '"xiaomi,other"'),
                 ('spmi@c440000', 'spmi@c450000'),
                 ('#address-cells=<2>; #size-cells=<0>;', '#address-cells=<1>; #size-cells=<0>;')]
        for old, new in cases:
            blob = self.compile(self.dts.replace(old, new), 'bad')
            r = {'build': {'kernel_release': tool.RELEASE, 'fdt_sha256': tool.digest(blob)}}
            with self.assertRaises(ValueError):
                tool.validate_baseline(blob, r)
        for field in ('kernel_release', 'fdt_sha256'):
            bad = copy.deepcopy(self.runtime)
            bad['build'][field] = 'wrong'
            with self.assertRaises(ValueError):
                tool.validate_baseline(self.blob, bad)

    def test_existing_SID2_3_conflict_even_when_disabled_rejected(self):
        for sid in (2, 3):
            text = self.dts.replace('pmic@0 { reg=<0 0>;', f'pmic@{sid:x} {{ reg=<{sid} 0>; status="disabled";')
            blob = self.compile(text, 'conflict')
            r = {'build': {'kernel_release': tool.RELEASE, 'fdt_sha256': tool.digest(blob)}}
            with self.assertRaises(ValueError):
                tool.validate_baseline(blob, r)

    def test_duplicate_bus_or_disabled_parent_rejected(self):
        cases = [self.dts.replace('soc@0 { #address', 'soc@0 { status="disabled"; #address'),
                 self.dts.replace('chosen { fixture', 'other-bus { compatible="qcom,spmi-pmic-arb"; }; chosen { fixture')]
        for text in cases:
            blob = self.compile(text, 'bad-bus')
            r = {'build': {'kernel_release': tool.RELEASE, 'fdt_sha256': tool.digest(blob)}}
            with self.assertRaises(ValueError):
                tool.validate_baseline(blob, r)

    def test_concatenated_or_overlapping_FDT_rejected(self):
        with self.assertRaises(ValueError):
            tool.strict_tree(self.blob + self.blob)
        bad = bytearray(self.blob)
        struct.pack_into('>I', bad, 12, struct.unpack_from('>I', bad, 8)[0])
        with self.assertRaises(ValueError):
            tool.strict_tree(bytes(bad))

    def test_output_exclusive_and_no_consent_full_preparer(self):
        # Entirely synthetic protected tree. Never operates phone/private assets.
        (self.root / 'out').mkdir()
        for name in ('kernel/battery', 'tools'):
            (self.root / name).mkdir(parents=True)
        for name in ('pm7250b-observe.h', 'picasso-pm7250b-observe.c'):
            (self.root / 'kernel/battery' / name).write_text('synthetic fixture')
        (self.root / 'tools/build-battery75.py').write_text('synthetic fixture')
        module = self.root / 'out/observer.ko'
        module.write_bytes(b'synthetic-not-a-real-module')
        receipt = {'kind': 'observer', 'kernel_release': tool.RELEASE,
                   'status': 'built_offline_dependency_blocked_not_loaded_or_hardware_tested',
                   'built_in_exports_verified': True, 'ABI_reference_unchanged': True,
                   'readonly_diagnostic_register_path_implemented': True, 'observer_default_permission': False,
                   'phone_IO_or_installation': False, 'module_file': 'out/observer.ko',
                   'module_sha256': tool.digest(module.read_bytes()),
                   'source_sha256': {n: tool.digest(b'synthetic fixture') for n in
                                    ('pm7250b-observe.h', 'picasso-pm7250b-observe.c')},
                   'build_tool_sha256': tool.digest(b'synthetic fixture')}
        for name, data in (('base.dtb', self.blob), ('runtime.json', json.dumps(self.runtime).encode()),
                           ('observer.json', json.dumps(receipt).encode())):
            (self.root / 'out' / name).write_bytes(data)
        with patch.object(tool, 'ROOT', self.root):
            r = tool.prepare(Path('out/base.dtb'), Path('out/runtime.json'), Path('out/observer.json'), Path('out/new'))
            self.assertFalse(r['hardware_sampling_or_boot_permission'])
            self.assertFalse(r['runtime_manifests_FDT_pins_probation_proofs_and_consent_rebound'])
            self.assertFalse(r['phone_IO_installation_boot_flash_NV_or_PM_register_access'])
            self.assertFalse(r['candidates']['inert']['new_parent_probe_reads_identity_if_booted'])
            self.assertTrue(r['candidates']['identity-bound']['new_parent_probe_reads_identity_if_booted'])
            with self.assertRaises(FileExistsError):
                tool.prepare(Path('out/base.dtb'), Path('out/runtime.json'), Path('out/observer.json'), Path('out/new'))
            for field in ('kind', 'kernel_release', 'module_sha256', 'observer_default_permission'):
                bad = copy.deepcopy(receipt)
                bad[field] = 'wrong'
                with self.assertRaises(ValueError):
                    tool.validate_observer_receipt(bad)


if __name__ == '__main__':
    unittest.main()

import ctypes
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


STATUS = load('battery_status', ROOT / 'tools/battery-status.py')
BUILD = load('battery_builder', ROOT / 'tools/build-battery75.py')


class LimitPolicyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Compile the actual policy used by the kernel, not a Python copy.
        cls.tmp = tempfile.TemporaryDirectory()
        root = Path(cls.tmp.name)
        source = root / 'policy-test.c'
        source.write_text('''
#include "battery75-policy.h"
struct state { int existing, actual, read1_error, write_error, read2_error;
               int reads, writes, written; };
static int read_limit(void *p, int *value) {
 struct state *s=p; s->reads++;
 if (s->reads==1) { *value=s->existing; return s->read1_error; }
 *value=s->actual; return s->read2_error;
}
static int write_limit(void *p, int value) {
 struct state *s=p; s->writes++; s->written=value; return s->write_error;
}
int apply(struct state *s) {
 const struct battery75_limit_ops ops={read_limit,write_limit};
 return battery75_apply_limit(&ops,s);
}
int capacity_valid(int p) { return battery75_capacity_valid(p); }
int current_valid(int p) { return battery75_current_valid(p); }
int voltage_valid(int p) { return battery75_voltage_valid(p); }
long long power(int v, int i) { return battery75_power_uw(v,i); }
''')
        subprocess.run(['cc', '-std=c11', '-Wall', '-Wextra', '-Werror', '-fPIC',
                        '-shared', '-I', str(ROOT / 'kernel/battery'), str(source),
                        '-o', str(root / 'policy.so')], check=True, capture_output=True)
        cls.lib = ctypes.CDLL(str(root / 'policy.so'))
        cls.lib.power.argtypes = [ctypes.c_int, ctypes.c_int]
        cls.lib.power.restype = ctypes.c_longlong

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    class State(ctypes.Structure):
        _fields_ = [(n, ctypes.c_int) for n in ('existing', 'actual', 'read1_error',
                    'write_error', 'read2_error', 'reads', 'writes', 'written')]

    def apply(self, existing=100, actual=75, **errors):
        state = self.State(existing=existing, actual=actual, **errors)
        return self.lib.apply(ctypes.byref(state)), state

    def test_lowers_to75_once_with_readback(self):
        rc, s = self.apply()
        self.assertEqual((rc, s.writes, s.written, s.reads), (0, 1, 75, 2))

    def test_preserves_stricter_existing_limit(self):
        for existing in (1, 60, 74, 75):
            rc, s = self.apply(existing, existing)
            self.assertEqual((rc, s.writes, s.reads), (0, 0, 2))

    def test_invalid_or_ambiguous_backend_values_never_write(self):
        for existing in (-1, 0, 101, 2147483647):
            rc, s = self.apply(existing)
            self.assertEqual((rc, s.writes, s.reads), (-22, 0, 1))

    def test_first_read_failure_never_writes(self):
        rc, s = self.apply(read1_error=-19)
        self.assertEqual((rc, s.writes, s.reads), (-19, 0, 1))

    def test_write_failure_has_no_retry_or_restore(self):
        rc, s = self.apply(write_error=-5)
        self.assertEqual((rc, s.writes, s.written, s.reads), (-5, 1, 75, 1))

    def test_failed_readback_never_restores100(self):
        for actual in (0, -1, 76, 100):
            rc, s = self.apply(actual=actual)
            self.assertEqual((rc, s.writes, s.written), (-5, 1, 75))
        rc, s = self.apply(read2_error=-110)
        self.assertEqual((rc, s.writes, s.written), (-110, 1, 75))

    def test_even_stricter_readback_accepted_but_raise_rejected(self):
        self.assertEqual(self.apply(actual=60)[0], 0)
        self.assertEqual(self.apply(60, 61)[0], -5)

    def test_full_capacity_and_signed_power_not_overflowed(self):
        for p in (0, 75, 100):
            self.assertEqual(self.lib.capacity_valid(p), 1)
        for p in (-1, 101):
            self.assertEqual(self.lib.capacity_valid(p), 0)
        self.assertEqual(self.lib.power(4000000, 1000000), 4000000)
        self.assertEqual(self.lib.power(4000000, -1000000), -4000000)
        self.assertEqual(self.lib.power(5500000, 10000000), 55000000)
        self.assertEqual(self.lib.current_valid(-2147483648), 0)
        self.assertEqual(self.lib.voltage_valid(0), 0)


class StatusTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def battery(self, name='battery', **values):
        p = self.root / name
        p.mkdir(exist_ok=True)
        for key, value in {'type': 'Battery', **values}.items():
            (p / key).write_text(str(value))
        return p

    def test_no_provider_has_no_soc_voltage_or_limit_claim(self):
        r = STATUS.collect(self.root)
        self.assertFalse(r['available'])
        self.assertIsNone(r['remaining_percent'])
        self.assertIsNone(r['voltage_v'])
        self.assertIsNone(r['maximum75_reported_by_backend'])
        self.assertIn('unavailable', STATUS.human(r).lower())

    def test_charging_units_net_power_and_estimate(self):
        self.battery(status='Charging', capacity=50, voltage_now=4000000,
                     current_now=1000000, temp=250, charge_full=4000000,
                     charge_control_end_threshold=75)
        r = STATUS.collect(self.root)
        self.assertEqual((r['voltage_v'], r['current_ma'], r['temperature_c']), (4, 1000, 25))
        self.assertEqual((r['charging_speed_w'], r['constant_current_estimate_to_limit_seconds']), (4, 3600))
        self.assertTrue(r['maximum75_reported_by_backend'])
        self.assertFalse(r['physical_charge_limit_verified_by_this_tool'])

    def test_discharging_not_charging_speed(self):
        self.battery(status='Discharging', voltage_now=4000000, current_now=-500000)
        r = STATUS.collect(self.root)
        self.assertEqual(r['battery_net_power_w'], -2)
        self.assertIsNone(r['charging_speed_ma'])
        self.assertIsNone(r['constant_current_estimate_to_limit_seconds'])

    def test_zero_current_no_division_by_zero_or_fabricated_eta(self):
        self.battery(status='Charging', current_now=0, capacity=74,
                     charge_control_end_threshold=75, charge_full=4000000)
        self.assertIsNone(STATUS.collect(self.root)['constant_current_estimate_to_limit_seconds'])

    def test_no_soc_from_voltage_or_adapter_supply(self):
        self.battery(voltage_now=4250000)
        r = STATUS.collect(self.root)
        self.assertIsNone(r['remaining_percent'])
        self.assertFalse(r['soc_estimated_from_voltage'])
        self.battery('usb', type='USB', voltage_now=5000000)
        with self.assertRaises(ValueError):
            STATUS.collect(self.root, 'usb')

    def test_missing_bad_or_failed_fields_remain_unknown(self):
        self.battery(capacity=101, voltage_now=0, current_now=-2147483648,
                     charge_control_end_threshold=0, temp='not numeric')
        r = STATUS.collect(self.root)
        self.assertIsNone(r['remaining_percent'])
        self.assertIsNone(r['charging_speed_w'])
        self.assertIsNone(r['maximum75_reported_by_backend'])
        self.assertIn('capacity', r['unsupported_or_failed_fields'])

    def test_wrong_current_sign_is_not_silently_flipped(self):
        self.battery(status='Charging', current_now=-1000000, voltage_now=4000000)
        r = STATUS.collect(self.root)
        self.assertTrue(r['current_status_inconsistent'])
        self.assertIsNone(r['charging_speed_ma'])
        self.assertIsNone(r['charging_speed_w'])

    def test_power_current_disagreement_not_fake_charging(self):
        self.battery(status='Charging', current_now=1000000, power_now=-4000000)
        r = STATUS.collect(self.root)
        self.assertTrue(r['current_status_inconsistent'])
        self.assertIsNone(r['charging_speed_w'])

    def test_multiple_batteries_require_explicit_selection(self):
        self.battery('a', capacity=40)
        self.battery('b', capacity=70)
        with self.assertRaises(ValueError):
            STATUS.collect(self.root)
        self.assertEqual(STATUS.collect(self.root, 'b')['remaining_percent'], 70)
        self.battery('picasso-battery', capacity=75)
        self.assertEqual(STATUS.collect(self.root)['remaining_percent'], 75)

    def test_path_escape_rejected(self):
        for name in ('../battery', '/etc/shadow', '.', '..'):
            with self.assertRaises(ValueError):
                STATUS.collect(self.root, name)

    def test_lower_cap_and_already_above_target_not_clamped(self):
        self.battery(status='Charging', capacity=90, current_now=1000000,
                     charge_full=4000000, charge_control_end_threshold=60)
        r = STATUS.collect(self.root)
        self.assertEqual((r['remaining_percent'], r['reported_charge_limit_percent']), (90, 60))
        self.assertEqual(r['constant_current_estimate_to_limit_seconds'], 0)
        self.assertTrue(r['charging_at_or_above_reported_limit'])

    def test_collect_does_not_write_any_field(self):
        self.battery(capacity=50, charge_control_end_threshold=100)
        before = {str(p): p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
        r = STATUS.collect(self.root)
        self.assertFalse(r['maximum75_reported_by_backend'])
        self.assertEqual(before, {str(p): p.read_bytes() for p in self.root.rglob('*') if p.is_file()})


class DriverBoundaryTests(unittest.TestCase):
    def test_no_raw_hardware_imports_in_builder(self):
        BUILD.check_symbols(BUILD.REQUIRED)
        for symbol in ('regmap_write', 'spmi_ext_register_readl', 'gpio_set_value',
                       'kernel_write', 'kernel_power_off', 'request_threaded_irq'):
            with self.assertRaises(ValueError):
                BUILD.check_symbols(BUILD.REQUIRED | {symbol})

    def test_exact_release_and_explicit_backend_declarations(self):
        source = (ROOT / 'kernel/battery/picasso-battery75.c').read_text()
        for item in ('7.3.1-picasso-wifi2', 'xiaomi,picasso',
                     'xiaomi,calibrated-gauge', 'xiaomi,autonomous-charge-limit',
                     'xiaomi,current-polarity', 'gauge-supply', 'charger-supply',
                     'device_link_add', 'device_is_bound'):
            self.assertIn(item, source)
        self.assertNotIn('POWER_SUPPLY_PROP_INPUT_CURRENT_LIMIT', source)
        self.assertNotIn('.set_property =', source)
        self.assertNotIn('regmap_write(', source)


if __name__ == '__main__':
    unittest.main()

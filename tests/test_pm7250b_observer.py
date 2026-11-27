import ctypes
import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ObserverCoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        root = Path(cls.temp.name)
        source = root / 'observer.c'
        source.write_text('''
#include "pm7250b-observe.h"
struct fixture {
 unsigned long long now, clock_step, stall_on_read;
 int calls, adc_calls, fail_at, fail_error, change_adc, change_qg, change_chgr;
 unsigned int type, subtype, qg, chgr, voltage, amps, regs[64];
};
static unsigned long long clock_read(void *ctx) {
 struct fixture *f=ctx; unsigned long long now=f->now;
 f->now+=f->clock_step; return now;
}
static int read_reg(void *ctx,unsigned int reg,unsigned int *value) {
 struct fixture *f=ctx; f->regs[f->calls++]=reg;
 f->now+=f->stall_on_read;
 if (f->calls==f->fail_at) return f->fail_error;
 switch(reg) {
 case PICASSO_QG_TYPE_REG: *value=f->type; break;
 case PICASSO_QG_SUBTYPE_REG: *value=f->subtype; break;
 case PICASSO_QG_STATUS1_REG: *value=f->qg + (f->calls>4 ? f->change_qg:0); break;
 case PICASSO_CHGR_STATUS1_REG: *value=f->chgr + (f->calls>4 ? f->change_chgr:0); break;
 case PICASSO_CHGR_STATUS2_REG: *value=0; break;
 case PICASSO_CHGR_STATUS7_REG: *value=4; break;
 case PICASSO_CHGR_ENABLE_REG: *value=1; break;
 case PICASSO_CHGR_RECHARGE_SOC_REG: *value=192; break;
 case PICASSO_WDOG_CFG_REG: *value=2; break;
 case PICASSO_WDOG_BITE_CFG_REG: *value=128; break;
 default: return -22;
 }
 return 0;
}
static int read_adc(void *ctx,unsigned char data[4]) {
 struct fixture *f=ctx; f->regs[f->calls++]=PICASSO_QG_LAST_ADC_REG;
 f->adc_calls++; f->now+=f->stall_on_read;
 if (f->calls==f->fail_at) return f->fail_error;
 data[0]=f->voltage&255; data[1]=(f->voltage>>8)&255;
 data[2]=f->amps&255; data[3]=(f->amps>>8)&255;
 if (f->adc_calls==2 && f->change_adc) data[0]^=1;
 return 0;
}
int capture(struct fixture *f,struct picasso_pm7250b_capture *c,int permission) {
 const struct picasso_observe_io io={read_reg,read_adc,clock_read};
 return picasso_observe_once(c,&io,f,permission);
}
int decode(unsigned int t,unsigned int s,unsigned int q,unsigned int v,unsigned int i,
 struct picasso_qg_nominal *out) { return picasso_qg_nominal_decode(t,s,q,v,i,out); }
const char *state(unsigned int v) { return picasso_smb5_state(v); }
int hard_temp(unsigned int v) { return picasso_smb5_hard_temp_flag(v); }
int bite_disables(unsigned int v) { return picasso_smb5_bite_disables_charging(v); }
''')
        subprocess.run(['cc', '-std=c11', '-Wall', '-Wextra', '-Werror', '-shared',
                        '-fPIC', '-I', str(ROOT / 'kernel/battery'), str(source),
                        '-o', str(root / 'observer.so')], check=True, capture_output=True)
        cls.lib = ctypes.CDLL(str(root / 'observer.so'))
        cls.lib.state.restype = ctypes.c_char_p

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    class Nominal(ctypes.Structure):
        _fields_ = [('voltage_uv', ctypes.c_int), ('current_vendor_ua', ctypes.c_int)]

    class Fixture(ctypes.Structure):
        _fields_ = [(n, ctypes.c_ulonglong) for n in ('now', 'clock_step', 'stall_on_read')] + [
            (n, ctypes.c_int) for n in ('calls', 'adc_calls', 'fail_at', 'fail_error',
                                     'change_adc', 'change_qg', 'change_chgr')] + [
            (n, ctypes.c_uint) for n in ('type', 'subtype', 'qg', 'chgr', 'voltage', 'amps')] + [
            ('regs', ctypes.c_uint * 64)]

    class Capture(ctypes.Structure):
        pass

    def setUp(self):
        self.f = self.Fixture(type=13, subtype=3, qg=129, chgr=3,
                              voltage=20000, amps=65520, fail_error=-5)
        self.c = self.Capture()

    def capture(self, permission=1):
        return self.lib.capture(ctypes.byref(self.f), ctypes.byref(self.c), permission)

    def test_no_permission_no_register_reads_or_consumption(self):
        self.assertEqual(self.capture(0), -1)
        self.assertEqual((self.f.calls, self.c.attempted, self.c.captured), (0, 0, 0))

    def test_success_is_single_immutable_capture(self):
        self.assertEqual(self.capture(), 0)
        self.assertEqual((self.c.attempted, self.c.captured, self.f.adc_calls), (1, 1, 2))
        self.assertEqual(self.c.nominal.voltage_uv, 3892740)
        self.assertEqual(self.c.nominal.current_vendor_ua, -2441)
        calls = self.f.calls
        self.f.fail_at = calls + 1
        self.assertEqual(self.capture(), 0)
        self.assertEqual(self.f.calls, calls)
        self.assertEqual(self.capture(0), -1)

    def test_every_io_failure_is_sticky_and_never_retried(self):
        for position in range(1, 15):
            with self.subTest(position=position):
                self.setUp()
                self.f.fail_at = position
                self.assertEqual(self.capture(), -5)
                self.assertEqual((self.c.attempted, self.c.captured, self.f.calls), (1, 0, position))
                self.assertEqual(self.capture(), -5)
                self.assertEqual(self.f.calls, position)

    def test_wrong_type_or_gain_rejected_without_adc(self):
        for t, s in ((12, 3), (13, 2), (13, 5)):
            self.setUp()
            self.f.type, self.f.subtype = t, s
            self.assertEqual(self.capture(), -19)
            self.assertEqual(self.f.adc_calls, 0)

    def test_missing_battery_or_qg_not_ok_no_adc_defaults(self):
        for status in (0, 1, 128):
            self.setUp()
            self.f.qg = status
            self.assertEqual(self.capture(), -61)
            self.assertEqual(self.f.adc_calls, 0)

    def test_two_adc_snapshots_must_match(self):
        self.f.change_adc = 1
        self.assertEqual(self.capture(), -11)
        self.assertEqual((self.f.adc_calls, self.c.captured), (2, 0))
        self.assertEqual(self.capture(), -11)
        self.assertEqual(self.f.adc_calls, 2)

    def test_qg_and_charger_endpoints_must_match(self):
        for field in ('change_qg', 'change_chgr'):
            self.setUp()
            setattr(self.f, field, 1)
            self.assertEqual(self.capture(), -11)
            self.assertEqual(self.c.captured, 0)

    def test_total_deadline_before_and_after_io(self):
        self.f.clock_step = 1000000000
        self.assertEqual(self.capture(), -110)
        self.assertEqual(self.c.captured, 0)
        calls = self.f.calls
        self.assertEqual(self.capture(), -110)
        self.assertEqual(self.f.calls, calls)
        self.setUp()
        self.f.stall_on_read = 3000000000
        self.assertEqual(self.capture(), -110)
        self.assertEqual(self.f.calls, 1)

    def test_read_whitelist_excludes_soc_sdam_sticky_and_power_registers(self):
        self.assertEqual(self.capture(), 0)
        allowed = {0x4804, 0x4805, 0x4808, 0x48c0, 0x1006, 0x1007,
                   0x100d, 0x1042, 0x107d, 0x1651, 0x1653}
        self.assertEqual(set(self.f.regs[:self.f.calls]), allowed)
        self.assertNotIn(0x4809, self.f.regs[:self.f.calls])
        self.assertNotIn(0x48bf, self.f.regs[:self.f.calls])
        self.assertNotIn(0x1643, self.f.regs[:self.f.calls])

    def test_nominal_scaling_sign_and_both_gains(self):
        out = self.Nominal()
        for gain, expected in ((3, -2441), (4, -4882)):
            self.assertEqual(self.lib.decode(13, gain, 129, 20000, 65520, ctypes.byref(out)), 0)
            self.assertEqual(out.current_vendor_ua, expected)
        self.assertEqual(self.lib.decode(13, 3, 129, 20000, 16, ctypes.byref(out)), 0)
        self.assertEqual(out.current_vendor_ua, 2441)

    def test_sentinels_and_implausible_voltage_never_become_valid(self):
        out = self.Nominal()
        for v, i in ((32768, 16), (20000, 32768), (0, 16), (65535, 16), (65536, 16)):
            self.assertNotEqual(self.lib.decode(13, 3, 129, v, i, ctypes.byref(out)), 0)

    def test_charger_state_is_not_battery_percentage_or_full_claim(self):
        names = [self.lib.state(i).decode() for i in range(8)]
        self.assertEqual(names, ['inhibited', 'trickle', 'precharge', 'fullon',
                                 'taper', 'terminated', 'paused', 'disabled'])
        self.assertNotIn('Full', names)
        self.assertEqual(self.lib.state(0x83), b'fullon')

    def test_temperature_and_watchdog_flags_not_operation_proof(self):
        self.assertEqual(self.lib.hard_temp(0x10), 0)
        self.assertEqual(self.lib.hard_temp(0x08), 1)
        self.assertEqual(self.lib.bite_disables(0x80), 1)
        self.assertEqual(self.lib.bite_disables(0x03), 0)


ObserverCoreTests.Capture._fields_ = [
    (n, ctypes.c_int) for n in ('attempted', 'captured', 'error')
] + [(n, ctypes.c_ulonglong) for n in ('started_ns', 'finished_ns', 'deadline_ns')] + [
    (n, ctypes.c_uint) for n in ('type', 'subtype', 'qg_status', 'voltage_raw', 'current_raw',
                                'chgr_status1', 'chgr_status2', 'chgr_status7', 'enable',
                                'recharge', 'watchdog', 'bite')
] + [('nominal', ObserverCoreTests.Nominal)]


class ObserverBoundaryTests(unittest.TestCase):
    def test_readonly_export_allowlist_excludes_write_and_control_apis(self):
        spec = importlib.util.spec_from_file_location('builder', ROOT / 'tools/build-battery75.py')
        builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builder)
        builder.check_symbols(builder.OBSERVER_REQUIRED, 'observer')
        for symbol in ('regmap_write', 'regmap_update_bits', 'power_supply_set_property',
                       'spmi_register_controller', 'request_threaded_irq', 'kernel_power_off'):
            with self.assertRaises(ValueError):
                builder.check_symbols(builder.OBSERVER_REQUIRED | {symbol}, 'observer')

    def test_inert_root_only_identity_guarded_not_a_gauge(self):
        text = (ROOT / 'kernel/battery/picasso-pm7250b-observe.c').read_text()
        for token in ('static bool allow_reads;', 'module_param(allow_reads, bool, 0400)',
                      'DEVICE_ATTR(snapshot, 0400', 'PM7250B_SUBTYPE', 'sdev->usid != 2',
                      'qcom,pm7250b', 'xiaomi,diagnostic-read-only', '7.3.1-picasso-wifi2',
                      'measurement_age_unknown', 'capacity_percent', 'implements_charge_limit'):
            self.assertIn(token, text)
        self.assertNotIn('power_supply_register(', text)
        self.assertNotIn('regmap_write(', text)
        self.assertNotIn('spmi_device_add(', text)


if __name__ == '__main__':
    unittest.main()

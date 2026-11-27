import copy
import importlib.util
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'tools' / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


collector = load('pm7250b_collector', 'collect-pm7250b-readtrial.py')
boot = load('pm7250b_boot', 'prepare-battery-observer-boot.py')


def policy():
    p = {'scope': collector.SCOPE, 'authorized': True, 'kernel_release': collector.RELEASE,
         'run_token': 'a' * 32, 'boot_id': '00000000-0000-0000-0000-000000000001',
         'not_before_boottime': 10, 'not_after_boottime': 100}
    for key in ('collector_sha256', 'module_sha256', 'unit_sha256', 'watchdog_unit_sha256',
                'watchdog_timer_sha256', 'config_sha256', 'fdt_sha256', 'runtime_manifest_sha256', 'activation_sha256'):
        p[key] = 'b' * 64
    return p


class CollectorPolicyTests(unittest.TestCase):
    def test_independent_permission_scope_not_PON(self):
        p = policy()
        collector.validate_policy(p)
        for key, value in (('scope', 'pon731-fixed-readonly-once'), ('authorized', False),
                           ('kernel_release', 'wrong'), ('run_token', '../escape'), ('boot_id', 'invalid')):
            bad = dict(p, **{key: value})
            with self.assertRaises(RuntimeError):
                collector.validate_policy(bad)

    def test_fast_exited_child_is_recorded_without_a_false_live_PID_lease(self):
        child = SimpleNamespace(pid=123, poll=lambda: 0)
        with patch.object(collector, 'pid_start', side_effect=FileNotFoundError):
            result = collector.child_identity(child)
            self.assertIsNone(result['pid_start_ticks'])
            self.assertTrue(result['exited_before_record'])
            with self.assertRaises(RuntimeError):
                collector.child_identity(SimpleNamespace(pid=123, poll=lambda: None))

    def test_unprotected_collector_directory_rejected_before_permission_read(self):
        info = SimpleNamespace(st_mode=0o40777, st_uid=0)
        with patch.object(collector.os, 'geteuid', return_value=0), patch.object(Path, 'lstat', return_value=info):
            with self.assertRaises(RuntimeError):
                collector.read_policy()

    def test_every_private_pin_is_required(self):
        p = policy()
        for key in p:
            if key.endswith('_sha256'):
                bad = dict(p, **{key: 'bad'})
                with self.assertRaises(RuntimeError):
                    collector.validate_policy(bad)

    def test_bounded_finite_permission_window(self):
        for lo, hi in ((100, 10), (10, 10), (10, 311), (-1, 20), (0, float('inf')), (True, 20)):
            with self.assertRaises(RuntimeError):
                collector.validate_policy(dict(policy(), not_before_boottime=lo, not_after_boottime=hi))

    def test_pid_start_boot_invocation_and_deadline_lease(self):
        p = policy()
        claim = {'boot_id': p['boot_id'], 'run_token': p['run_token'], 'pid': 100,
                 'pid_start_ticks': 42, 'invocation_id': 'c' * 32, 'created_boottime': 10, 'deadline_boottime': 25}
        self.assertTrue(collector.lease_ok(claim, p, 20, 100, 42, 'c' * 32))
        for args in ((25, 100, 42, 'c' * 32), (20, 101, 42, 'c' * 32),
                     (20, 100, 43, 'c' * 32), (20, 100, 42, 'd' * 32)):
            self.assertFalse(collector.lease_ok(claim, p, *args))

    def test_cleanup_owner_cannot_cross_boot_token_module_or_invocation(self):
        p = policy()
        c = {'boot_id': p['boot_id'], 'run_token': p['run_token'], 'pid': 100, 'pid_start_ticks': 42,
             'invocation_id': 'c' * 32, 'module_sha256': p['module_sha256'], 'initial_module_absent': True}
        self.assertTrue(collector.owner_ok(c, p, p['boot_id']))
        for key, value in (('boot_id', 'different'), ('run_token', 'd' * 32), ('module_sha256', 'd' * 64),
                           ('initial_module_absent', False), ('pid', 1), ('invocation_id', 'invalid')):
            self.assertFalse(collector.owner_ok(dict(c, **{key: value}), p, p['boot_id']))

    def test_acquisition_recency_is_not_last_ADC_freshness_or_SOC(self):
        s = {'evidence': 'pm7250b_readonly_diagnostic_v1', 'register_writes': False,
             'measurement_age_unknown': True, 'not_atomic_or_pack_calibrated': True,
             'reliable_charging_speed': False, 'implements_charge_limit': False,
             'capacity_percent': None, 'battery_temperature': None, 'charge_limit75_active': None,
             'watchdog_operation_verified': False, 'capture_start_boottime_ns': 11_000_000_000,
             'capture_end_boottime_ns': 11_100_000_000, 'qg_type': 13, 'qg_subtype': 3, 'qg_status1': 129}
        claim = {'created_boottime': 10}
        collector.validate_snapshot(s, 11_200_000_000, claim)
        for key, value in (('measurement_age_unknown', False), ('capacity_percent', 50),
                           ('implements_charge_limit', True), ('register_writes', True),
                           ('qg_subtype', 2), ('capture_start_boottime_ns', 9_000_000_000)):
            with self.assertRaises(RuntimeError):
                collector.validate_snapshot(dict(s, **{key: value}), 11_200_000_000, claim)

    def test_durable_marker_exclusive_survives_retries(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(collector, 'STATE', Path(directory)):
            collector.record('consumed', {'test': 'synthetic'})
            with self.assertRaises(FileExistsError):
                collector.record('consumed', {'test': 'retry'})
            self.assertEqual(json.loads((Path(directory) / 'consumed').read_text()), {'test': 'synthetic'})
            with self.assertRaises(RuntimeError):
                collector.record('../escape', {})

    def test_PID1_units_are_manual_bounded_and_have_independent_cleanup(self):
        service = (ROOT / 'tools/picasso-pm7250b-readtrial.service').read_text()
        watchdog = (ROOT / 'tools/picasso-pm7250b-readtrial-watchdog.service').read_text()
        timer = (ROOT / 'tools/picasso-pm7250b-readtrial-watchdog.timer').read_text()
        for text in (service, watchdog, timer):
            self.assertNotIn('[Install]', [line.strip() for line in text.splitlines() if not line.lstrip().startswith('#')])
        for token in ('TimeoutStartSec=20s', 'TimeoutStopSec=8s', 'KillMode=control-group',
                      'Restart=no', '--cleanup-owned', 'picasso-thermal-policy.service'):
            self.assertIn(token, service)
        self.assertIn('--watchdog-cleanup', watchdog)
        self.assertIn('OnActiveSec=30s', timer)
        text = (ROOT / 'tools/collect-pm7250b-readtrial.py').read_text()
        self.assertNotIn('rmmod", "-f', text)
        self.assertIn("record('consumed'", text)
        self.assertLess(text.index("record('consumed'"), text.index("child = subprocess.Popen"))
        self.assertIn('START_MC, ABORT_MC = 40000, 40000', text)


class ShimPointerTests(unittest.TestCase):
    def test_exact_ADRP_ADD_positive_and_negative_page_offsets(self):
        for pages, low in ((3, 0xABC), (-2, 0x123)):
            immediate = pages & ((1 << 21) - 1)
            adrp = 0x9000000c | ((immediate & 3) << 29) | ((immediate >> 2) << 5)
            add = 0x9100018c | (low << 10)
            blob = bytes(0x2000) + struct.pack('<II', adrp, add)
            self.assertEqual(boot.pointer(blob, 0x2000, 12), 0x2000 + pages * 4096 + low)

    def test_LLD_relaxed_NOP_ADR_both_signs(self):
        for delta in (123, -123):
            immediate = delta & ((1 << 21) - 1)
            adr = 0x1000000c | ((immediate & 3) << 29) | ((immediate >> 2) << 5)
            self.assertEqual(boot.pointer(struct.pack('<II', 0xd503201f, adr), 0, 12), 4 + delta)

    def test_wrong_register_shift_opcode_or_truncation_rejected(self):
        for data in (b'bad', struct.pack('<II', 0x9000000b, 0x9100016b),
                     struct.pack('<II', 0x9000000c, 0x9140018c), bytes(8)):
            with self.assertRaises(ValueError):
                boot.pointer(data, 0, 12)


@unittest.skipUnless('clang version 22.1.8 ' in subprocess.getoutput('clang --version').splitlines()[0],
                     'MatchingLLVM22.1.8 unavailable')
class RealShimTests(unittest.TestCase):
    def test_real_shim_assembler_extract_and_byte_identical_reproduction(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            linux = bytearray(64 + 777)
            linux[56:60] = b'ARMd'
            linux[64:] = b'K' * 777
            linux = bytes(linux)
            (directory / 'Image').write_bytes(linux)
            # Actual valid FDT compiled by the existing host dtc.
            dts = directory / 'tree.dts'
            dts.write_text('/dts-v1/; / { compatible="xiaomi,picasso"; };')
            dtb = directory / 'tree.dtb'
            subprocess.run([str(boot.dtb_policy.TOOLS / 'dtc'), '-I', 'dts', '-O', 'dtb', '-o', str(dtb), str(dts)], check=True)
            dtb = dtb.read_bytes()
            shim, symbols = boot.assemble(linux, dtb, directory, 'baseline')
            header = bytearray(4096)
            header[:8] = b'ANDROID!'
            struct.pack_into('<I', header, 8, len(shim))
            struct.pack_into('<I', header, 36, 4096)
            struct.pack_into('<I', header, 40, 2)
            struct.pack_into('<I', header, 1644, 1660)
            struct.pack_into('<I', header, 1648, len(dtb))
            original = boot.pack(bytes(header) + shim.ljust((len(shim)+4095)//4096*4096, b'\0') + dtb, shim)
            extracted, raw, layout = boot.extract_linux(original, dtb)
            self.assertEqual(extracted, linux)
            self.assertEqual(raw, shim)
            for k, v in layout.items():
                self.assertEqual(symbols[k], v)
            repeated, _ = boot.assemble(extracted, dtb, directory, 'repeated')
            self.assertEqual(repeated, raw)
            self.assertEqual(boot.pack(original, repeated), original)
            bad = bytearray(original)
            bad[4096 + 80] ^= 1
            with self.assertRaises(ValueError):
                boot.extract_linux(bytes(bad), dtb)


if __name__ == '__main__':
    unittest.main()

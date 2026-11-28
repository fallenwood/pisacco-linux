"""Offline fixtures only: no phone, nl80211 socket, scan, or real ping."""
import copy
import json
from pathlib import Path
import stat
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import test_wifi_cn_raw as F
import test_wifi_radio as G

C, R = F.C, G.R
INTERSECTION = 'global\ncountry 98: DFS-FCC\n'


class ConsistentSnapshotTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.phy = Path(self.tmp.name) / 'phy0'
        self.phy.mkdir()
        (self.phy / 'index').write_text('0')
        (self.phy / 'name').write_text('phy0')
        self.history = Path(self.tmp.name) / 'history'
        self.history.mkdir(mode=0o700)
        original = Path
        self.paths = patch.object(C, 'Path', side_effect=lambda p: self.phy if str(p) == '/sys/class/net/wlan0/phy80211' else original(p))
        self.paths.start()
        self.addCleanup(self.paths.stop)

    def service(self, domains, reports=None):
        domains = iter(domains)
        reports = iter(reports or [F.report(), F.report()])
        history = self.history

        class Fake:
            def __init__(self):
                self.record = {'history': str(history)}
                self.commands = []
                self.raw_calls = 0
                self.pauses = []
                self.saves = 0

            def identity(self):
                pass

            def text(self, args, **kwargs):
                self.commands.append((args, kwargs))
                if args == ['iw', 'reg', 'get']:
                    return next(domains)
                if args[:2] == ['iw', 'phy']:
                    return '* 5180 MHz [36] (23.0 dBm)'
                if args[0] == 'python3':
                    self.raw_calls += 1
                    report = next(reports)
                    if isinstance(report, Exception):
                        raise report
                    return json.dumps(report)
                raise AssertionError(args)

            def save(self):
                self.saves += 1

            def pause(self, seconds):
                self.pauses.append(seconds)

        return Fake()

    def observe(self, service):
        return C.observe_channels(service, F.REF, F.A, F.P.cn_rules, 'CN')

    def evidence(self):
        return list(self.history.glob('regulatory-transition-*.json'))

    def test_stable_complete_snapshot_needs_one_dump_and_no_write_or_retry(self):
        s = self.service([F.REF, F.REF])
        result = self.observe(s)
        self.assertEqual(result['consistent_snapshot_attempts'], 1)
        self.assertTrue(result['actual_CN_EIRP_DFS_NO_OUTDOOR_IR_subset_verified'])
        self.assertEqual(s.raw_calls, 1)
        self.assertEqual(s.pauses, [])
        self.assertEqual(self.evidence(), [])
        self.assertFalse(any(args[:3] == ['iw', 'reg', 'set'] for args, _ in s.commands))

    def test_valid_transition_requires_a_new_complete_stable_dump_and_keeps_evidence(self):
        s = self.service([F.REF, INTERSECTION, F.REF, F.REF])
        self.assertEqual(self.observe(s)['consistent_snapshot_attempts'], 2)
        self.assertEqual(s.raw_calls, 2)
        self.assertEqual(s.pauses, [.1])
        files = self.evidence()
        self.assertEqual(len(files), 1)
        saved = json.loads(files[0].read_text())
        self.assertEqual(saved['effective_after'], INTERSECTION)
        self.assertTrue(saved['strict_raw_and_both_domains_validated'])
        self.assertEqual(stat.S_IMODE(files[0].stat().st_mode), 0o600)
        self.assertEqual(s.record['regulatory_snapshot_transition_count'], 1)
        self.assertTrue(all(0 < options['timeout'] <= 3 for _, options in s.commands))

    def test_repeated_changes_fail_closed_after_two_dumps_never_spin(self):
        s = self.service([F.REF, INTERSECTION, F.REF, INTERSECTION])
        with self.assertRaisesRegex(RuntimeError, 'twice'):
            self.observe(s)
        self.assertEqual(s.raw_calls, 2)
        self.assertEqual(len(self.evidence()), 2)
        self.assertIn('regulatory_failure_observed', s.record)

    def test_real_violation_in_first_dump_is_not_retried_despite_domain_change(self):
        bad = F.report([F.channel(power=2400)])
        s = self.service([F.REF, INTERSECTION], [bad])
        with self.assertRaisesRegex(ValueError, 'exceeds CN'):
            self.observe(s)
        self.assertEqual(s.raw_calls, 1)
        self.assertEqual(self.evidence(), [])
        self.assertFalse(s.pauses)

    def test_real_violation_in_second_dump_is_not_masked_by_valid_first_dump(self):
        s = self.service([F.REF, INTERSECTION, F.REF, F.REF],
                         [F.report(), F.report([F.channel(indoor=False)])])
        with self.assertRaisesRegex(ValueError, 'exceeds CN'):
            self.observe(s)
        self.assertEqual(s.raw_calls, 2)
        self.assertEqual(len(self.evidence()), 1)

    def test_foreign_before_or_after_endpoint_is_not_a_benign_transition(self):
        for domains in ((F.REF, 'global\ncountry US: DFS-FCC\n'),
                        ('global\ncountry US: DFS-FCC\n', F.REF)):
            with self.subTest(domains=domains):
                s = self.service(domains)
                with self.assertRaises(ValueError):
                    self.observe(s)
                self.assertEqual(s.raw_calls, 1)
                self.assertEqual(self.evidence(), [])

    def test_incomplete_or_interrupted_dump_not_retried(self):
        incomplete = F.report()
        incomplete['complete_dump'] = False
        for bad in (incomplete, ValueError('Interrupted split dump')):
            s = self.service([F.REF, INTERSECTION], [bad])
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.observe(s)
            self.assertEqual(s.raw_calls, 1)
            self.assertEqual(self.evidence(), [])

    def test_changed_PHY_provenance_or_missing_indoor_bit_still_fails(self):
        for change in ('PHY', 'provenance', 'indoor'):
            bad = copy.deepcopy(F.report())
            if change == 'PHY':
                bad['phys'][0]['index'] = 1
            elif change == 'provenance':
                bad['phys'][0]['channels'][0]['observed_attribute_ids'].remove(14)
            else:
                bad = F.report([F.channel(indoor=False)])
            s = self.service([F.REF, INTERSECTION], [bad])
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.observe(s)
            self.assertEqual(s.raw_calls, 1)
            self.assertEqual(self.evidence(), [])

    def test_MAC_change_during_dump_fails_without_read_retry(self):
        s = self.service([F.REF, INTERSECTION])
        with patch.object(s, 'identity', side_effect=[None, RuntimeError('MAC changed')]):
            with self.assertRaisesRegex(RuntimeError, 'MAC changed'):
                self.observe(s)
        self.assertEqual(s.raw_calls, 1)
        self.assertEqual(self.evidence(), [])

    def test_total_three_second_deadline_is_not_reset_for_each_command(self):
        s = self.service([F.REF, F.REF])
        with patch.object(C.time, 'monotonic', side_effect=[100, 100, 104]):
            with self.assertRaisesRegex(RuntimeError, '3s deadline'):
                self.observe(s)
        self.assertEqual(s.raw_calls, 0)
        self.assertIn('regulatory_failure_observed', s.record)


class GatewayKeepaliveTests(unittest.TestCase):
    def service(self, gateway='192.0.2.1', routes=None, ping_rc=0):
        # RFC5737 offline address, not a local network or device identifier.
        class Base:
            def __init__(self):
                self.record = {'internet_connectivity_validated': False}
                self.pings = []
                self.reads = []

            def text(self, args):
                self.reads.append(args)
                if args[0] == 'nmcli':
                    return gateway
                if args[0] == 'ip':
                    return json.dumps([{'dev': 'wlan0'}] if routes is None else routes)
                raise AssertionError(args)

            def run(self, args, **kwargs):
                self.pings.append((args, kwargs))
                return ping_rc, ''

        return R.service_type(SimpleNamespace(Service=Base))()

    def test_single_real_packet_is_bound_to_WLAN_and_deadline(self):
        s = self.service()
        s.gateway_keepalive()
        self.assertEqual(s.pings, [(['ping', '-n', '-I', 'wlan0', '-c', '1', '-W', '1', '192.0.2.1'],
                                   {'timeout': 3, 'check': False})])
        self.assertEqual(s.record['gateway_keepalive_interval_seconds'], 5)
        self.assertFalse(s.record['internet_connectivity_validated'])

    def test_five_second_rate_limit_including_no_reply(self):
        s = self.service(ping_rc=1)
        with patch.object(R.time, 'monotonic', side_effect=[100, 104.99, 105]):
            s.gateway_keepalive(); s.gateway_keepalive(); s.gateway_keepalive()
        self.assertEqual(len(s.pings), 2)
        self.assertEqual(s.record['gateway_keepalive_status'], 'no_reply_not_connectivity_proof')
        self.assertFalse(s.record['internet_connectivity_validated'])

    def test_missing_DHCP_gateway_is_not_an_authorization_or_activation(self):
        s = self.service(gateway='')
        s.gateway_keepalive()
        self.assertFalse(s.pings)
        self.assertEqual(s.record['gateway_keepalive_status'], 'waiting_for_IPv4_gateway')
        self.assertEqual(len(s.reads), 1)

    def test_wrong_interface_or_ambiguous_route_cannot_send_packet(self):
        for routes in ([], [{'dev': 'usb0'}], [{'dev': 'wlan0'}, {'dev': 'wlan0'}]):
            s = self.service(routes=routes)
            with self.subTest(routes=routes), self.assertRaises(RuntimeError):
                s.gateway_keepalive()
            self.assertFalse(s.pings)

    def test_monitor_sends_keepalive_only_after_authorization_and_strict_audit(self):
        s = G.WifiRadioTests().fake_radio()
        s.link = 'SSID: ' + R.NAMES[0] + '\nfreq: 5200\nsignal: -60 dBm'
        original = s.text

        def text(args):
            if args[-2:] == ['station', 'dump']:
                return 'authorized: yes\n'
            if args == ['iw', 'dev', 'wlan0', 'info']:
                return 'width: 20 MHz\n'
            return original(args)

        s.text = text
        with patch.object(Path, 'read_text', return_value='1094400'), patch.object(s, 'gateway_keepalive') as keep:
            s.radio_monitor()
            keep.assert_called_once()
        s.last_full_regulatory_audit = float('-inf')
        with patch.object(Path, 'read_text', return_value='1094400'), patch.object(s, 'gateway_keepalive') as keep:
            with patch.object(s, 'audit', side_effect=ValueError('CN limit violated')):
                with self.assertRaises(ValueError):
                    s.radio_monitor()
            keep.assert_not_called()

    def test_unassociated_monitor_does_not_send_keepalive(self):
        s = G.WifiRadioTests().fake_radio()
        with patch.object(Path, 'read_text', return_value='1094400'), patch.object(s, 'gateway_keepalive') as keep:
            s.radio_monitor()
            keep.assert_not_called()

    def test_invalid_gateway_or_command_failure_is_not_swallowed(self):
        for gateway in ('not-an-address', '::1', '192.0.2.1; reboot'):
            s = self.service(gateway=gateway)
            with self.subTest(gateway=gateway), self.assertRaises(ValueError):
                s.gateway_keepalive()
            self.assertFalse(s.pings)
        s = self.service()
        with patch.object(s, 'run', side_effect=RuntimeError('lease expired')):
            with self.assertRaisesRegex(RuntimeError, 'lease expired'):
                s.gateway_keepalive()


if __name__ == '__main__':
    unittest.main()

import importlib.util
import json
import os
from pathlib import Path
import stat
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('wifi_fallback_policy',ROOT/'tools/wifi-fallback-policy.py')
policy=importlib.util.module_from_spec(spec);spec.loader.exec_module(policy)


class WifiFallbackPolicyTests(unittest.TestCase):
    def test_ipv6_opt_in_uses_separate_profiles_and_preserves_legacy_default(self):
        ssid=policy.TARGETS[0][0]
        self.assertEqual(policy.network_policy({})['ipv6_method'],'disabled')
        self.assertEqual(policy.network_policy({'ipv6_auto':True})['ipv6_method'],'auto')
        self.assertEqual(policy.profile_name({'ipv6_auto':True},ssid),
                         policy.profile_name({},ssid)+'-ipv6')

    def test_invalid_ipv6_policy_and_unapproved_profiles_refused(self):
        for value in ('true',1,None):
            with self.subTest(value=value),self.assertRaises(ValueError):
                policy.network_policy({'ipv6_auto':value})
        with self.assertRaises(ValueError):policy.profile_name({'ipv6_auto':True},'fixture-unapproved')

    def test_only_5ghz_target_is_authorized(self):
        self.assertEqual(policy.TARGETS,(('Chaldea','a',20),))
        with self.assertRaises(ValueError):policy.profile_name({},'Chaldea-2.4G')

    def test_only_reviewed_5ghz_channel_is_authorized(self):
        self.assertEqual(policy.channel_policy('Chaldea','a'),149)
        for ssid,band in (('Chaldea','bg'),('Chaldea-2.4G','a'),('Chaldea','6GHz')):
            with self.subTest(ssid=ssid,band=band),self.assertRaises(ValueError):
                policy.channel_policy(ssid,band)

    def test_primary_success_never_attempts_fallback(self):
        attempts=[]
        r=policy.attempt_order(lambda s,b,t:attempts.append(s) or True,lambda s:None,lambda s:None)
        self.assertEqual(attempts,['Chaldea']);self.assertFalse(r['fallback_used'])

    def test_primary_normal_failure_has_no_24ghz_fallback(self):
        attempts=[];disconnected=[];validated=[]
        with self.assertRaises(RuntimeError):
            policy.attempt_order(lambda ssid,band,timeout:attempts.append(ssid) or False,
                                 validated.append,disconnected.append)
        self.assertEqual(attempts,['Chaldea'])
        self.assertEqual(disconnected,['Chaldea']);self.assertEqual(validated,[])

    def test_single_attempt_no_retry_loop(self):
        attempts=[]
        with self.assertRaises(RuntimeError):
            policy.attempt_order(lambda s,b,t:attempts.append(s) or False,lambda s:None,lambda s:None)
        self.assertEqual(attempts,['Chaldea'])

    def test_thermal_dsp_fault_not_a_reason_to_fallback(self):
        attempts=[]
        def activate(s,b,t):
            attempts.append(s);raise RuntimeError('thermal/DSP failure')
        with self.assertRaises(RuntimeError):policy.attempt_order(activate,lambda s:None,lambda s:None)
        self.assertEqual(attempts,['Chaldea'])

    def test_identity_regulatory_failure_is_fatal(self):
        attempts=[]
        def validate(s):raise ValueError('unsafe actual regulatory state')
        with self.assertRaises(ValueError):
            policy.attempt_order(lambda s,b,t:attempts.append(s) or True,validate,lambda s:None)
        self.assertEqual(attempts,['Chaldea'])

    def test_wpa2_and_wpa3_security_modes_select_distinct_credentials(self):
        self.assertEqual(policy.security_policy('wpa-psk')['protocol'],'WPA2-Personal/RSN')
        self.assertEqual(policy.security_policy('sae')['protocol'],'WPA3-Personal/RSN-SAE')
        self.assertEqual(policy.credential_name('Chaldea','wpa-psk'),'Chaldea.passwd')
        self.assertEqual(policy.credential_name('Chaldea','sae'),'Chaldea.sae.passwd')
        for value in ('wpa-eap','owe','sae,wpa-psk',''):
            with self.subTest(value=value),self.assertRaises(ValueError):
                policy.security_policy(value)

    def test_same_passphrase_creates_only_5ghz_pmk(self):
        values=policy.derive_both('fixture-only-not-a-real-password')
        self.assertEqual(set(values),{'Chaldea'})
        self.assertEqual(len(values['Chaldea']),64)

    def test_raw_psk_and_invalid_passphrases_refused(self):
        for value in ('a'*64,'short','password\nunsafe','password\0unsafe','é'*32):
            with self.subTest(value_length=len(value)):
                with self.assertRaises(ValueError):policy.derive_both(value)

    def test_sae_entry_creates_only_5ghz_secret_and_consent_without_overwrite(self):
        spec=importlib.util.spec_from_file_location('credential_entry',ROOT/'tools/enter-wifi-autoconnect.py')
        entry=importlib.util.module_from_spec(spec);spec.loader.exec_module(entry)
        with tempfile.TemporaryDirectory() as d:
            dest=Path(d)/'credentials';dest.mkdir(mode=0o700)
            original=Path.lstat
            rootdir=type('S',(),{'st_mode':stat.S_IFDIR|0o700,'st_uid':0})()
            def metadata(path):return rootdir if path==dest else original(path)
            with patch.object(Path,'lstat',metadata):
                entry.save_sae('fixture-only-not-a-real-password',Path(d))
                data=(dest/'Chaldea.sae.passwd').read_text()
                self.assertIn('802-11-wireless-security.psk:',data)
                consent=json.loads((dest/'sae-consent.json').read_text())
                self.assertEqual(consent['targets'],['Chaldea'])
                self.assertTrue(consent['no_2_4ghz'])
                with self.assertRaises(FileExistsError):
                    entry.save_sae('fixture-only-not-a-real-password',Path(d))

    def test_wrapper_pins_ssh_and_cannot_start_radio(self):
        text=(ROOT/'tools/enter-wifi-autoconnect.sh').read_text()
        self.assertIn('StrictHostKeyChecking=yes',text)
        self.assertIn('UserKnownHostsFile=',text)
        self.assertIn('[[ $# == 0 ]]',text)
        self.assertIn('-t 0',text)
        self.assertNotIn('systemctl start',text)

    def test_persistent_entry_is_explicit_and_never_uses_nmcli_secret_api(self):
        text=(ROOT/'tools/enter-wifi-autoconnect.py').read_text()
        self.assertIn('SAVE AND ENABLE',text)
        self.assertIn('getpass.getpass',text)
        self.assertIn('os.O_NOFOLLOW',text)
        self.assertIn('os.O_EXCL',text)
        self.assertIn('os.fsync',text)
        self.assertNotIn('--show-secrets',text)
        self.assertNotIn('systemctl',text)


if __name__=='__main__':unittest.main()

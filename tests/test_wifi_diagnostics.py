# SPDX-License-Identifier: GPL-2.0-only
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
DIAG = ROOT / 'kernel/diagnostics'


def additions(name):
    return '\n'.join(line[1:] for line in (DIAG / name).read_text().splitlines()
                     if line.startswith('+') and not line.startswith('+++'))


class DiagnosticGuards(unittest.TestCase):
    def test_not_in_normal_patch_series(self):
        series = (ROOT / 'kernel/patches/series').read_text()
        self.assertNotIn('mgmt-observer', series)
        self.assertNotIn('ht20-only', series)
        self.assertNotIn('scan-tx-observer', series)
        self.assertNotIn('channel149-scan-lock', series)
        self.assertNotIn('direct-hidden-no-scan', series)

    def test_observer_explicit_readonly_picasso_snoc_scope(self):
        text = additions('ath10k-picasso-mgmt-observer.patch')
        for param in ('picasso_mgmt_status', 'picasso_probe_tx_status'):
            self.assertIn('static bool ' + param + ';', text)
            self.assertIn('module_param(' + param + ', bool, 0444)', text)
        self.assertIn('ar->hif.bus == ATH10K_BUS_SNOC', text)
        self.assertIn('of_machine_is_compatible("xiaomi,picasso")', text)
        self.assertIn('msdu->len >= 24', text)
        self.assertIn('ieee80211_is_probe_req', text)
        self.assertIn('ieee80211_is_auth', text)
        for forbidden in ('param->status =', 'info->flags', '%pM', 'dbg_dump', 'dma_map',
                          'msdu->data)', 'addr1', 'addr2', 'ssid_len'):
            self.assertNotIn(forbidden, text)

    def test_ht20_only_removes_capabilities_not_regulatory_or_power(self):
        text = additions('ath10k-picasso-ht20-only.patch')
        self.assertIn('static bool picasso_ht20_only;', text)
        self.assertIn('module_param(picasso_ht20_only, bool, 0444)', text)
        self.assertIn('ar->hif.bus == ATH10K_BUS_SNOC', text)
        self.assertIn('of_machine_is_compatible("xiaomi,picasso")', text)
        self.assertIn('ht_cap.cap &= ~(', text)
        self.assertIn('IEEE80211_HT_CAP_SUP_WIDTH_20_40', text)
        self.assertIn('memset(&vht_cap, 0, sizeof(vht_cap))', text)
        for forbidden in ('IEEE80211_CHAN_', 'REGULATORY_', 'qcom_scm', 'tx_power', 'tx_chainmask', 'wmi_pdev_set_param'):
            self.assertNotIn(forbidden, text)

    def test_scan_and_data_tx_observers_are_readonly_and_scoped(self):
        text = additions('ath10k-picasso-scan-tx-observer.patch')
        for param in ('picasso_scan_status', 'picasso_tx_completions'):
            self.assertIn('static bool ' + param + ';', text)
            self.assertIn('module_param(' + param + ', bool, 0444)', text)
        self.assertGreaterEqual(text.count('ar->hif.bus == ATH10K_BUS_SNOC'), 3)
        self.assertGreaterEqual(text.count('of_machine_is_compatible("xiaomi,picasso")'), 3)
        self.assertIn('freq %u flags 0x%x err %u', text)
        self.assertIn('status %d msdus %u', text)
        for forbidden in ('%pM', 'dbg_dump', 'trace_ath10k_tx_payload', 'msdu->data', 'skb->data)', '= true'):
            self.assertNotIn(forbidden, text)
        for forbidden in ('tx_done.status =', 'info->flags', 'event_type =', 'ar->scan.state ='):
            self.assertNotIn(forbidden, text)

    def test_channel149_scan_lock_filters_before_wmi_and_is_readonly(self):
        text = additions('ath10k-picasso-channel149-scan-lock.patch')
        self.assertIn('static bool picasso_channel149_scan_lock;', text)
        self.assertIn('module_param(picasso_channel149_scan_lock, bool, 0444)', text)
        self.assertGreaterEqual(text.count('ar->hif.bus == ATH10K_BUS_SNOC'), 2)
        self.assertGreaterEqual(text.count('of_machine_is_compatible("xiaomi,picasso")'), 2)
        self.assertIn('arg->n_channels = 1;', text)
        self.assertIn('arg->channels[0] = 5745;', text)
        self.assertIn('} else if (req->n_channels) {', text)
        self.assertIn('Picasso channel-149 scan request:', text)
        self.assertIn('n_ssids %u passive %u', text)
        self.assertNotIn('arg->ssids', text)
        self.assertNotIn('ssid_len', text)
        self.assertIn('chan->center_freq != 5745', text)
        self.assertIn('ret = -EPERM;', text)
        self.assertNotIn('request without 5745', text)
        for forbidden in ('tx_power', 'max_power =', 'IEEE80211_CHAN_DISABLED',
                          'iw reg', 'wmi_pdev_set_param', 'dns', 'credential'):
            self.assertNotIn(forbidden, text)

    def test_direct_hidden_path_never_issues_wmi_scan_or_logs_bssid(self):
        text = additions('ath10k-picasso-direct-hidden-no-scan.patch')
        self.assertIn('bool picasso_direct_hidden_no_scan;', text)
        self.assertIn('picasso_direct_hidden_no_scan))', text)
        self.assertIn('(picasso_mgmt_status || picasso_direct_hidden_no_scan)', text)
        self.assertIn('Picasso mgmt RX observation: fc %04x status %u signal %d len %u', text)
        self.assertIn('static bool picasso_direct_hidden_consumed;', text)
        self.assertIn('if (READ_ONCE(picasso_direct_hidden_consumed))\n\t\treturn -EBUSY;', text)
        self.assertIn('WRITE_ONCE(picasso_direct_hidden_consumed, true);', text)
        self.assertIn('module_param(picasso_direct_hidden_no_scan, bool, 0400)', text)
        self.assertIn('module_param(picasso_direct_bssid, charp, 0400)', text)
        self.assertIn('IEEE80211_STYPE_PROBE_RESP', text)
        self.assertIn('ath10k_picasso_direct_hidden_bss(ar, vif, req)', text)
        self.assertIn('memcpy(mgmt->da, vif->addr, ETH_ALEN);', text)
        self.assertNotIn('eth_broadcast_addr(mgmt->da)', text)
        self.assertIn('ieee80211_rx_ni(ar->hw, skb)', text)
        self.assertNotIn('cfg80211_inform_bss', text)
        self.assertIn('ieee80211_scan_completed', text)
        self.assertIn('WLAN_EID_RSN, 30', text)
        self.assertIn('0x02, 0x00', text)
        self.assertIn('0x00, 0x0f, 0xac, 0x02', text)
        self.assertIn('0x00, 0x0f, 0xac, 0x08', text)
        self.assertIn('0x80, 0x00', text)
        self.assertIn('0x00, 0x0f, 0xac, 0x06', text)
        self.assertIn('WLAN_EID_RSNX, 1, 0x20', text)
        self.assertIn('ret = ath10k_picasso_direct_hidden_bss(ar, vif, req);', text)
        self.assertIn('goto exit;', text)
        self.assertIn('Local in-memory receive processing only; no WMI/RF scan or TX probe.', text)
        self.assertNotIn('ath10k_start_scan(', text)
        self.assertNotIn('WMI_START_SCAN', text)
        self.assertNotIn('cfg80211_scan_done', text)
        self.assertNotIn('mac_pton(picasso_direct_bssid, bssid)', text.replace(
            'mac_pton(picasso_direct_bssid, bssid)', '', 1))
        for forbidden in ('%pM', 'bssid %', 'picasso_direct_bssid)\n', 'ssid: %s'):
            self.assertNotIn(forbidden, text)

    def test_native_activation_preserves_base_mgmt_gate(self):
        base = (ROOT / 'tools/wifi-auto-service.py').read_text()
        self.assertIn("'picasso_mgmt_status=0'", base)
        self.assertNotIn("'picasso_mgmt_status=1'", base)
        self.assertIn("'picasso_direct_hidden_no_scan':'1'", base)
        self.assertIn("'picasso_direct_bssid':bssid", base)
        self.assertIn("Path('/sys/class/net/wlan0/phy80211/macaddress').exists()", base)

    def test_diagnostics_do_not_enable_by_default(self):
        for name in ('ath10k-picasso-mgmt-observer.patch',
                     'ath10k-picasso-ht20-only.patch',
                     'ath10k-picasso-scan-tx-observer.patch',
                     'ath10k-picasso-channel149-scan-lock.patch',
                     'ath10k-picasso-direct-hidden-no-scan.patch'):
            text = additions(name)
            self.assertNotIn('= true', text)
            self.assertNotIn('picasso_fixed_msa', text)


if __name__ == '__main__':
    unittest.main()

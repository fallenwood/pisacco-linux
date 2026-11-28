# Picasso Wi-Fi人工值守诊断补丁（非正常补丁序列） / Attended Picasso Wi-Fi diagnostic patches (not the normal patch series)

> 文档范围 / Scope: 本文从`kernel/diagnostics/README.md`集中保留可选诊断补丁的实现、操作及历史验收边界；不是默认联网方案、修复证明或当前硬件状态，操作须遵守原有授权和保护。 / This centralizes optional diagnostic-patch implementation, procedures, and historical acceptance boundaries from `kernel/diagnostics/README.md`; it is not a default connectivity scheme, proof of a fix, or current hardware status. Operations remain subject to existing authorization and guards.

## 中文

这些可选补丁**不在**`kernel/patches/series`中，不由正常构建启用，也不是生产用途的Wi-Fi修复。参数默认false，
插入模块后只读，且仅适用于Picasso + ath10k SNOC。

- `kernel/diagnostics/ath10k-picasso-mgmt-observer.patch`：独立只读参数
  `picasso_probe_tx_status` 仅记录 probe request completion 的 frame-control、status、
  ACK RSSI 和长度；原 `picasso_mgmt_status` 仍仅覆盖 auth/assoc。两者都不记录地址、
  密钥、NV数据或数据包转储，不合成ACK，也不改变完成处理。
- `kernel/diagnostics/ath10k-picasso-ht20-only.patch`：显式启用保守的HT20/legacy能力通告；
  移除HT40/SGI40和VHT能力。不改变校准、监管
  规则/信道标志、功率、天线mask、固件或保护控制。
- `kernel/diagnostics/ath10k-picasso-scan-tx-observer.patch`：在管理帧 observer 后应用。
  默认关闭、只读，分别由 `picasso_scan_status` 和 `picasso_tx_completions` 启用；只记录
  扫描类型/原因/频率/state、chan-info 频率/flags/错误码及数据 TX 的原始
  completion status/MSDU 数。不记录 BSS、地址、密钥或载荷，也不改变扫描状态、
  TX completion 处理、ACK 标志或 pending 队列。其用途是区分扫描阶段失败与关联后的 TX
  失败，不是修复补丁。2026-11-27 的单次试验实际加载并采集到 scan/chan-info
  元数据，然后卸载和复核；没有关联，因此没有数据 TX completion 样本。
- `kernel/diagnostics/ath10k-picasso-channel149-scan-lock.patch`：在上述扫描 observer 后应用。
  当前候选使用默认关闭、只读的 `picasso_channel149_scan_lock`（仅限本机 SNOC），
  启用时把每次 hw scan 的固件频道集固定为唯一 5745 MHz/channel 149；即使上层请求
  只有 2.4 GHz，也不会转发为 2.4 GHz 扫描。非 149 ROC 仍拒绝。它改变扫描目标，
  不改变监管表、频道 enabled/disabled 标志、发射功率、校准、天线或 TX completion。
  增强候选还可记录不含 SSID/MAC 的扫描请求计数：上层频道数、WMI 频道数、
  `n_ssids` 与 passive 状态，用于确认 hidden-SSID active probe；该增强已通过编译/
  modpost，但尚未射频验证。此前固定目标版本的一次单次试验读回 Y，观察到 12 次完全
  正常的 5745 MHz 扫描、12 个仅 5745 MHz 的 chan-info（error 0）、无 2.4 GHz scan、无 SAE/
  关联或数据 TX。该结果证明扫描限制已到固件，但不证明隐藏 SSID 成功发现；见
  `out/wpa3-5g-live/channel149-scan-lock/fixed-target-validation-result.json`。
  此前“缺少 5745 即拒绝”版本另一次试验在 WMI 前拒绝 23 个请求，仅验证 fail-closed；
  见 `out/wpa3-5g-live/channel149-scan-lock/reject-if-absent-validation-result.json`。
- `kernel/diagnostics/ath10k-picasso-direct-hidden-no-scan.patch`：在频道锁后应用。
  `picasso_direct_hidden_no_scan=1` 仅限本机 SNOC，并要求 channel-149 锁已启用；
  从临时 root-only 模块参数取得已知 BSSID，在 mac80211 中同步处理一个仅包含已批准
  SSID、5745 MHz、匹配 AP 的 RSN/RSNXE 的内存 probe-response 样本，随后立即结束
  scan callback。客户端仍要求 SAE 和 PMF。此样本只在本机内存接收，不发射 probe；路径不调用
  `ath10k_start_scan()`、不下发 WMI scan。实际 auth/assoc 仍由设备射频直接发送到该
  BSSID。模块只允许播种一次，后续 scan callback 得到 `-EBUSY`，防止失败后隐式重试。
  参数默认关闭；诊断 observer 不记录 BSSID，受保护的开机服务从设备 root-only 配置加载
  BSSID。第一次直注版本已实机证明 0 WMI/0 probe，但因绕过 mac80211 内部
  BSS rate parser，driver auth 请求返回失败；见
  `out/wpa3-5g-live/direct-hidden-no-scan/first-local-bss-failed-driver-auth-result.json`。
  最终修正版已通过严格编译/modpost、无扫描 WPA3、原生 45 秒 probation 和 LAN SSH。
  受保护的启动配置与当前局限见 [WIFI-CHAN41-TX-REVIEW.md](WIFI-CHAN41-TX-REVIEW.md)。
- `kernel/diagnostics/ath10k-picasso-link-observer.patch`：在上述两个补丁之后应用。
  只读的`picasso_link_observe=1`显式启用项记录scan/roam原因、原有RX过滤之前
  匹配自身AP的beacon计数/status、beacon年龄、延迟失联
  work，以及key命令/完成元数据。不记录地址、密钥或帧载荷；
  不改变callback、用于决策的计数器、key结果、RX
  过滤、beacon/probe定时器或任何保护。WPA2期间保持管理TX日志
  关闭（`picasso_mgmt_status=0`）。实际因果链与限制见
  [WIFI-LINK-LOSS.md](WIFI-LINK-LOSS.md)。

仅在独立或临时备份的、已准备好的6.18.58源码树中应用，使用
匹配的wifi2 config和Module.symvers。沿用现有AArch64 LLVM构建设置，
编译`M=drivers/net/wireless/ath/ath10k`。保留源码/补丁/模块hash；
随后恢复已准备源码和主机基准产物。M=输出
位于源码ath10k目录，**不是**可能已过时的O=模块目录。

将生成的core放到唯一的`/opt/picasso-wifi-trial/modules/`路径；
不得替换已安装的`/lib/modules`文件，不为它运行depmod，也不刷boot。
验证精确原生wifi2/config/FDT、没有活跃WLAN/DSP、私有副本NV
checkpoint、内存和用户态hash后，卸载离线实验Wi-Fi栈，
加载正常ath/mac80211依赖，再以
`picasso_mgmt_status=1 picasso_ht20_only=1`插入精确暂存core。保留独立受保护SNOC模块、
DMS→WLFW设备MAC配置和实际SG监管审计要求。

参数被接受不等于已验证。检查只读Y参数值、
仅HT20的PHY能力、当前/永久设备MAC、实际SG限制，以及
实际channel-context宽度0/1（20_NOHT/20）。保留固件status原值；
ath10k把非零视为未获确认，但没有匹配ABI定义时，不得赋予更具体的
厂商status含义。

使用有界PID-1服务，具有独立ExecStopPost，在等待期间持续检查温度，
启动低于40°C、45°C中止，没有自动DSP恢复。
清理断开/卸载WLAN、停止DSP/私有proxy/TFTP、清空已验证
RMTFS RAM、卸载诊断core，并重新加载未改动的已安装core。核验
其文件hash以及诊断参数不存在。重新检查原始NV/master文件、
已安装文件、boot/保护分区/GPT。Open System auth不需要密码。

实际硬件试验及失败见
[WIFI-TX-DIAGNOSTICS.md](WIFI-TX-DIAGNOSTICS.md)。observer在
原生wifi2上实际运行；HT20变体实际选择了20 MHz，但**没有**修复
三次status-3认证完成。两个补丁均不能证明关联、
DHCP、Internet、持久启用、充电安全或稳定性。

## English

These optional patches are **not** in `kernel/patches/series`, not enabled by
normal builds, and not a production Wi-Fi fix. The parameters default to false,
are read-only after insertion, and apply only to Picasso + ath10k SNOC.

- `kernel/diagnostics/ath10k-picasso-mgmt-observer.patch`: separate read-only
  `picasso_probe_tx_status` logs only probe-request completion frame-control/status,
  ACK RSSI and length; the original `picasso_mgmt_status` remains auth/assoc-only.
  Neither records addresses,
  keys, NV data, packet dumps, synthetic ACKs or altered completion handling.
- `kernel/diagnostics/ath10k-picasso-ht20-only.patch`: opt-in conservative HT20/legacy advertisement;
  remove HT40/SGI40 and VHT capabilities. Does not change calibration, regulatory
  rules/channel flags, power, antenna masks, firmware or protection controls.
- `kernel/diagnostics/ath10k-picasso-scan-tx-observer.patch`: apply after the management observer.
  It is default-off and read-only, with `picasso_scan_status` and
  `picasso_tx_completions`; it records only scan type/reason/frequency/state,
  chan-info frequency/flags/error, and raw data-TX completion status/MSDU count.
  It records no BSS, address, key or payload and does not change scan state, TX
  completion handling, ACK flags or pending queues. It separates scan-stage from
  associated-stage TX failures; it is not a fix. A single 2026-11-27 trial
  actually loaded it, captured scan/chan-info metadata, then unloaded it and passed
  closure checks; there was no association and hence no data-TX completion sample.
- `kernel/diagnostics/ath10k-picasso-channel149-scan-lock.patch`: apply after the scan observer.
  The current default-off, read-only `picasso_channel149_scan_lock` is Picasso-SNOC
  scoped; when enabled every hardware-scan request gets the fixed firmware channel
  set 5745 MHz/channel 149. A 2.4 GHz-only upstream request is therefore never forwarded
  as 2.4 GHz, and off-149 ROC is rejected. It changes the scan target, not regulatory
  tables, channel flags, TX power, calibration, antennas or TX completion. The enhanced
  candidate also logs only privacy-safe request counts—upstream/WMI channels, `n_ssids`
  and passive state, without SSID/MAC—and passes compilation/strict modpost without
  a new RF trial. An earlier fixed-target trial read it back as Y and observed
  12 normally completed 5745 MHz scans and 12 5745 MHz-only
  chan-info records with error 0, no 2.4 GHz scan, no SAE/association and no data TX.
  This validates the firmware-visible scan restriction, not hidden-SSID discovery; see
  `out/wpa3-5g-live/channel149-scan-lock/fixed-target-validation-result.json`.
  A separate earlier reject-if-5745-is-absent version rejected 23 requests before WMI;
  it validates fail-closed rejection only, recorded in
  `out/wpa3-5g-live/channel149-scan-lock/reject-if-absent-validation-result.json`.
- `kernel/diagnostics/ath10k-picasso-direct-hidden-no-scan.patch`: apply after the
  channel lock. `picasso_direct_hidden_no_scan=1` is Picasso-SNOC scoped and requires
  the channel-149 lock. A known BSSID is supplied by a transient root-only module
  parameter; mac80211 synchronously receives one in-memory probe-response sample with
  the approved SSID, 5745 MHz and the matching AP RSN/RSNXE, then the scan callback
  completes immediately. The client still requires SAE and PMF. The sample is receive-only in local memory; nothing is transmitted.
  The path never calls `ath10k_start_scan()` or submits WMI scan. Actual auth/association
  still goes directly to that BSSID over the radio. The seed is strictly one-shot; later
  scan callbacks receive `-EBUSY`, preventing implicit retries after failure. Parameters
  default off. The diagnostic observer does not log the BSSID. The guarded boot service
  supplies it from a root-only device configuration. The first direct-injection version proved zero
  WMI/probe on hardware, but bypassed mac80211's internal BSS-rate parser and the driver
  rejected auth; see
  `out/wpa3-5g-live/direct-hidden-no-scan/first-local-bss-failed-driver-auth-result.json`.
  The final version passed strict compilation/modpost, no-scan WPA3, native 45-second
  probation and LAN SSH. See [WIFI-CHAN41-TX-REVIEW.md](WIFI-CHAN41-TX-REVIEW.md)
  for the guarded boot configuration and remaining limits.
- `kernel/diagnostics/ath10k-picasso-link-observer.patch`: apply after the two patches above. The
  read-only `picasso_link_observe=1` opt-in logs scan/roam reasons, matched own-AP
  beacon counts/status before the existing RX filter, beacon age, delayed-loss
  work and key command/completion metadata. No addresses, keys or frame payloads;
  it does not change callbacks, counters used for decisions, key results, RX
  filtering, beacon/probe timers, or any protection. Leave management TX logging
  off during WPA2 (`picasso_mgmt_status=0`). See
  [WIFI-LINK-LOSS.md](WIFI-LINK-LOSS.md) for actual causality/limitations.

Apply only in a separate/temporarily backed-up prepared 6.18.58 source tree using
matching wifi2 config and Module.symvers. Compile `M=drivers/net/wireless/ath/ath10k`
with the existing AArch64 LLVM build settings. Preserve source/patch/module hashes;
restore the prepared source and baseline host artifacts afterward. The M= output
is in the source ath10k directory, **not** a potentially stale O= module directory.

Stage the resulting core under a unique `/opt/picasso-wifi-trial/modules/` path;
never replace installed `/lib/modules` files, run depmod for it, or flash boot.
After verifying exact native wifi2/config/FDT, no active WLAN/DSP, private-copy NV
checkpoint, memory and userspace hashes, unload the offline experiment Wi-Fi stack,
load normal ath/mac80211 dependencies, then insert the exact staged core with
`picasso_mgmt_status=1 picasso_ht20_only=1`. Keep the separate guarded SNOC module,
DMS→WLFW device-MAC provisioning and actual SG regulatory audit requirements.

An accepted parameter is not verification. Check read-only Y parameter values,
HT20-only PHY capabilities, current/permanent device MAC, actual SG limits and
actual channel-context width 0/1 (20_NOHT/20). Preserve firmware status values;
nonzero is treated as unacknowledged by ath10k, but do not assign a more specific
vendor status meaning without the matching ABI definition.

Use a bounded PID-1 service with independent ExecStopPost, continuous temperature
checks during waits, start below 40°C, abort at 45°C, no automatic DSP recovery.
Cleanup disconnects/unloads WLAN, stops DSP/private proxy/TFTP, clears the validated
RMTFS RAM, unloads diagnostic core, and reloads the untouched installed core. Verify
its file hash and diagnostic-parameter absence. Recheck original NV/master files,
installed files, boot/protected/GPT. No password is needed for Open System auth.

Actual hardware tests and their failures are described in
[WIFI-TX-DIAGNOSTICS.md](WIFI-TX-DIAGNOSTICS.md). The observer was exercised
on native wifi2; the HT20 variant actually selected 20 MHz but did **not** fix the
three status-3 authentication completions. Neither patch establishes association,
DHCP, Internet, persistent enablement, charging safety or stability.

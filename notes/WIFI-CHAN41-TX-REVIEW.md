# 5 GHz 扫描 `idx 41` 与 TX 路径审查 / 5 GHz scan `idx 41` and TX-path review

> 日期 / Date: 2026-11-27。本文是只读源码与现有运行日志审查，不是新射频授权、驱动修复证明或 LAN SSH 恢复声明。 / This is a dated source/log review, not new RF authorization, proof of a driver fix, or a claim that LAN SSH is restored.

## 中文

### 范围与闭合状态

- 本轮只读审查 `src/linux-7.3.1/drivers/net/wireless/ath/ath10k/`、最近一次单次 WPA3-SAE 试验日志以及既有保护代码。
- 没有更改路由器、AP 隔离、凭据、原 NV、监管规则、功率、天线、固件、2.4 GHz 策略或防火墙。
- 试验只尝试一次 `${PRIMARY_SSID}`，未到 READY，未执行第二次关联，也没有 2.4 GHz/fallback；清理完成后 RF 仍关闭、NV work 生命周期干净。

### `chan info: invalid frequency 0 (idx 41 out of bounds)`

`wmi.c` 的 `freq_to_idx()` 从所有注册频道逐个匹配中心频率。找不到时没有返回 `-EINVAL`，而是返回已遍历的频道总数。当前注册清单的总数为 41；固件报告 `frequency=0` 的事件因此得到 `idx=41`。

该值随后在 `ath10k_wmi_event_chan_info_paired()`（或对应 unpaired 路径）被 `idx >= ARRAY_SIZE(ar->survey)` 检查拒绝，所以没有越界写数组。日志表示一次 survey/信道信息事件被忽略，不足以证明扫描失败或 TX completion 失败。

WCN3990/WMI 路径存在一个值得观察的行为差异：

- unpaired 路径先识别 `WMI_CHAN_INFO_FLAG_COMPLETE` 并返回；
- paired 路径先调用 `freq_to_idx()`，再处理 COMPLETE。若完整事件使用 `freq=0`，驱动会打印这条警告并提前返回，未更新 paired survey 状态。

这说明警告可由结束标记产生，也暴露 survey 状态处理的缺口；它不改变 scan completion 的主要状态机。真正的扫描结束由独立的 WMI `SCAN_EVENT_COMPLETED` 路径处理并进入 `__ath10k_scan_finish()`。因此目前证据**不能**把 `idx 41` 当作本次未发现 AP 或 WLAN SSH 不通的根因。

### TX 路径审查

已有关联阶段的历史证据显示大量失败/低速返回路径，但本轮试验停在扫描，未创建 peer，因此没有产生新的数据 TX completion 样本。

源码中数据 TX 与关联后返回路径相关的点是：

- `htt_rx.c` 的 `ath10k_htt_rx_tx_compl_ind()` 将 HTT completion 状态映射为 `ACK`、`NO_ACK` 或 `DISCARD`；
- `txrx.c` 的 `ath10k_txrx_tx_unref()` 只在有效 MSDU ID 上解除 pending TX，并按 completion 状态设置或清除 `IEEE80211_TX_STAT_ACK`；
- 管理帧通过 `HTT_T2H_MSG_TYPE_MGMT_TX_COMPLETION` 单独处理；现有诊断补丁只观察原始 status，不伪造 ACK 或改变该逻辑；
- pending TX FIFO/peer map/MSDU ID 都有范围和有效性检查；当前日志未显示这些检查失败。

因此，未完成扫描与既往“已关联但 TX failure 增长”是两个不同失败阶段。当前只能确认：最近一次扫描没有找到目标；历史关联期 completion/ACK/回包问题仍未根治。不能仅凭 regulatory-audit 频率或 `iw` 超时归因。

### 审计节流的边界

已部署的变更保留每个 monitor 的轻量 `iw reg get` 比较，但把昂贵的完整 raw-nl80211 域/频道审计限制为 30 秒一次，并在监管域或关联变化时强制执行。该变更减少监控负载，没有删除严格核验；启动仍执行完整严格审计。

最近一次试验在初始关联前失败，因而该节流尚未经过一次长时关联后的硬件验证。不能据此宣称已修复先前 `iw` 死锁或 TX 故障。

已离线准备 `kernel/diagnostics/ath10k-picasso-scan-tx-observer.patch`，参数默认关闭、模块插入后只读，并限制在本机 SNOC。它只观察扫描/chan-info 与数据 TX completion 状态/数量，不记录 BSS、地址、密钥或载荷，不改变扫描状态、ACK 或 pending TX 处理。该补丁已通过三补丁顺序 apply check 和单元保护检查。

同版本 7.3.1 的 LLVM 源码编译与严格 modpost 已通过。现存构建目录缺少依赖模块的 `Module.symvers`，且运行时模块关闭 MODVERSIONS；因此只读提取手机当前 mac80211/cfg80211/ath/QMI/Qualcomm-common 的全局定义符号，作为临时 `KBUILD_EXTRA_SYMBOLS` 使用。生成的 `ath10k_core.ko` 明确包含 `picasso_scan_status`、`picasso_tx_completions`，依赖为 `mac80211,cfg80211,ath`，vermagic 为 `7.3.1-picasso-wifi2`；SNOC 依赖正常解析为 `ath10k_core,qmi_helpers,qcom_common`。严格 modpost 没有未定义符号错误。

这仍不是部署验收：本机构建编译器为 clang 23，而原内核记录为 clang 22；临时符号表是运行模块的全局符号可见性检查，不是完整导出符号 provenance，也没有得到匹配工具链重新构建、签名策略复核、安装或加载许可。产物仅在 `out/` 隔离目录，未改动已安装模块、93 项 pin 或设备状态。

### observer 真机结果与扫描边界

在新的一次明确授权下，已只运行一个有界临时 observer 试验，并立即恢复关闭状态。结果：

- `observer` 参数 Y、严格 modpost/同 release vermagic；只临时加载，清理后参数与模块均不存在。
- 只尝试一次 WPA3-SAE/PMF-required `${PRIMARY_SSID}`，19.852 秒后 `nmcli` 返回 3，未进入 SAE/auth/assoc；没有数据 TX completion，也没有 association 后的 LAN SSH 阶段。
- 捕获 342 条 scan 元数据：11 次 start，9 次正常 complete，2 次 cancelled；116 条 chan-info 均为 error=0。
- 11 条 `freq=0` chan-info 的 flags 全为 `1`（`WMI_CHAN_INFO_FLAG_COMPLETE`）。由此确认先前 `idx 41` 是 paired complete marker 的查找失败，不是非法扫描、数组越界或 TX completion 错误。
- 固件扫描确实遍历目标 5745 MHz；固件没有给出 scan START/COMPLETE 内部失败。本次失败在目标 BSS 未交付到连接层，而不是固件拒绝启动扫描。
- 不得把 BSS-channel / foreign-channel 事件解释为收到目标 beacon；它们是频道状态事件，不是 BSS/SSID 结果。

### 2.4 GHz 扫描保护缺口

此次 observer 同时记录到一次 hidden-SSID connection 过程中的 active scan 遍历全部 11 个 2.4 GHz 频道。没有 2.4 GHz 关联、认证、DHCP、fallback，也没有第二个 SSID 尝试，但仅 `band=a` 与当前 profile/driver 路径**没有阻止 2.4 GHz probe 扫描**。这与“仅5GHz/no 2.4GHz”的更严格解释冲突。

历史上，fail-closed 拒绝路径获得过一次真机证据并完成清理复核；该授权没有包含改变频率列表策略。后来用户另行仅授权离线实现固定 5745 注入，完成候选编译；再独立授权单次试验，验证了固件可见的仅 5745 扫描。关联 profile 始终固定为 channel 149，没有改变凭据、功率或监管。

该单次验证实际推翻了“channel=149 限制 hidden-SSID scan”假设：固件仍扫描全部 11 个 2.4 GHz 频道和多个 5 GHz 频道，包括 5745 MHz；这次约 19.871 秒后未发现目标 BSS，未开始 SAE/auth/assoc，没有数据 TX completion。清理完成，峰温 33.1°C，原模块/临时 observer 已恢复或删除，93 pin 一致。候选部署保留 fail-closed：persistent `allow_wifi=false`、`allow_wifi_probation=true`、RF/DSP 关闭；该候选未解决扫描或 WLAN SSH。历史部署记录保留，结果纠正见 `out/wpa3-5g-live/channel149-candidate/validation-correction.json`。

### 真正仅 5 GHz 扫描锁候选

当前补丁 `kernel/diagnostics/ath10k-picasso-channel149-scan-lock.patch` 在 WMI 请求边界实施扫描锁，并可记录不含 SSID/MAC 的请求计数（上层频道数、WMI 频道数、`n_ssids`、passive）以判断 hidden-SSID active probe；增强版本仅离线构建，尚无新射频试验。只读参数 `picasso_channel149_scan_lock=1` 启用时，本机 SNOC 的每次硬件扫描都固定为 5745 MHz/channel 149；上层的纯 2.4 GHz 请求不会作为 2.4 GHz 扫描转发，非 149 ROC 则拒绝。监管表、频道 enabled/disabled 标志、功率、校准及关联完成逻辑均未改变。

一次新授权的固定目标单次试验读回参数为 Y，并记录 12 次 STARTED、12 次 foreign-channel entry 5745、12 次 exit、12 次正常 COMPLETE；12 个实际 chan-info 均为 5745 MHz、error 0，另 12 个 `freq=0` 为 COMPLETE sentinel。一次 STARTED 字段为 5220 MHz，但它不是 dwell/foreign-channel；所有实际扫描频道证据都是 5745，零个 2.4 GHz scan。20.634 秒后仍未 SAE/关联，没有数据 TX。结果见 `out/wpa3-5g-live/channel149-scan-lock/fixed-target-validation-result.json`。因此真正扫描限制已获固件可见证据，但隐藏 SSID 仍未成功发现。

随后一次请求元数据试验记录到 12 个 WMI 请求：上层频道数为 11/13，WMI 每次均为 1；`n_ssids` 为 2/3、`passive=0`，所以全部为 active probe。实际扫描仍全部 5745 MHz、12 次正常 COMPLETE、所有 chan-info error 0，未进入 SAE/assoc，也无数据 TX。见 `out/wpa3-5g-live/channel149-scan-lock/active-probe-validation-result.json`。因此可排除“固定列表缺 5745”与“只 passive 扫描”。管理 observer 已扩展为独立 `picasso_probe_tx_status`，记录 probe request completion 的 frame-control/status/ACK RSSI/长度（不含地址、SSID、载荷）；原 auth/assoc 参数保持 N。第一次兼容性尝试因 service gate 要求 management observer=N 而在扫描前失败，0 attempt、0 observer。独立参数修正版随后获一次射频授权：12 个 active 5745 MHz scan 正常完成，但 host management-TX completion 为 0。代码同时确认 SSID list 被写入 WMI START_SCAN，并由固件 offload 生成 probe，因此 host hook 的 0 不能证明 probe 未发送；只能说明该 host completion 路径未被使用。BSS/SAE/assoc/data TX 仍未出现。见 `out/wpa3-5g-live/channel149-scan-lock/offload-probe-boundary-result.json`。

基于“不得扫描”的新目标，直连补丁 `kernel/diagnostics/ath10k-picasso-direct-hidden-no-scan.patch` 仅在 Picasso SNOC、目标 `${PRIMARY_SSID}`、channel-149 锁启用和已知 BSSID 临时参数齐全时，把一个最小 probe-response 内存样本交给 mac80211 接收路径，然后直接完成 scan callback；完全不进入 `ath10k_start_scan()`/WMI scan，也不发送 probe。实际 SAE/auth/assoc 直接发往该 BSSID。模块只播种一次，后续请求返回 `-EBUSY`。首次实机版本证明没有 WMI scan 或 probe TX，但 cfg80211 直接注入没有更新 mac80211 内部 legacy-rate 数据，因而 driver 拒绝 auth；设备随后自动安全清理，未建立 SSH（`out/wpa3-5g-live/direct-hidden-no-scan/first-local-bss-failed-driver-auth-result.json`）。修正版改用同步本机内存接收路径以填充同一内部 parser 数据；后续另修复了 sysfs readiness 竞态和 probe-response 的 DA。最终一次独立授权试验没有 WMI scan 或 probe TX，成功播种一次 BSS，并记录三次 SAE Authentication completion：frame-control `0x00b0`、status `3`、ACK RSSI raw `0`。因此失败已越过扫描/格式边界，但仍是 firmware 无 ACK/无响应，不是 AP 返回 SAE 拒绝，也未关联或发起 LAN SSH。安全清理完成，RF/DSP 已关闭；结果见 `out/wpa3-5g-live/direct-hidden-no-scan/sixth-mgmt-completion-result.json`。随后操作员改变摆放并获得新的独立授权：两次 SAE auth 与一次 assoc-request completion 均变为 status `0`，同时一次 data MSDU 也 completion `0`；相同 no-scan/零 probe 约束仍保持。这已排除固定摆位下的持续硬件 no-ACK，但 20 秒 bounded activation 仍未到达 association-ready，因而未尝试 LAN SSH。见 `out/wpa3-5g-live/direct-hidden-no-scan/seventh-repositioned-result.json`；清理再次完成。带 RX observer 的下一次单试验确认两次 SAE response 和 assoc response 的 IEEE status 均为 0，实测 AP management RSSI 约 -51 至 -52 dBm；连接确实进入 4-way handshake。随后 wpa_supplicant 明确报告 synthetic Beacon/ProbeResp RSN IE 与 AP 的 3/4 消息 RSN IE 不一致并主动断开（reason 17）。直连 seed 的 RSN 能力已按观测结果纠正为 CCMP、PSK+SAE、PMF capable、BIP-CMAC-128；客户端配置仍保持 PMF required 和仅 SAE。严格构建/保护测试通过，见 `out/wpa3-5g-live/direct-hidden-no-scan/eighth-rx-and-rsn-mismatch-result.json`。RSN 修正后的下一次授权试验已再次通过 SAE 与关联，但 4-way 对 `Beacon/ProbeResp` 缺少 RSNXE 又报 mismatch；AP 的 3/4 中该元素为 `f4 01 20`。seed 已加入对应 RSNXE，PMF required/SAE-only 约束未变，重新严格构建和 634 tests 通过，见 `out/wpa3-5g-live/direct-hidden-no-scan/ninth-rsnxe-mismatch-result.json`。下一次仍需新的单次 RF 授权。

此前“缺少 5745 即拒绝”版本的单次试验读回 Y，23 个请求在 WMI 前被拒，未进入固件扫描；仅验证 fail-closed 拒绝，见 `out/wpa3-5g-live/channel149-scan-lock/reject-if-absent-validation-result.json`。固定目标与拒绝版本均完成清理，当前设备再次 RF/DSP 关闭。

### RSNXE 验证与 LAN SSH 检查缺口（2026-11-28）

随后获授权的单次 RSNXE 验证在 5745 MHz 播种一次 BSS，无 WMI 扫描或 probe TX 记录、无 fallback。WPA3-SAE 四次握手及授权关联通过，CCMP 已验证，客户端保留 PMF required；`nmcli` 在 0.719 秒返回 0，DHCP 获得 `${PHONE_LAN_IP}`。这是临时连接，不是持续服务验收。

手机写出了关联就绪记录，但宿主 runner 未发起 LAN SSH。旧 runner 会在读取到任何 `failed` 状态时立即退出轮询，而 `/run` 的 session 文件可能仍保存上一次失败；旧轮询没有逐次记录，不能还原当时读到的那条状态。本地修正仅接受当前运行中 systemd invocation 和钉住的模块对应的记录，且仅在目标关联已获授权并持有目标 IPv4 地址时执行一次严格核验主机密钥的 SSH。该次试验结束时 runner 修正只经过离线验证。手机清理完成，Wi-Fi 关闭，93 个 pin 一致，USB SSH 可用。私有证据位于仓库根目录相对路径 `out/wpa3-5g-live/direct-hidden-no-scan/tenth-rsnxe-validation-result.json`。

另获授权后，使用相同模块和修正的 runner 再做一次有界试验。连接在 0.714 秒内激活并再次取得 `${PHONE_LAN_IP}`；确认一次 BSS 播种、零 WMI scan/probe TX 记录、无 fallback。宿主在关联获授权且目标 IPv4 已分配后进行了唯一一次 LAN SSH 登录，严格核验主机密钥，0.699 秒返回 0。到期后关闭 Wi-Fi；临时文件和 SNOC 模块均已退出、NV 无 dirty 标记、93 个 pin 一致，USB SSH 再次核验可用。未启用持久 Wi-Fi，未改监管、功率、NV 或防火墙策略。结果见仓库根目录相对路径 `out/wpa3-5g-live/direct-hidden-no-scan/eleventh-lan-ssh-verification-result.json`。后续 RF 激活仍需另行授权。

### 持续运行与开机启动配置（2026-11-28）

用户单独授权持续连接与开机自动连接。现有 7.3.1 启动服务改用通过验证的隔离 core，原生 45 秒 probation 和正式启动使用相同的受保护配置，仅时长不同。仅从已经连接的宿主链路取得 BSSID，不扫描；地址只存设备 root-only 配置及加载参数。更新了 93 个 pin 中受影响的记录，未替换 `/lib/modules` 中的原始 core。新配置先保持 RF 禁用，精确匹配模块及配置的原生 probation 通过且安全清理后，才授权一次正式启动。

正式服务以 WPA3-SAE、PMF required 在 5745 MHz 连接；唯一一次严格主机密钥校验 LAN SSH 到 `${PHONE_LAN_IP}` 返回 0（0.552 秒）。后续只读核验时服务仍在线，93 个 pin 匹配，USB SSH 可用。服务已启用开机启动，未进行重启验收；连接丢失会关闭 WLAN，不自动重连或 fallback。没有改变监管、射频功率、NV 或防火墙策略。根目录相对路径 `out/wpa3-5g-live/direct-persistent-start-output.log` 和 `out/wpa3-5g-live/direct-persistent-single-lan-check.json` 保存私有记录，不是重放指令。

### 重启后的 NV 阻断与恢复设计

后续实际重启时，开机服务在射频启动前拒绝继续：旧启动的 `dirty.json` 仍在，三份普通 NV 工作副本有一份不匹配最后关闭检查点。记录不能证明这是强制重启还是清理失败。通过 USB SSH 恢复访问后，经单独授权归档旧副本和标记，只从已验证的普通只读备份恢复工作副本；一次受保护的无扫描启动及一次严格 LAN SSH 验证成功。这修复了当时的连接，不是重启修复。

代码中的 `nv_reboot_rollback` 是固定 BSSID 直连配置的显式选择项，需要完全对应的新原生 probation 证明。服务在 RMTFS 获得文件之前，从匹配上次干净检查点的三份普通文件生成 root-only 只读快照（24 MiB），并把对应哈希写入运行标记。下次启动如果看到这类旧 boot 标记，且 WLAN/DSP 均关闭、无工作文件描述符、温度低于 40°C，则验证快照、归档被中断的工作文件、恢复并验证快照，最后归档旧标记。恢复中断时保留标记和原始归档，后续启动仍可恢复。不会把中断数据标记为干净，也不触及裸分区、原始备份、校准或凭据。当前 boot 的标记、没有快照引用的旧标记或验证失败仍需人工处理。

此方案不改变一次自动连接、WPA3-SAE/PMF、5745 MHz、无扫描、无 fallback 或重试的要求。软件测试覆盖干净启动、异常关机后的回滚、拒绝坏快照与再次中断后的恢复。

2026-11-28 经授权部署此配置。先正常停止旧服务并验证 NV 检查点关闭，新配置的原生 45 秒 probation 通过且完成清理，随后仅执行一次正常重启。新 boot 未手动启动 Wi-Fi：开机服务自动在 5745 MHz 连上，记录一次本地 BSS 播种、启用受保护 NV 快照、零重启，94 项资产一致。对 `${PHONE_LAN_IP}` 的唯一一次严格 LAN SSH 检查返回 0（0.497 秒），Wi-Fi 保持在线。证据位于仓库根目录相对路径 `out/wpa3-5g-live/sealed-nv-reboot-once/`，不可重放。此实机结果验证干净重启，不验证强制断电或实机异常恢复。

### 宿主机对照与本次扫描边界

只读对照显示，Picasso 失败试验期间对应的宿主机当前仍能关联 `${PRIMARY_SSID}` 的 5 GHz/5745 MHz AP。Picasso 日志从 supplicant 扫描状态持续到 20 秒预算耗尽，没有 BSS、SAE、auth 或 assoc 事件。

驱动在 11:52:59–11:53:21 期间记录 9 次 `freq=0/idx 41`，分布在扫描仍持续的时间里；由于当前模块只加载 QMI debug mask，缺少 scan reason/event-type/chan-info flags，不能仅从间隔判断每次事件语义。现有证据支持“本次是 Picasso 扫描阶段未获得目标，非关联后 TX 路径”的阶段分类，也降低“AP 当时完全不存在”的优先级，但不证明 AP 在失败的每一秒都可见，也不定位固件扫描失败原因。

### 下一次最小证据计划（需另行射频授权）

只在一次新的明确授权下进行：

1. 仍仅允许 `${PRIMARY_SSID}` 的 5 GHz HT20、WPA3-SAE、PMF required；禁止 2.4 GHz 和 fallback。
2. 观察不含地址/密钥/载荷的 WMI scan event reason、channel frequency、state，以及 chan-info `freq/cmd_flags`。
3. 关联成立后，以只读调试日志记录 data/management TX 的原始 completion status、有效/无效 MSDU ID 是否增加，禁止记录帧内容。
4. 同时保存 station 速率、失败 TX、网关 ping 和宿主机入站 SSH 的最小时间线。
5. 若扫描或关联在既有单次预算内失败，直接清理，不重试；完成后重新验证 RF、DSP、NV work、93 项 pin 和 USB SSH。

## English

### Scope and closed state

- This review is read-only: the 7.3.1 ath10k sources, the latest single WPA3-SAE trial logs, and existing guard code.
- No router/AP-isolation, credential, original-NV, regulatory, power, antenna, firmware, 2.4 GHz or firewall policy change was made.
- The trial attempted `${PRIMARY_SSID}` once only, did not reach READY, did not retry, and did not use 2.4 GHz/fallback. Cleanup completed; RF remains off and the NV work lifecycle is clean.

### `chan info: invalid frequency 0 (idx 41 out of bounds)`

In `wmi.c`, `freq_to_idx()` walks all registered channels for a center-frequency match. On no match it returns the number of traversed channels rather than `-EINVAL`. With the current 41-channel inventory, a firmware event carrying `frequency=0` produces `idx=41`.

The paired/unpaired handlers then reject `idx >= ARRAY_SIZE(ar->survey)`, so no out-of-bounds array write occurs. The warning only proves that one survey/channel-information event was ignored; it does not prove scan or TX-completion failure.

A relevant asymmetry exists in the WCN3990/WMI path:

- the unpaired handler recognizes `WMI_CHAN_INFO_FLAG_COMPLETE` before lookup;
- the paired handler performs the frequency lookup first. A completion event with `freq=0` warns and returns before paired survey state is updated.

This can explain the warning and a survey-state gap. It does not replace the separate WMI scan-completion state machine: `SCAN_EVENT_COMPLETED` calls `__ath10k_scan_finish()`. Consequently `idx 41` is **not established** as the cause of the target not being found or LAN SSH failure.

### TX-path review

Historical associated-state evidence showed a low return rate and many failed transmissions. The latest trial stopped during scan before peer creation, so it produced no new data-TX completion sample.

The relevant associated-state path is:

- `ath10k_htt_rx_tx_compl_ind()` maps HTT completion to ACK, NO_ACK or DISCARD;
- `ath10k_txrx_tx_unref()` validates the MSDU ID and releases pending TX, then sets/clears `IEEE80211_TX_STAT_ACK`;
- management TX uses the separate `HTT_T2H_MSG_TYPE_MGMT_TX_COMPLETION` handler. The existing observer reports raw status without synthesizing ACK or changing results;
- pending-TX, peer-map and MSDU-ID bounds checks exist; the current logs show no failure from those guards.

The latest scan-stage failure and the earlier associated-stage TX failures are distinct. The available evidence establishes neither an `idx 41` root cause nor a causal link from audit cadence or `iw` timeout to TX failure.

### Audit-throttling boundary

The deployed change retains the lightweight `iw reg get` comparison in every monitor pass, but limits the expensive full raw-nl80211 domain/channel audit to once per 30 seconds, with forced audits on regulatory-domain or association changes. Strict startup auditing remains intact.

The latest trial failed before initial association, so the throttle is not yet hardware-validated through an associated interval. It must not be represented as fixing the earlier `iw` timeout or TX problem.

The offline-only `kernel/diagnostics/ath10k-picasso-scan-tx-observer.patch` is now prepared. Its parameters default off and are read-only after insertion; it is scoped to this device's SNOC. It observes only scan/chan-info fields and data-TX completion status/count, records no BSS, addresses, keys or payloads, and does not alter scan state, ACKs or pending-TX handling. The three-patch apply sequence and unit guard checks pass.

The same-version 7.3.1 LLVM source compilation and strict modpost pass. The retained build directory lacks dependency `Module.symvers`, and the live modules disable MODVERSIONS, so global definitions were read-only extracted from the phone's current mac80211/cfg80211/ath/QMI/Qualcomm-common modules and used as temporary `KBUILD_EXTRA_SYMBOLS`. The resulting `ath10k_core.ko` exposes `picasso_scan_status` and `picasso_tx_completions`, depends on `mac80211,cfg80211,ath`, and has `7.3.1-picasso-wifi2` vermagic; SNOC dependencies resolve as `ath10k_core,qmi_helpers,qcom_common`. Strict modpost reports no undefined symbols.

This remains short of deployment acceptance. The host compiler is clang 23 while the original kernel records clang 22; the temporary table proves runtime-module global-symbol visibility, not complete exported-symbol provenance. There has been no matching-toolchain rebuild, signature-policy review, installation permission or loading permission. Artifacts are isolated under `out/`; installed modules, all 93 pins and device state are unchanged.

### Observer hardware result and scan-stage boundary

Under a fresh explicit grant, exactly one bounded temporary-observer trial ran and was immediately closed. Results:

- Observer parameters were Y; strict modpost and the matching release vermagic passed. It was loaded temporarily only; parameters and module were absent after cleanup.
- Exactly one WPA3-SAE/PMF-required `${PRIMARY_SSID}` attempt occurred. `nmcli` returned 3 after 19.852 seconds, before SAE/auth/association; there were no data-TX completions and no associated-state LAN SSH opportunity.
- 342 scan observations were captured: 11 starts, 9 normal completions and 2 cancellations. All 116 chan-info events had error 0.
- Every one of the 11 `freq=0` chan-info events had flags 1 (`WMI_CHAN_INFO_FLAG_COMPLETE`). This confirms that the earlier `idx 41` warning is failed lookup of a paired completion marker, not an invalid scan, array overflow or TX-completion error.
- Firmware scan visited the target 5745 MHz and did not report START/COMPLETE internal failure. The run failed because the target BSS was not delivered to the connection layer, not because the firmware refused to start scanning.
- BSS-channel/foreign-channel events are channel-state events, not evidence that the target beacon/SSID was received.

### 2.4 GHz scan-protection gap

The observer also captured active hidden-SSID scanning across all 11 2.4 GHz channels. There was no 2.4 GHz association, authentication, DHCP, fallback or second SSID attempt, but current `band=a` plus the profile/driver path **did not prevent 2.4 GHz probe scans**. That conflicts with the strict interpretation of “5 GHz only/no 2.4 GHz.”

Historically, the scan-request restriction had one hardware validation for fail-closed rejection followed by verified cleanup; that grant did not cover a different frequency-list policy. The fixed-5745 injection was later authorized separately for offline implementation, then for exactly one trial. The connection profile remained fixed to channel 149; no credential, power or regulatory setting changed.

That single trial disproved the hypothesis that `channel=149` limits hidden-SSID scanning: firmware still scanned all 11 2.4 GHz channels and multiple 5 GHz channels, including 5745 MHz. After about 19.871 seconds no target BSS arrived, so SAE/auth/association never began and no data-TX completion existed. Cleanup completed, peak temperature was 33.1°C, original modules/temporary observer were restored or removed and all 93 pins matched. The candidate remains fail-closed: persistent `allow_wifi=false`, `allow_wifi_probation=true`, RF/DSP off. It did not solve scan or WLAN SSH. The original deployment record is retained; its correction is `out/wpa3-5g-live/channel149-candidate/validation-correction.json`.

### True 5 GHz scan-lock candidate

Current patch `kernel/diagnostics/ath10k-picasso-channel149-scan-lock.patch` enforces at the WMI request boundary and now has an offline-built privacy-safe request counter (upstream/WMI channels, `n_ssids`, passive; no SSID/MAC) for hidden-SSID active-probe diagnosis; this enhancement has no new RF trial. With read-only `picasso_channel149_scan_lock=1`, every Picasso SNOC hardware scan receives only 5745 MHz/channel 149; a 2.4 GHz-only upstream request cannot become a 2.4 GHz scan, and off-149 ROC is rejected. Regulatory tables, channel flags, power, calibration and association completion logic are unchanged.

One newly authorized fixed-target trial read the parameter as Y and recorded 12 STARTED, 12 foreign-channel entries at 5745, 12 exits and 12 normal COMPLETE events. All 12 actual chan-info frequencies were 5745 MHz with error 0; another 12 `freq=0` records were COMPLETE sentinels. One STARTED field was 5220 MHz, but STARTED is not a dwell/foreign-channel field; all actual scan-channel evidence is 5745, with zero 2.4 GHz scans. After 20.634 seconds there was still no SAE/association or data TX. See `out/wpa3-5g-live/channel149-scan-lock/fixed-target-validation-result.json`. The firmware-visible restriction is validated, but hidden-SSID discovery still did not succeed.

A following request-metadata trial recorded 12 WMI requests: upstream channel counts were 11/13, each WMI set had one channel, `n_ssids` was 2/3 and `passive=0`, so all were active probes. Actual scans remained 5745 MHz only, with 12 normal completions and zero chan-info errors; no SAE/association or data TX followed. See `out/wpa3-5g-live/channel149-scan-lock/active-probe-validation-result.json`. Missing 5745 and passive-only scanning are ruled out. The management observer now has independent `picasso_probe_tx_status` for probe-request completion frame-control/status/ACK RSSI/length, without address, SSID or payload; auth/assoc remains N. The first compatibility run hit the original service gate before scanning (0 attempts, 0 observer records). The separate-parameter candidate later received one RF grant: 12 active 5745 MHz scans completed normally, but host management-TX completions were zero. Source confirms the SSID list is serialized into WMI START_SCAN and the firmware offloads probe generation, so zero at the host hook does not prove no probe was transmitted; it only shows that this host completion path was not used. No BSS/SAE/association/data TX appeared. See `out/wpa3-5g-live/channel149-scan-lock/offload-probe-boundary-result.json`.

For the new “do not scan” requirement, `kernel/diagnostics/ath10k-picasso-direct-hidden-no-scan.patch` only acts on Picasso SNOC, for `${PRIMARY_SSID}`, with the channel-149 lock and a known transient BSSID. It feeds one minimal in-memory probe-response sample through mac80211's receive path and completes the scan callback directly, never entering `ath10k_start_scan()`/WMI scan and never transmitting a probe. Actual SAE/auth/association goes directly to that BSSID. The seed is one-shot; later requests return `-EBUSY`. The first hardware version proved no WMI scan or probe TX, but direct cfg80211 injection bypassed mac80211's internal legacy-rate parser, so the driver rejected auth; safe cleanup completed and SSH was not established (`out/wpa3-5g-live/direct-hidden-no-scan/first-local-bss-failed-driver-auth-result.json`). The correction uses the synchronous local-memory receive path to populate that same parser; later fixes also addressed the sysfs-readiness race and the probe-response DA. The final separately authorized trial issued no WMI scan or probe TX, seeded one BSS successfully and recorded three SAE Authentication completions with frame-control `0x00b0`, status `3` and raw ACK RSSI `0`. The trial therefore passed scan/format handling but still ended with firmware no-ACK/no-response, not an AP SAE rejection; there was no association and no LAN SSH attempt. Safe cleanup completed and RF/DSP is closed; see `out/wpa3-5g-live/direct-hidden-no-scan/sixth-mgmt-completion-result.json`. With a newly authorized physical reposition, two SAE Authentication and one association-request completion changed to status `0`, and one data MSDU also completed with status `0`, while the same no-scan/zero-probe boundary remained. This excludes persistent TX no-ACK at that location, but the 20-second bounded activation still did not reach its association-ready gate, so LAN SSH was not attempted. See `out/wpa3-5g-live/direct-hidden-no-scan/seventh-repositioned-result.json`; cleanup completed again. The next one-shot RX-observer trial confirmed IEEE status 0 on both SAE responses and the association response, with AP-management RSSI around -51 to -52 dBm; the link genuinely reached the 4-way handshake. wpa_supplicant then reported that the synthetic Beacon/ProbeResp RSN IE did not match the AP's 3/4-message RSN IE and disconnected locally (reason 17). The seed RSN capabilities are now corrected to CCMP, PSK+SAE, PMF-capable and BIP-CMAC-128 while the client profile remains PMF-required and SAE-only. Strict build/guards pass; see `out/wpa3-5g-live/direct-hidden-no-scan/eighth-rx-and-rsn-mismatch-result.json`. The next authorized trial again passed SAE and association, then the 4-way check found a separate missing-RSNXE mismatch: the AP's 3/4 message contained `f4 01 20`. The matching RSNXE is now included in the seed without changing PMF-required/SAE-only policy; strict build and 634 tests pass. See `out/wpa3-5g-live/direct-hidden-no-scan/ninth-rsnxe-mismatch-result.json`. A further one-shot RF grant is required.

The earlier reject-if-5745-is-absent candidate read Y and rejected 23 requests before WMI, never entering firmware scanning; that validates fail-closed rejection only, recorded in `out/wpa3-5g-live/channel149-scan-lock/reject-if-absent-validation-result.json`. Both versions were cleaned up; the device is again RF/DSP closed.

### RSNXE validation and the missed LAN SSH check (2026-11-28)

The next authorized one-shot RSNXE trial seeded one BSS at 5745 MHz, with no WMI scan or probe-TX observations and no fallback. The WPA3-SAE four-way handshake and authorized association passed with CCMP and the client still requiring PMF. `nmcli` returned 0 after 0.719 seconds, and DHCP assigned `${PHONE_LAN_IP}`. This was a temporary connection, not persistent-service acceptance.

The phone wrote a ready record, but the host runner did not attempt LAN SSH. The old runner stopped polling on any `failed` status even though the `/run` session file can still hold an earlier failure; the old runner did not log each poll, so the exact record it read is unknown. The local fix accepts only a record for the running systemd invocation and pinned module, and makes one strict host-key-verified SSH check only after authorized association and assignment of the target IPv4 address. At the end of that trial the runner fix had only been verified offline. Cleanup completed, Wi-Fi was off, all 93 pins matched, and USB SSH worked. Private evidence is at the repository-root-relative path `out/wpa3-5g-live/direct-hidden-no-scan/tenth-rsnxe-validation-result.json`.

A separately authorized bounded trial then used the same module and the corrected runner. The connection activated in 0.714 seconds and obtained `${PHONE_LAN_IP}` again. Observations showed one BSS seed, zero WMI scans or probe TX, and no fallback. After authorized association and assignment of the target IPv4 address, the host performed exactly one strict host-key-verified LAN SSH login, which returned 0 in 0.699 seconds. At the end of the window, Wi-Fi was shut down. The temporary files and SNOC module were gone, there was no dirty NV marker, all 93 pins matched, and USB SSH was verified again. Persistent Wi-Fi was not enabled, and regulatory, power, NV and firewall policy were unchanged. See the repository-root-relative `out/wpa3-5g-live/direct-hidden-no-scan/eleventh-lan-ssh-verification-result.json`. Further RF activation still requires separate authorization.

### Continuous operation and boot configuration (2026-11-28)

The operator separately approved leaving Wi-Fi connected and enabling boot autoconnect. The existing 7.3.1 boot service uses the verified isolated core; the native 45-second probation and the normal service use the same guarded configuration apart from duration. The BSSID was obtained solely from an existing host link without a scan and is retained only in the device's root-only configuration and load-time parameter. The affected entries of the 93-pin manifest were updated; the original core under `/lib/modules` was not replaced. The new configuration stayed RF-disabled until the matching native probation passed and cleaned up safely; only then was the normal service authorized and started once.

The normal service connected at 5745 MHz with WPA3-SAE and PMF required. The single strict host-key-verified LAN SSH check to `${PHONE_LAN_IP}` returned 0 in 0.552 seconds. A subsequent read-only check confirmed that the service was still connected, all 93 pins matched, and USB SSH worked. Boot autoconnect is enabled but was not tested by rebooting. A lost link closes WLAN without automatic reconnection or fallback. Regulatory, RF power, NV and firewall policies were unchanged. Private records at the repository-root-relative `out/wpa3-5g-live/direct-persistent-start-output.log` and `out/wpa3-5g-live/direct-persistent-single-lan-check.json` are evidence, not replay instructions.

### Reboot-time NV refusal and recovery design

A later real reboot failed before enabling RF: an earlier boot's `dirty.json` remained, and one of the three ordinary NV working copies did not match the last closed checkpoint. Retained evidence does not establish whether the reboot was forced or cleanup failed. After USB SSH was restored, a separately authorized repair archived the files and marker and restored only working copies from verified, ordinary read-only backups. One guarded no-scan start and one strict LAN SSH check succeeded. That recovered the connection at the time, not the reboot path.

The `nv_reboot_rollback` code is an explicit opt-in for the pinned-BSSID profile, requiring a new exact native probation proof. Before allowing RMTFS to open the files, the owner seals a root-only read-only snapshot (24 MiB) of the three ordinary copies matching the last clean checkpoint, then records their hashes in the owner marker. If a later boot sees such a marker, and WLAN/DSP are offline, no work descriptors are held, and temperature is below 40°C, it verifies the seal, archives interrupted working copies, restores and verifies the clean set, and only then archives the old marker. If interrupted again, it retains the marker and original archive for recovery on a later boot. It never adopts interrupted data as clean or accesses raw partitions, the original backups, calibration or credentials. Same-boot markers, older markers without a seal reference, and verification failures still require operator review.

The design keeps one automatic connection, WPA3-SAE/PMF, 5745 MHz, no scans, no fallback and no retries. Software tests cover clean boot, rollback after an interruption, refusal of a bad seal, and recovery after an interrupted restore.

The operator approved deployment on 2026-11-28. The old service stopped cleanly with a verified closed NV checkpoint. The new configuration passed a native 45-second probation and cleanup, then the phone was rebooted normally once. No manual Wi-Fi start was made on the new boot: the enabled service connected automatically at 5745 MHz, recorded one local BSS seed, armed the sealed NV checkpoint, and had zero restarts. All 94 assets matched. The single strict LAN SSH check to `${PHONE_LAN_IP}` returned 0 in 0.497 seconds, and Wi-Fi was left online. Evidence is under the repository-root-relative `out/wpa3-5g-live/sealed-nv-reboot-once/`; it is not replay authorization. This hardware result validates a clean reboot, not a forced power loss or hardware validation of interrupted shutdown recovery.

### Host comparison and this scan-stage boundary

A read-only comparison shows the host remains associated to the `${PRIMARY_SSID}` 5 GHz AP at 5745 MHz. Picasso's failed trial stayed in supplicant scan state until its 20-second budget expired, with no BSS, SAE, authentication or association event.

The driver logged nine `freq=0/idx 41` warnings from 11:52:59 through 11:53:21 while scan remained active. Because the live module loads only the QMI debug mask, scan reason/event type/chan-info flags are absent, so event semantics cannot be inferred from spacing alone. The evidence supports classifying this run as a Picasso scan-stage failure, not an associated-state TX failure, and lowers the priority of the AP being entirely absent. It neither proves continuous AP visibility at every failure instant nor identifies the firmware scan root cause.

### Next minimal-evidence trial (fresh RF authorization required)

Only after a new explicit grant:

1. Permit one `${PRIMARY_SSID}` 5 GHz HT20 WPA3-SAE association with required PMF; no 2.4 GHz and no fallback.
2. Observe WMI scan-event reason/channel/state and chan-info frequency/flags without addresses, keys or payloads.
3. After association, observe only raw data/management completion status and invalid/valid MSDU-ID behavior without frame content.
4. Align station rate/TX-failure, gateway-ping and host inbound-SSH evidence on one short timeline.
5. On failure within the existing single-attempt budget, clean up without retry; then revalidate RF, DSP, NV work, all 93 pins and USB SSH.

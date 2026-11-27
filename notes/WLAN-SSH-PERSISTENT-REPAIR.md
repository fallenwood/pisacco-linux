# WLAN SSH 持久修复与验证边界 / Persistent WLAN SSH repair and validation limits

> 2026-11-06 阶段记录，非实时状态或再次操作许可。代码和 `out/` 路径相对于仓库根目录；私有地址、SSID、MAC、主机接口、boot/会话/PID 标识、摘要和原始日志只保存在受保护产物。 / Dated 2026-11-06 stage record, not live state or replay permission. Code and `out/` paths are repository-root-relative; private addresses, SSIDs, MACs, host interfaces, boot/session/PID identifiers, digests and raw logs stay in protected artifacts.

## 中文

### 新故障，不改写此前验收

用户报告无法通过 WLAN SSH。只读检查确认旧 WLAN 地址不能完成邻居解析，但严格主机密钥的 USB SSH 可用，仍为同一次已验收的 Fedora 45 / `7.3.1-picasso-wifi2` 启动，sshd、屏幕/getty 和提前降温服务仍正常。

Wi-Fi 主服务在 **13:46 UTC** 以 `RuntimeError: Regulatory state changed during raw dump` 退出，状态 `failed_safety_shutdown`，WLAN 接口和 SNOC 已卸载；这不是 SSH 密码/密钥拒绝，也不是一次新重启。此前记录的温度峰值39.8°C，低于65°C中止线。DNF makecache 另有失败，本轮没有把它当 SSH 原因或重试 DNF。

原控制器报告 `safe_cleanup_complete`。另一个进程确认 DSP offline、辅助进程无活动 PID、dirty 已不存在且未被手工删除、3个普通工作文件匹配关闭 checkpoint、没有工作文件或 RMTFS 打开描述符。共享 RAM 清零字节数来自原清理记录，本轮没有重新读 RAM、原始 NV、PON/RTC/PMIC 或 boot 分区。

完整日志中有 **19次 reason-3 断开**，记录未带 `locally_generated=1`，随后重新关联；未出现本轮 beacon-loss 事件。Country IE 为 US，每次关联后有 CN/交集变化。不能把这一轮等同历史6.18固件 beacon-miss 原因，也不能单凭 reason-3 断定 AP 的具体策略。之后的删钥 `-110` 不应冒充最初密码错误。

对已保存的失败 raw dump 使用**原来未放宽的、实际已安装版本的严格 CN auditor**离线复核：41个信道完整匹配，24个可用20MHz信道及功率/DFS/室内/no-IR等检查通过。旧代码没有保存第二次域读数，因此不能重建该次完整 before/after，也不把重放称为新硬件验收。

### 用户授权与持久代码修复

用户随后要求 `establish a permanent fix`。范围为 WLAN 控制器修复、必要的受保护启停/新证明和联网验证；不含手机重启、刷写、原始 NV 恢复、路由器管理、regdb/固件/校准改动、PON/RTC/PMIC 操作或故意加热。

1. **稳定、完整的监管快照，而不是忽略错误。** `tools/wifi-cn-raw-radio-service.py` 在最多3秒内最多取得2份完整 dump。第一份 raw 及其 before/after 两个域端点，必须先分别通过原严格 auditor；仅已验证的 CN/`98` 域变化允许再做一次纯读取。第二份必须具有完全相同的前后域文本、新鲜完整 raw、同 PHY 与永久 MAC 身份。不会把第一份混合快照直接当成功。
2. 超功率/缺失室内、DFS或no-IR、外来域端点、错误身份/来源、缺失信道、不完整或 interrupted dump **第一时间失败，不进入读取重试**。第二次仍变或超时同样停机。保留 Country IE 处理、固定 CN reference、签名 regdb、完整信道清单及20MHz限制。没有射频重启循环或放宽发射限制。
上述“不重试真实违规”针对 `observe_channels` 和持久运行路径；继承的有界启动关联验收重试没有在本轮重写。

3. 新代码保存 `effective_after`，每次已验证过渡以独占 root0600 `regulatory-transition-<capture-token>.json` 记录并 fsync，保留原始前后域/raw；不覆盖前次失败。`<capture-token>` 是私有采集标识占位符，不是可重放路径。
4. **恢复持久 radio 路径遗漏的真实 gateway keepalive。** `tools/wifi-radio-service.py` 仅在严格审计完成、批准 SSID 已授权且20MHz的链路上，至多每5秒向当前 IPv4 gateway 发送一个绑定 WLAN 的 ICMP 请求，命令时限3秒、单包等待1秒。检查 IPv4 地址和路由确实走 WLAN；DHCP尚无gateway时等待，不虚构网络状态。无应答不冒充互联网验证，不修改 AP、beacon/密钥检测或自动重连策略。

Keepalive 原本已存在于普通 probation monitor，而持久 radio loop 未调用它。恢复这条路径可提供真实轻量网络活动，但**AP因何发起断开仍未被证明，keepalive有效不等于已证明 AP idle 策略根因**。不取消安全停机，不启用通用自动激活或恢复循环。

### 实际部署与新证明

先归档旧运行时、失败 session/cleanup/journal、关闭 checkpoint 和旧证明，未复制凭据或普通 NV 数据内容。仅在 RF/DSP 已关闭、dirty 缺席且普通 checkpoint 匹配时，原子保留 xattr 部署：10个源/绑定/配置文件经过安装，其中7个字节内容实际改变。模块、基础 worker、固件、BDF/校准、regdb、NM profiles、systemd 单元与屏幕代码未改变，屏幕 owner 保持。

所有新源码与父子摘要、完整93资产清单重新绑定；先 `allow_wifi=false`、只允许新 probation。17项新模拟测试及全套 **557项（536通过、21跳过、零失败/错误）**通过。

新45秒原生 probation 返回 `passed_bounded_probation`，真实授权/20MHz/MAC/DNS及证书HTTPS通过，峰值 **33.4°C**，启动至清理总计约85.05秒。随后 DSP/WLAN关闭、dirty缺席、普通关闭 checkpoint 和无打开描述符独立确认。只根据此新结果生成新证明，保留旧证明及原始历史同意字段；新授权另记为本轮用户请求，不伪造用户的新逐字请求。

**本轮新 RMTFS helper 在退出时再次发生 `TimeoutError: Root controller lease expired`。** 父 probation 单元成功且清理记录安全；helper报告停止，独立确认无活动 PID/打开文件且 DSP offline。该异常已复核归档并保持 failed，没有 `reset-failed`，不宣称辅助进程退出生命周期已修复。它不同于持续运行中的监管竞态，也不能被新的主单元成功掩盖。

之后关闭 probation 授权，按新证明只启动一次持久 Wi-Fi。实际连接5GHz，严格非USB IPv4和IPv6 SSH及分别绑定 WLAN、无代理、证书校验的双栈HTTPS通过。存在属于新 RF owner 的合法 live dirty；它必须保留，不能拿正在变化的工作副本与旧关闭 checkpoint 比较后强行恢复。

### 持续与重关联验证

独立 **22分钟 USB-only idle 观察通过**：1323.77秒、263个样本，无断开事件/重启/owner或合法dirty变化，93资产不变，采样峰值 **36.1°C**。不注入 WLAN SSH、ping或HTTPS探针，不关闭正常NTP等后台服务。IPv4 ICMP `OutEchos` 增加148；这是系统计数，不单独证明每包归因或AP idle根因。

随后只做一次批准的**同一5GHz profile正常 down/up**，使用既有原生 passwd-file，不导出/读取凭据内容，不重启射频会话。原 owner/boot、live dirty和严格CN审计继续保持；约65秒重关联/观察窗口后，新鲜 RSN CCMP、双栈证书HTTPS和严格非USB IPv4/IPv6 SSH通过。持久主服务与当前两个helper保持active、`NRestarts=0`，原开机单元仍enabled。最终控制器累计温度峰值 **36.4°C**。

受控 down/up 有一次预期的 `reason=3 locally_generated=1`，**不是22分钟窗口中的自发AP断开**。删钥路径仍记录 `failed to install key ... -110` / `failed to remove key ... -110`，之后新CCMP/TLS成功；不宣称固件密钥生命周期已修复。

本轮原生读取均稳定，没有触发第二份快照刷新；补读路径由17项模拟测试及“实际重定位7.3.1函数＋旧raw＋合成域端点”的离线夹具覆盖，后者不是旧第二读数重建或新硬件采集。因此不把当前可用和持久安装等同长期稳定或永久根治。

持久修复指代码/摘要/证明安装后继续由原开机单元使用；**不是新的重启验收或永不掉线保证**。真实违规仍必须停机。历史AP断开、删钥超时、helper退出租约、充电/异常断电和耐久仍需独立验收。

### 证据和后续边界

`out/wlan-ssh-inspection/` 保留最初 WLAN/USB 探针、原始检查、独立关闭状态与小型失败归档。`out/wlan-permanent-fix/` 保留深度日志、旧运行时、历史raw复核、部署计划与收据、主机测试、新 probation、helper退出复核、新证明/启动和双栈SSH/HTTPS，以及USB观察产物。手机备份位于 root0700 `/var/lib/picasso-wlan-review/permanent-fix1/`；不公开里面的私有标识和摘要。第一次最终只读复核使用错auditor参数而报 `TypeError`，没有射频控制动作；保留空stdout/原stderr，修正API后的v2复核通过，未重启Wi-Fi。旧失败、旧证明和 [原屏幕自启动验收](FEDORA-45-SCREEN-AUTOSTART.md)保持历史事实。

没有 `reset-failed`、手动清dirty、原始NV或新的PON/电源授权。40°C被动降温、110°C critical、Wi-Fi/屏幕65°C软件门槛、PID启动时间租约、watchdog、监管/MAC/NV及独立清理保护保留。此页不授权重放已完成启停、证明或采样。

## English

### New failure, without rewriting earlier acceptance

The user reported unavailable WLAN SSH. Read-only inspection found neighbor resolution failing for the old WLAN address, while strict-host-key USB SSH worked. Fedora45 / `7.3.1-picasso-wifi2` remained in the same accepted boot; sshd, screen/getty and early cooling remained healthy.

At **13:46 UTC**, the Wi-Fi service exited with `RuntimeError: Regulatory state changed during raw dump`, recording `failed_safety_shutdown` and unloading WLAN/SNOC. This was not an SSH password/key rejection or new reboot. The recorded39.8°C peak was below the65°C abort limit. DNF makecache had a separate failure; it was neither assumed the SSH cause nor retried.

The controller reported `safe_cleanup_complete`. An independent process confirmed DSP offline, helpers without live PIDs, dirty absent without manual deletion, three ordinary work files matching the closed checkpoint, and no open work/RMTFS descriptors. Shared-RAM clearing bytes come from the original cleanup record; no new RAM, raw NV, PON/RTC/PMIC or boot-partition read.

Complete logs show **19 reason-3 disconnects**, without `locally_generated=1`, followed by reassociation. No beacon-loss event was recorded in this run. Country IE advertised US, with subsequent CN/intersection changes at association. This is not automatically the historical6.18 firmware beacon-miss cause and does not establish a specific AP policy. Later key-removal `-110` must not be presented as an initial password failure.

Offline verification of the preserved failed raw dump using the **original unrelaxed installed strict CN auditor** passed: complete41-channel inventory,24 eligible20MHz channels and power/DFS/indoor/no-IR checks. The old collector did not preserve the second domain read, so its full before/after cannot be reconstructed; replay is not new hardware acceptance.

### Authorization and persistent code changes

The user then requested `establish a permanent fix`: WLAN-controller changes, necessary guarded lifecycle/new proof and network verification. No phone reboot, flashing, raw NV recovery, router management, regdb/firmware/calibration changes, PON/RTC/PMIC operation or deliberate heating.

1. **A complete consistent regulatory snapshot, not ignored errors.** `tools/wifi-cn-raw-radio-service.py` takes at most2 full dumps within3 seconds. The first raw dump and both its before/after domain endpoints must independently pass the original strict auditor before one read-only refresh is permitted for a validated CN/`98` transition. The second dump needs identical endpoint text, fresh complete raw and unchanged PHY/permanent MAC. The mixed first snapshot is never accepted directly.
2. Excess power, missing indoor/DFS/no-IR, foreign endpoints, wrong identity/provenance, incomplete inventory, incomplete/interrupted dump **fail immediately without read retry**. A second change or timeout also shuts down. Country IE handling, fixed CN reference, signed regdb, complete inventory and20MHz constraints remain. No radio-restart loop or relaxed transmission limits.
The no-unsafe-read-retry guarantee describes `observe_channels` and persistent runtime; inherited bounded startup-association retries were not rewritten.

3. Preserve `effective_after`. Each validated transition gets an exclusive root0600 fsynced `regulatory-transition-<capture-token>.json` containing before/after/raw, without overwriting earlier failures. `<capture-token>` is a private-capture placeholder, not a replayable pathname.
4. **Restore real gateway keepalive omitted by the persistent radio path.** After strict audit on an authorized approved-SSID20MHz link, `tools/wifi-radio-service.py` sends at most one WLAN-bound ICMP request per5 seconds to the current IPv4 gateway;3-second command deadline,1-second single-packet wait. Validate IPv4 and WLAN routing. Missing DHCP gateway waits, without inventing connectivity. No reply is not Internet validation. AP, beacon/key checks and autoconnection policy are unchanged.

Keepalive already existed in the normal probation monitor but was omitted from the persistent radio loop. Restoring it provides real low-rate activity; **why the AP disconnects remains unproven, and keepalive success does not prove an AP-idle-policy root cause**. Safety shutdown and the prohibition on generic activation/recovery loops remain.

### Actual deployment and fresh proof

Archive old runtime, failed session/cleanup/journal, closed checkpoint and proof, without copying credentials or ordinary NV contents. With RF/DSP already off, dirty absent and ordinary checkpoint matching, atomically preserve xattrs while installing10 source/binding/config files;7 changed byte content. Modules, base worker, firmware, BDF/calibration, regdb, NM profiles, systemd units and screen code remain unchanged; same screen owner.

Rebind source/dependency hashes and the full93-asset manifest, initially `allow_wifi=false` with only new probation permitted. All17 new synthetic tests and the full **557-test suite (536 passed,21 skipped,no failures/errors)** passed.

Fresh45-second native probation returned `passed_bounded_probation`, with real authorization/20MHz/MAC/DNS and certificate HTTPS, peaking at **33.4°C**; approximately85.05 seconds from start through cleanup. Independently confirm DSP/WLAN off, absent dirty, ordinary closed checkpoint and no open descriptors. Generate the new proof only from this result, preserving old proof and historical consent fields; record the current request separately, without inventing a new verbatim user statement.

**The fresh RMTFS helper again failed during exit with `TimeoutError: Root controller lease expired`.** Parent probation succeeded and cleanup reports safe; helper reported stopping, with independently absent live PID/open files and DSP offline. Review/archive this failure and retain failed state without `reset-failed`; helper-exit lifecycle is not claimed repaired. It differs from the runtime regulatory race and cannot be hidden behind main-unit success.

Disable probation permission, then start continuous Wi-Fi once with the new proof. Actual5GHz connection, strict non-USB IPv4/IPv6 SSH and WLAN-bound/no-proxy/certificate-verified dual-stack HTTPS passed. Retain the valid live dirty belonging to the new RF owner. Do not compare changing live work to an old closed checkpoint and force restoration.

### Sustained and reassociation validation

The independent **22-minute USB-only idle window passed**:1323.77 seconds,263 samples,no disconnects/restarts/owner or valid-dirty change,all93 assets unchanged, **36.1°C** sampled peak. No injected WLAN SSH/ping/HTTPS probes; normal services such as NTP remained enabled. IPv4 ICMP `OutEchos` increased by148; this is a system counter, not per-packet attribution or proof of AP-idle causality.

Then perform exactly one ordinary **same approved5GHz profile down/up**, using existing native passwd-file without exporting/reading credentials, and without restarting the RF session. Same owner/boot,live dirty and strict CN audit continued. After an approximately65-second reassociation/observation window, fresh RSN CCMP, dual-stack certificate HTTPS and strict non-USB IPv4/IPv6 SSH passed. Main service and its two current helpers stayed active with `NRestarts=0`; the original boot unit remains enabled. Final cumulative controller peak: **36.4°C**.

Controlled down/up produced one expected `reason=3 locally_generated=1`, **not an unsolicited AP disconnect in the22-minute window**. The key-removal path still logged `failed to install key ... -110` / `failed to remove key ... -110`, followed by fresh CCMP/TLS success. Firmware key lifecycle is not claimed repaired.

Native reads stayed consistent and did not trigger a second-snapshot refresh. The refresh path is covered by17 synthetic tests and an offline fixture using the actual relocated7.3.1 function, old raw and synthetic domain endpoints. This is neither reconstruction of the old second read nor new hardware capture. Current availability/persistent installation is therefore not endurance or permanent root-cause proof.

Persistent repair means installed code/hashes/proof continue under the existing boot unit, **not new reboot acceptance or a guarantee against every future disconnection**. Genuine violations must still stop RF. Historical AP disconnects, key-removal timeout, helper-exit lease, charging/abnormal power loss and endurance need separate qualification.

### Evidence and remaining boundaries

`out/wlan-ssh-inspection/` retains initial WLAN/USB probes, raw inspection, independent closed-state checks and a small failure archive. `out/wlan-permanent-fix/` retains detailed journals, old runtime, historical-raw validation, deployment plan/receipts, host tests, new probation, helper-exit review, new proof/start, dual-stack SSH/HTTPS and USB observation. Native backups are in root0700 `/var/lib/picasso-wlan-review/permanent-fix1/`; private identifiers/digests there are not published. The first final read-only check used wrong auditor arguments and raised `TypeError` without RF control action. Preserve its empty stdout/original stderr; corrected v2 passed without restarting Wi-Fi. Earlier failures/proofs and [screen-autostart acceptance](FEDORA-45-SCREEN-AUTOSTART.md) remain historical facts.

No `reset-failed`, manual dirty removal, raw NV or new PON/power authorization. Preserve40°C passive cooling,110°C critical,65°C Wi-Fi/screen software limits, PID/start-time leases, watchdog, regulatory/MAC/NV guards and independent cleanup. This note does not authorize replaying completed lifecycle/proof/sampling phases.

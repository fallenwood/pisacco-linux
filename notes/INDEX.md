# 项目笔记索引 / Project Notes Index

## 阅读约定 / Reading conventions

中文：此目录集中保存实现、构建、安装、配置、诊断与验收细节。各笔记提供中文和英文，
保留原始阶段记录。文中“当前”、服务状态、地址、温度与测试数量属于各自记录时刻，
不是实时查询结果；失败、未验证项和授权边界不会因整理文档而改变。
较早的开机 WLAN 与熄屏更新见
[项目阶段总记录](PROJECT-LOG.md)、[文字控制台](DISPLAY-CONSOLE.md)及
[原始 CN 校验修复](WIFI-CN-RAW-FIX.md)的更新说明，下次开机仍未在该阶段实测复核。
后续 7.3.1 启动修复、重复首次射频/完整自启动验收，以及仅写 `boot` 后的
默认启动与局域网 SSH 复核，见[内核升级记录](KERNEL-7.3.1.md)。
默认现为 7.3.1，已验证的 6.18 救援镜像仍保留；早期试验与恢复记录不是当前状态。
之后一次手动 Wi-Fi 切换、重启后的生命周期拒启与经授权恢复见
[Wi-Fi 切换恢复](WIFI-SWITCH-RECOVERY.md)。已恢复 2.4 GHz；5 GHz 仍未解决，
本轮未进行新增重启验收。
之后在同一 7.3.1 启动上部署隔离的双栈 profile、新原生证明并验证公网 IPv6、
IPv4 与 LAN SSH，见 [Wi-Fi IPv6](WIFI-IPV6.md)；IPv6 变更没有新增冷启动验收。
再后按新授权把现有 Wi-Fi、USB 和默认区域设为 ACCEPT，放行所有连接但保留
firewalld 内建检查；见[防火墙开放策略](FIREWALL-OPEN.md)。
前述 IPv6 阶段“保留入站限制”不再是当前端口策略。
之后 USB 只读诊断发现 5 GHz 重连收到 AP 的 US Country IE，导致 CN 守护拒绝并安全
停机；第一次 AP 断开的原因仍未知。见 [5 GHz 断开诊断](WIFI-5GHZ-DISCONNECT.md)；
当时 RF 已关闭，前述在线验收是历史快照。
后续[路由器国家码策略](WIFI-ROUTER-COUNTRY.md)已部署但未验收；
5 GHz 连接超时，2.4 GHz 实际宣告 CN，与审阅的 US 冲突。用户选择统一路由器为
US 后暂缓调整，RF 继续安全关闭，没有启用新证明或持续 Wi-Fi。
2026-11-02 新授权改为[固定 CN](WIFI-FIXED-CN.md)，不再等待 AP 统一 US：
两个批准频段均请求 CN，2.4 GHz 新原生证明、持续运行、同 SSID 重关联和双栈
非 USB LAN SSH 已通过；5 GHz 仍连接超时，没有新增冷启动或长期稳定性验收。
2026-11-06 再次因旧 NV 生命周期拒启而失去 LAN，经新授权恢复普通工作副本，
部署 CPU 提前被动降温和更低频率兼容，并通过新原生证明与 LAN 查询；见
[局域网恢复与提前降温](NETWORK-THERMAL-REPAIR.md)。本次 5 GHz 已关联，
不代表历史掉线已修复，也没有整机过热关机根因或新增冷启动验收。
同日后续明确授权把 Wi-Fi/屏幕软件运行和启动门槛都提高到 65°C，保留 40°C 被动
降频；新证明、持续联网及开机启用/依赖复核见[65°C 软件门槛](THERMAL-LIMIT-65.md)。
这不是新重启验收，也不解除异常断电后 dirty 拒启保护。
随后手机经 DNF 升级到 Fedora 45，内建 44 专用引导校验拒绝根系统交接；
当时停在救援模式，Fedora/SSH/Wi-Fi/屏幕/NTP 均未启动。只读确认升级日志已结束、
根版本为 45、安装标记保留并卸载根分区；未修复或写 boot，见
[Fedora 45 启动拒绝](FEDORA-45-BOOT-GUARD.md)。此前在线结果是历史快照。
之后用户授权受控临时启动；已核验回收原 boot，准备仅改内建 `/init` 的 44/45 候选，
并在备份后暂时关闭四个实验功能开关。明确根分区曾按新授权 RW 挂载后卸载；
该准备阶段尚未临时启动或永久写 boot。
再后用户现场进入 Fastboot，单次临时 boot 已实际启动 Fedora 45，systemd running、
USB SSH、40°C 提前降温、93 个资产 pin 和普通工作/checkpoint 检查通过。
完整 128 MiB boot 与旧备份一致，仍未永久写入；四个实验功能关闭，NTP 未同步，
屏幕/Wi-Fi/充电/耐久与下次普通重启当时仍未验收，详见同页相应阶段。
之后另获明确授权，完成新原生 Wi-Fi probation/清理与证明、屏幕实键/亮度/空闲测试和
用户终端显示确认，仅写 boot 并独立完整直接读回，恢复两服务和 NTP 同步。
两个旧 RMTFS 辅助进程退出租约超时失败未清除，整体 degraded；当前新子进程健康。
该阶段没有新增普通重启验收，详见 [45 永久安装与功能验收](FEDORA-45-INSTALL-ACCEPTANCE.md)。
再后用户明确授权一次正常重启：先干净停 RF、独立验清理并归档旧启动的三个辅助失败，
仅发送一次普通 reboot。永久引导与 Wi-Fi 自启动通过，新启动 running、零 failed、
双栈 LAN/HTTPS/NTP 正常；屏幕未自启动，已手动恢复，但尚未修复自启动且未再次重启。
详见 [45 普通重启验收](FEDORA-45-NORMAL-REBOOT.md)。
后续按新授权确认 kmscon tty1 与 getty 互斥，并发现全局 autovt 模板别名可绕过实例屏蔽。
只修复 tty1 专用选择、屏蔽和别名，保留其他终端；本轮新增一次正常重启后屏幕/Wi-Fi
均自动启动，running/零 failed，双栈 LAN/HTTPS/NTP 通过。阶段开始时另有监管采样变化
导致 Wi-Fi 安全停机的失败，已归档而未放宽守卫或宣称根治；见
[45 屏幕自启动修复](FEDORA-45-SCREEN-AUTOSTART.md)。
随后按“添加到当前7.3.1上面”适配独立 PON 原因采样器，离线构建并在手机旁路存放，
未加载或读取 PON。旧缺失主机 `.ko` 按原 pin 取回，最新主机测试无错误；不改写前一
阶段测试失败，也不宣称新硬件采样或电源修复。见 [7.3.1 PON 审计](PON-AUDIT-7.3.1.md)。
之后另获单次只读许可，以带温度/PID租约/PID1时限和独立清理的采集器完成同一启动上的
一次原生捕获并卸载，保留并消耗 marker。原服务与资产不变，没有新重启或电源写入；
原因位不等于根因。见 [7.3.1 PON 单次采样](PON-READ-7.3.1.md)。
随后 WLAN 监管快照变化触发保护停机，用户要求持久修复：保留失败并验证关闭状态，
部署完整严格审计后的有界稳定读取及持久路径 keepalive，新45秒证明与双栈 WLAN SSH/HTTPS
通过；新 helper 退出租约失败仍保留。持续与重关联验证及根因边界见
[WLAN SSH 持久修复](WLAN-SSH-PERSISTENT-REPAIR.md)，不把持久安装等同永久根治或新重启验收。
2026-11-07 电池需求完成独立电池展示/75%后端策略与只读工具的离线开发，
不是QG/SMB5移植；手机仍无provider，实际上限未生效。保留构建失败和未知数据，
硬件缺口、验证与后续范围见[电池状态与75%上限](BATTERY-75.md)。
同日继续增加默认拒读的PM7250B QG/SMB5诊断模块和实际C采集核心测试；不提供SOC、
不把recharge阈值当75%上限，无安装/PMIC访问。见[QG/SMB5只读观察](BATTERY-QG-SMB5.md)。
随后离线准备两份仅新增PM7250B父/观察子节点的DTB，所有旧节点/属性/顺序/header/reservations保留；
尚无FDT runtime重绑定或boot/采样许可。见[未部署DTB候选](BATTERY-OBSERVER-DTB.md)。
随后用户明确批准有界只读boot trial；原生前检通过，临时boot/collector及离线screen-only runtime准备完成，
手机未停RF/屏幕或重启/采样，等待现场Fastboot协调。见[只读试验准备](BATTERY-READTRIAL.md)。
现场准备确认后，新前检及完整boot只读核验通过；RF/screen正常停止、独立闭合验证，8个普通文件暂存验证。
保留timer MainPID验证失败及RMTFS退出租约错误，无boot/permit/PMIC采样。见[暂存等待现场引导](BATTERY-READTRIAL-STAGED.md)。
再后一次干净reboot返回原FDT Fedora，未进Fastboot；原runtime/screen/WLAN与strict双栈WLAN SSH/TLS已恢复验证。
该reboot许可消耗，无候选PMICboot/permit/采样；另boot尝试须新许可。见[普通重启与恢复](BATTERY-READTRIAL-RETURN.md)。
用户再授权一次干净shutdown，但新前检前手机已Fastboot；仅唯一设备身份只读核验，无本轮normal cleanup/shutdown/候选boot。
NV闭合/实际shutdown未知，暂停待现场澄清。见[Fastboot安全暂停](BATTERY-READTRIAL-FASTBOOT-HOLD.md)。
用户确认Linux运行时按键后，单次安全Fastboot reboot返回原Fedora/screen；旧dirty保留，1个普通work不符last closed，
WLAN failed/PID0/nv_armed=false正确拒绝，CPU40/110完整，等新普通文件恢复许可；无PMICboot/采样。
见[已知引导恢复与NV阻断](BATTERY-READTRIAL-UNCLEAN-RETURN.md)。
再获新普通文件恢复许可后，保存旧字节/记录、只从核验的已有普通backup恢复3work，独立闭合验收后一次原WLAN启动；
原screen PID/93资产/40-110及65°C保护保留，strict双栈WLAN SSH/TLS通过，无新boot/PMIC采样；未自动关机继续试验。
见[普通NV副本恢复](BATTERY-READTRIAL-NV-RECOVERY.md)。

English: This directory holds implementation, build, installation, configuration,
diagnosis and validation details. Each note provides Chinese and English while
preserving its original stage record. “Current” states, addresses, temperatures
and test counts describe that record's time, not a live query. Reorganization
does not change failures, unverified behavior or authorization boundaries.
Earlier boot-WLAN and screen-idle updates are in the update banners
of [the stage log](PROJECT-LOG.md), [the text console](DISPLAY-CONSOLE.md) and
[the raw CN repair](WIFI-CN-RAW-FIX.md); next-boot behavior was still unverified
at that stage.
See [the kernel upgrade record](KERNEL-7.3.1.md) for the subsequent startup
repair, repeated first-radio/full-autostart acceptance, and default boot/LAN SSH
verification after writing only `boot`. The default is now 7.3.1; verified 6.18
rescue images remain preserved. Earlier trial/recovery snapshots are not current state.
See [Wi-Fi switch recovery](WIFI-SWITCH-RECOVERY.md) for a later manual switch,
post-reboot lifecycle refusal and authorized recovery. 2.4 GHz was restored;
5 GHz remains unresolved and no additional reboot acceptance was performed.
See [Wi-Fi IPv6](WIFI-IPV6.md) for later isolated dual-stack profiles, fresh native
proof and public IPv6/IPv4/LAN SSH acceptance on the same 7.3.1 boot; the IPv6
change has no additional cold-start acceptance.
A later explicit grant set the existing Wi-Fi, USB and default zones to ACCEPT,
allowing all connections while retaining firewalld built-in checks; see
[the open firewall policy](FIREWALL-OPEN.md). The earlier IPv6 stage's retained
inbound restrictions are no longer the current port policy.
A later read-only USB diagnosis found an AP US Country IE after 5 GHz reconnect,
causing CN-guard refusal and safe shutdown; the first AP disconnection remains
unexplained. See [5 GHz disconnect diagnosis](WIFI-5GHZ-DISCONNECT.md).
RF was then off; the preceding online acceptances are historical snapshots.
The later [router country policy](WIFI-ROUTER-COUNTRY.md) is deployed but
unaccepted: 5 GHz connection timed out and 2.4 GHz advertised CN, conflicting
with reviewed US. The user chose consistent router US configuration, then
deferred it. RF remains safely off with no new proof or continuous Wi-Fi.
A fresh 2026-11-02 grant selected [fixed CN](WIFI-FIXED-CN.md), superseding the
wait for consistent AP US: both authorized bands request CN. New native proof,
continuous 2.4 GHz, same-SSID reassociation and dual-stack non-USB LAN SSH passed.
5 GHz still times out; no new cold-start or endurance acceptance was obtained.
A fresh 2026-11-06 grant addressed another old-NV-lifecycle LAN refusal by restoring
ordinary work copies, deploying early passive CPU cooling and lower-cap
compatibility, and obtaining a new native proof and LAN checks; see
[LAN recovery and early cooling](NETWORK-THERMAL-REPAIR.md). 5 GHz associated this
time; historical loss is not declared fixed, and whole-phone thermal-shutdown
root cause and new cold-start qualification remain unverified.
A later same-day explicit grant raised Wi-Fi/screen runtime and startup software
limits to 65°C while retaining passive cooling at 40°C. See
[65°C software limits](THERMAL-LIMIT-65.md) for a fresh proof, continuous networking
and verified boot enablement/dependencies. This is not new reboot acceptance and
does not bypass dirty refusal after unclean power loss.
The phone was subsequently DNF-upgraded to Fedora 45, and the embedded 44-only
guard refused root handoff. It was then in rescue with Fedora/SSH/Wi-Fi/screen/NTP
not started. Read-only inspection confirmed ended upgrade logs, release 45 and
retained install markers, then unmounted the root. No repair or boot write;
see [Fedora 45 boot refusal](FEDORA-45-BOOT-GUARD.md). Earlier online results
are historical snapshots.
The operator then authorized controlled temporary boot. Read back the pinned
original boot, prepare a 44/45 candidate changing only embedded `/init`, and
inhibit four experimental features after backup. The explicit root was RW-mounted
under the new grant and unmounted again; no temporary boot or permanent write yet
at that preparation stage.
After physical Fastboot entry, one temporary boot actually started Fedora 45:
systemd running, USB SSH, early 40°C cooling, 93 asset pins and ordinary
work/checkpoint checks passed. The entire 128 MiB boot still matches its old
backup; no permanent installation. Four experimental features remain off and
NTP unsynchronized; screen/Wi-Fi/charging/endurance and next ordinary reboot
were then unaccepted. See that note's corresponding stage.
A separate later grant authorized fresh native Wi-Fi probation/cleanup/proof,
physical screen-key/brightness/idle acceptance and operator terminal confirmation,
then boot-only installation, independent full direct readback and service/NTP
restoration. Two old RMTFS exit-lease failures remain; global state is degraded,
while new live children are healthy. No new normal-reboot acceptance; see
[45 permanent installation and features](FEDORA-45-INSTALL-ACCEPTANCE.md).
A later explicit one-normal-reboot grant first cleanly stopped RF, independently
checked cleanup and archived three old-boot helper failures, then sent one normal
reboot only. Permanent boot/Wi-Fi autostart passed; new boot is running, zero
failed, dual-stack LAN/HTTPS/NTP work. Screen did not autostart and was manually
restored, not fixed; no second reboot. See
[45 normal-reboot acceptance](FEDORA-45-NORMAL-REBOOT.md).
A later grant confirmed kmscon/getty tty1 conflict and a global autovt-template
alias bypassing the instance mask. Fix only tty1 selection/mask/alias, preserving
other consoles. One additional normal reboot passes screen/Wi-Fi autostart,
running/zero failed, dual-stack LAN/HTTPS/NTP. At phase entry, a separate regulatory
sampling change had safely stopped Wi-Fi; archive it without relaxing guards or
claiming a cure. See [45 screen-autostart repair](FEDORA-45-SCREEN-AUTOSTART.md).
A later request to add the PON audit to current 7.3.1 produced a separate port,
offline build and side-by-side phone staging, without loading or PON reads.
The missing legacy host `.ko` was recovered against its original pin; the latest
host suite has no errors. Earlier test failures remain historical fact, without
claiming new hardware sampling or a power fix. See [7.3.1 PON audit](PON-AUDIT-7.3.1.md).
A separate one-shot read-only grant then allowed one native capture/unload in the
same boot, using thermal/PID-lease/PID1 deadlines and independent cleanup. Markers
are retained and consumed. Existing owners/assets remain unchanged, without a new
reboot or power write; reason bits are not causality. See
[7.3.1 one-shot PON capture](PON-READ-7.3.1.md).
A later regulatory-snapshot change safely shut down WLAN. The user requested a
persistent fix: retain the failure, verify closed state, deploy bounded consistent
reads after complete strict audit and restore persistent-loop keepalive. Fresh45s
proof and dual-stack WLAN SSH/HTTPS passed; a fresh helper-exit lease failure stays
preserved. See [persistent WLAN SSH repair](WLAN-SSH-PERSISTENT-REPAIR.md) for
sustained/reassociation validation and causality limits, not permanent-root-cause
or new-reboot acceptance.
The2026-11-07 battery request produced an offline battery facade/75%backend policy
and read-only tool, not a QG/SMB5 port. Native providers remain absent and the cap
is not active. Preserve build failures/unknown telemetry; see
[battery status and75% limit](BATTERY-75.md) for hardware gaps, validation and scope.
A same-day continuation adds default-deniedPM7250B QG/SMB5 diagnostics and actualC
capture-core tests. NoSOC, no recharge-as75%ceiling, no installation/PMIC access.
See [read-onlyQG/SMB5 observation](BATTERY-QG-SMB5.md).
Next, prepare two offlineDTBs adding only thePM7250B parent/observer child; preserve
all old nodes/properties/order/header/reservations. NoFDT runtime rebind or boot/sampling permission.
See [undeployedDTB candidates](BATTERY-OBSERVER-DTB.md).
A later explicit boundedread-only boot-trial approval led to passingnativepreflight,
temporaryboot/collector and offlinescreen-only runtime preparation. NoRF/screen stop,
reboot or sampling; pendingphysicalFastboot coordination. See [trial preparation](BATTERY-READTRIAL.md).
Afteroperator-readiness confirmation,freshpreflight/fullbootreadonlychecks passed;RF/screen stopped
and independentlyclosed,8ordinaryfiles staged/verified. Retain timerMainPID/RMTFS exit-lease
failures,no boot/permit/PMICcapture. See [staged physical-boot wait](BATTERY-READTRIAL-STAGED.md).
Subsequentlyonecleanreboot returnedordinaryFedora/originalFDT,notFastboot;originalruntime/screen/WLAN
andstrictdual-stackWLAN SSH/TLS restored/verified.Rebootgrantconsumed,no candidatePMICboot/permit/capture;
anotherbootneedsfreshpermission.See [normal reboot and return](BATTERY-READTRIAL-RETURN.md).
Userthenauthorizedoneclean shutdown,butphonealreadyFastboot beforefreshpreflight.Onlyuniqueidentity
readonlychecks,no this-phase normalcleanup/shutdown/candidateboot.NVclosure/actualshutdown unknown;
holdforoperatorclarification.See [Fastboot safety hold](BATTERY-READTRIAL-FASTBOOT-HOLD.md).
OperatorconfirmedkeyswhileLinuxlive;onesafeFastbootrebootreturnedoriginalFedora/screen.Staledirtyretained,
oneordinaryworkdiffersfromlastclosed,WLANfailed/PID0/nv_armed=falsecorrectlyrefuses,CPU40/110intact;
pendingnewordinary-file recoverypermission,noPMICboot/capture.See [known-boot return/NV hold](BATTERY-READTRIAL-UNCLEAN-RETURN.md).
Freshordinary-file recoverypermission thenauthorizedpreservingoldbytes/records,restoring3workonlyfromverifiedexistingordinarybackups,
independentclosure/oneoriginalWLANstart.OriginalscreenPID/93assets/40-110/65°Cguardsretained,strictdual-stackWLAN SSH/TLSpass;
no newboot/PMICcapture/automaticshutdowntrialcontinuation.See [ordinaryNV recovery](BATTERY-READTRIAL-NV-RECOVERY.md).

中文：除 Markdown 链接外，代码、命令与 `out/` 证据路径均相对于仓库根目录。
`out/`、`downloads/` 和 `src/` 是被忽略的本地产物，不保证存在于新克隆中。
涉及设备、分区、射频、电源或主机修改的历史操作不能直接重放。

English: Except for Markdown links, code, command and `out/` evidence paths are
relative to the repository root. Ignored `out/`, `downloads/` and `src/` artifacts
are local and may not exist in a fresh clone. Historical device, partition,
radio, power or host-modification operations must not be replayed blindly.

## 隐私与占位符 / Privacy and placeholders

中文：笔记内容、文件名及链接不公开真实 IP/网段、SSID、MAC、主机网卡名、
个人用户名、设备/分区/启动/会话标识、密钥及指纹、私有产物摘要，
或仓库外的本地文件路径。仓库相对路径、通用系统路径和公开上游引用可以保留。
隐私脱敏优先于历史字面值保真；技术结果、失败与授权边界仍按原阶段记录。

English: Note contents, filenames and links must not expose actual IP addresses
or subnets, SSIDs, MACs, host interface names, personal usernames,
device/partition/boot/session identifiers, keys or fingerprints, private-artifact
digests, or local file paths outside the repository. Repository-relative paths,
generic system paths and public upstream references may remain. Privacy redaction
takes precedence over literal preservation; technical outcomes, failures and
authorization boundaries retain their original historical meaning.

| 占位符 / Placeholders | 含义 / Meaning |
| --- | --- |
| `${PHONE_LAN_IP}`, `${PHONE_IPV6}`, `${PHONE_USB_IP}`, `${HOST_USB_IP}`, `${LAN_SUBNET}` | 设备/主机地址及局域网范围 / Device/host addresses and LAN range |
| `${PRIMARY_SSID}`, `${FALLBACK_SSID}`, `${USB_HOST_MAC}`, `${HOST_USB_INTERFACE}` | 网络名称、主机 USB MAC 与网卡 / Network names, host USB MAC and interface |
| `${DEVICE_USER}`, `${DEVICE_HOME}`, `${USER_HOME}`, `${REPO_ROOT}` | 本地账号及目录 / Local accounts and directories |
| `${SSH_PRIVATE_KEY}`, `${SSH_PUBLIC_KEY}`, `${SSH_KNOWN_HOSTS}`, `${SSH_KEY_DIR}`, `${PRIVATE_BACKUP_DIR}`, `${ROM_ARCHIVE}` | 本地密钥、主机密钥记录、备份及归档路径 / Local key, known-hosts, backup and archive paths |
| `${PARTUUID_*}`, `${BOOT_ID_N}`, `${SESSION_N}`, `${RUN_ID_N}` | 已脱敏的设备与运行标识 / Redacted device and run identifiers |
| `${SSH_KEY_FINGERPRINT_N}`, `${AUTHORIZED_KEYS_HASH_*}`, `${PRIVATE_*_SHA256*}` | 已隐藏的密钥指纹及私有产物摘要 / Withheld key fingerprints and private-artifact digests |
| `${WIFI_*}` | 含原始网络名称的脚本或文件名 / Script or file names containing original network names |

中文：`${...}` 是占位符，不是已提供的配置；上表的 `*`/`N` 表示一类名称。
同名占位符表示同一角色，不保证不同日期的实际值相同；编号只用于区分脱敏标识。
实际值必须从受保护的本地配置取得，不得把映射表写回笔记。
含占位符的历史命令、摘要和证据路径不能原样执行、校验或定位文件。
SSH 主机密钥仍须通过可信渠道核对，并保持严格的 `known_hosts` 验证。

English: `${...}` denotes a placeholder, not supplied configuration; `*`/`N` in
the table denote families of names. Repeated names describe the same role, not
necessarily the same value across dated snapshots; numeric suffixes distinguish
redacted identifiers only. Obtain actual values from protected local configuration
and never publish their mapping here. Historical commands, digests and evidence
paths containing placeholders cannot be executed, verified or located verbatim.
Verify SSH host keys through a trusted channel and retain strict `known_hosts`
checking.

## 项目与安装 / Project and installation

| 笔记 / Note | 内容 / Contents |
| --- | --- |
| [PROJECT-MAP.md](PROJECT-MAP.md) | 目录职责、构建与启动链、集成点 / Directory responsibilities, build/boot flow and integration points |
| [PROJECT-LOG.md](PROJECT-LOG.md) | 原 README 完整阶段记录、构建与打包步骤、安全边界 / Former README stage history, build/packaging instructions and safety boundaries |
| [OPT-CLEANUP.md](OPT-CLEANUP.md) | 手机 `/opt` 脚本保留/永久删除清单、依赖与在线复核 / Phone `/opt` retained/permanently deleted scripts, dependencies and live verification |
| [SOURCES.md](SOURCES.md) | 来源、版本固定、上游差异与许可 / Provenance, version pins, upstream differences and licensing |
| [KERNEL-7.3.1.md](KERNEL-7.3.1.md) | 7.3.1 启动修复、QRTR 握手、默认切换验收与 6.18 救援保留 / 7.3.1 startup/QRTR repair, accepted default switch and retained 6.18 rescue |
| [PETITBOOT.md](PETITBOOT.md) | 首轮临时启动黑屏与默认恢复、离线 USB 日志候选、RF 停止 watchdog 修复；原生菜单/USB 日志未验收 / First black-screen trial/default recovery, offline USB log candidate and RF-stop watchdog repair; native menu/USB logging unaccepted |
| [VALIDATION.md](VALIDATION.md) | 分阶段验收、失败证据与未验证项 / Stage validation, failure evidence and unverified behavior |
| [CONFIRMATION.md](CONFIRMATION.md) | 设备与 RAM 确认、授权范围和早期验证 / Device/RAM confirmation, authorization and early validation |
| [RAM-FEDORA.md](RAM-FEDORA.md) | RAM 根文件系统与原生 Fedora 交接 / RAM root filesystem and native Fedora handoff |
| [INSTALL-PLAN.md](INSTALL-PLAN.md) | 持久安装范围、分区布局与恢复材料 / Persistent-install scope, partition layout and recovery materials |
| [INSTALL-XFS.md](INSTALL-XFS.md) | XFS 安装、持久启动、登录和回退记录 / XFS installation, persistent boot, login and rollback records |
| [LAN-SSH.md](LAN-SSH.md) | LAN SSH、防火墙、公钥与 SELinux 状态 / LAN SSH, firewall, public keys and SELinux state |
| [FEDORA-45-BOOT-GUARD.md](FEDORA-45-BOOT-GUARD.md) | 45 旧引导拒绝、候选准备、串口失败与单次临时启动的历史阶段 / Historical 45 guard refusal, candidate preparation, serial failure and single temporary boot |
| [FEDORA-45-INSTALL-ACCEPTANCE.md](FEDORA-45-INSTALL-ACCEPTANCE.md) | 永久安装阶段：新原生 Wi-Fi 证明、屏幕实键/视觉、仅写 boot 与完整直接读回；保留旧辅助失败 / Permanent-installation stage: fresh native Wi-Fi proof, physical/visual screen, boot-only write/full direct readback; preserved old helper failures |
| [FEDORA-45-NORMAL-REBOOT.md](FEDORA-45-NORMAL-REBOOT.md) | 首次普通重启的永久引导/Wi-Fi 自启动通过；当时屏幕未自启动，只手动恢复 / First normal reboot verifies permanent boot/Wi-Fi autostart; screen then failed autostart, manually restored only |
| [FEDORA-45-SCREEN-AUTOSTART.md](FEDORA-45-SCREEN-AUTOSTART.md) | kmscon/getty 冲突与 autovt 实例别名修复；新增一次重启后屏幕/Wi-Fi 自启动通过，监管变化安全停机仍未根治 / kmscon/getty conflict and autovt instance-alias repair; one more reboot passes screen/Wi-Fi autostart, regulatory-change safety shutdown remains unresolved |
| [DNF-CLOCK-SIGNATURE.md](DNF-CLOCK-SIGNATURE.md) | 手机时钟落后导致 RPM 签名尚未生效；原包校验恢复、现有自动校时启用且已同步，未执行安装或重启 / Lagging phone clock made an RPM signature not yet valid; original package verified after correction, existing automatic time sync enabled/synchronized, no install or reboot |
| [THERMAL-LIMIT-65.md](THERMAL-LIMIT-65.md) | 新授权的 Wi-Fi/屏幕启动及运行 65°C 门槛、新证明与开机依赖；被动降频/临界保护不变，未重启 / Newly authorized Wi-Fi/screen startup/runtime 65°C limits, new proof and boot dependencies; passive/critical protection unchanged, no reboot |
| [NETWORK-THERMAL-REPAIR.md](NETWORK-THERMAL-REPAIR.md) | 旧 dirty 拒启恢复、CPU 提前被动降温与更低频率兼容；整机过热关机根因未证实 / Old-dirty startup recovery, early passive CPU cooling and stricter-cap compatibility; whole-phone thermal-shutdown root cause unproven |
| [FIREWALL-OPEN.md](FIREWALL-OPEN.md) | 新授权的活动/默认区域 ACCEPT、双栈 8080 与内建检查保留；未重启 / Newly authorized active/default-zone ACCEPT, dual-stack 8080 and retained built-in checks; no reboot |
| [PODMAN-USER-SESSION.md](PODMAN-USER-SESSION.md) | 用户 manager、D-Bus 与 Podman 会话修复 / User manager, D-Bus and Podman session repair |

## 显示 / Display

| 笔记 / Note | 内容 / Contents |
| --- | --- |
| [DISPLAY.md](DISPLAY.md) | 原始显示审计与准备 / Initial display audit and preparation |
| [DISPLAY-HANDOFF.md](DISPLAY-HANDOFF.md) | WLED 背光交接与受限试验 / WLED backlight handoff and bounded trial |
| [DISPLAY-REDRAW.md](DISPLAY-REDRAW.md) | fbcon 覆盖定位与重绘修补 / fbcon overwrite diagnosis and redraw correction |
| [DISPLAY-VISUAL2.md](DISPLAY-VISUAL2.md) | 第二轮单键色条目视验收 / Second single-key color-bar visual acceptance |
| [DISPLAY-PERSISTENT.md](DISPLAY-PERSISTENT.md) | 历史色条服务持久化与重启复核 / Historical color-bar persistence and reboot verification |
| [DISPLAY-CONSOLE.md](DISPLAY-CONSOLE.md) | 原生 tty1、15 秒熄屏与启动冷却更新 / Native tty1, 15-second idle and startup-cooldown update |

## 电源 / Power

- [BATTERY-75.md](BATTERY-75.md)：电池展示/75%自主后端策略的离线实现、只读工具与QG/SMB5硬件缺口；手机未生效 / Offline battery facade/75%autonomous-backend policy,read-only tool and QG/SMB5 gaps; not active on the phone.
- [BATTERY-QG-SMB5.md](BATTERY-QG-SMB5.md)：默认拒读的PM7250B诊断路径、实际C核心测试、recharge与上限的区别；无SOC/控制 / Default-deniedPM7250B diagnostic path,actualC-core tests,recharge-versus-ceiling distinction; noSOC/control.
- [BATTERY-OBSERVER-DTB.md](BATTERY-OBSERVER-DTB.md)：离线两节点DTB候选、旧树严格保留、PMIC身份读取与新FDT权限缺口 / Offline two-nodeDTB candidates,exact old-tree preservation,PMIC identity reads and newFDT authorization gaps.
- [BATTERY-READTRIAL.md](BATTERY-READTRIAL.md)：新授权只读前检、逐字节复现的临时镜像、有owner的PID1 collector准备；等现场协调，未boot/采样 / Newly authorized preflight,byte-reproduced temporaryimage,ownedPID1 collector preparation; pendingoperator coordination,no boot/sampling.
- [BATTERY-READTRIAL-STAGED.md](BATTERY-READTRIAL-STAGED.md)：安全闭合RF/屏幕、临时8文件、验证错误/退出失败保留、等干净现场引导快照 / ClosedRF/screen,8temporaryfiles,preservedvalidator/exit failures,datedpendingcleanboot snapshot.
- [BATTERY-READTRIAL-RETURN.md](BATTERY-READTRIAL-RETURN.md)：一次普通重启未入Fastboot，原屏幕/WLAN恢复验收，重启许可消耗/无PMIC采样 / Oneordinaryreboot missedFastboot,originalscreen/WLAN restored/verified,rebootgrantconsumed/noPMICcapture.
- [BATTERY-READTRIAL-FASTBOOT-HOLD.md](BATTERY-READTRIAL-FASTBOOT-HOLD.md)：额外shutdown未执行前已Fastboot，新NV闭合前提未知，暂停 / AlreadyFastboot beforeadditionalshutdown,no freshNVclosure prerequisites,safetyhold.
- [BATTERY-READTRIAL-UNCLEAN-RETURN.md](BATTERY-READTRIAL-UNCLEAN-RETURN.md)：live按键后原Fedora/屏幕恢复、stale dirty/1个work不符、WLAN阻断、等普通文件恢复许可快照 / OriginalFedora/screen returnedafterlivekeys,staledirty/oneworkmismatch,WLANblocked,datedpendingordinary-file recoverypermission.
- [BATTERY-READTRIAL-NV-RECOVERY.md](BATTERY-READTRIAL-NV-RECOVERY.md)：新许可普通副本备份恢复、旧dirty归档、独立闭合与一次原WLAN启动验收；无PMICboot/采样 / Newlyauthorizedordinarybackuprestore,olddirtyarchived,independentclosure/oneoriginalWLANstartvalidated,noPMICboot/capture.

| 笔记 / Note | 内容 / Contents |
| --- | --- |
| [POWER-KEY.md](POWER-KEY.md) | 电源键输入与受限长按设计 / Power-key input and bounded hold design |
| [POWER-KEY-OBSERVED.md](POWER-KEY-OBSERVED.md) | 实键观察与失败记录 / Real-key observations and failures |
| [POWER-KEY-COOLDOWN.md](POWER-KEY-COOLDOWN.md) | 冷却与分阶段试验约束 / Cooldown and staged-trial constraints |
| [POWER-SHUTDOWN-GUIDED2.md](POWER-SHUTDOWN-GUIDED2.md) | 第二轮引导式正常关机试验 / Second guided normal-shutdown trial |
| [POWER-CYCLE-REVIEW.md](POWER-CYCLE-REVIEW.md) | 关机与开机证据复核 / Shutdown/power-on evidence review |
| [POWER-CYCLE-POSTBOOT.md](POWER-CYCLE-POSTBOOT.md) | 后续启动快照与待确认项 / Postboot snapshot and pending confirmation |
| [POWER-AUTOSTART.md](POWER-AUTOSTART.md) | 自行启动的已知失败与边界 / Known self-start failure and boundaries |
| [POWER-CHAIN-AUDIT.md](POWER-CHAIN-AUDIT.md) | 电源链只读审计与限制 / Read-only power-chain audit and limitations |
| [POWER-PON-REASON.md](POWER-PON-REASON.md) | PON/POFF 采样与解释边界 / PON/POFF sampling and interpretation limits |
| [PON-AUDIT-7.3.1.md](PON-AUDIT-7.3.1.md) | 7.3.1 PON 适配准备快照 / 7.3.1 PON port preparation snapshot |
| [PON-READ-7.3.1.md](PON-READ-7.3.1.md) | 单次 PON 原生捕获、卸载与许可已消耗 / One native PON capture, unloaded, permission consumed |
| [POWER-PERSISTENT.md](POWER-PERSISTENT.md) | 接受已知限制后的 DTB 与服务固化 / DTB/service persistence after accepting known limitations |

## Wi-Fi

| 笔记 / Note | 内容 / Contents |
| --- | --- |
| [WIFI-BRINGUP.md](WIFI-BRINGUP.md) | MPSS/QRTR 早期启动与阻塞 / Early MPSS/QRTR bring-up and blockers |
| [WIFI-RMTFS.md](WIFI-RMTFS.md) | 私有 NV 副本、RMTFS 与固定 MSA 准备 / Private NV copies, RMTFS and fixed-MSA preparation |
| [WIFI-SCAN.md](WIFI-SCAN.md) | WLAN 注册与 AP 广播扫描 / WLAN registration and AP advertisement scan |
| [WIFI-CONNECTION.md](WIFI-CONNECTION.md) | 首次关联前的配置与保护 / Configuration and guards before first association |
| [WIFI-CONNECTION-TEST.md](WIFI-CONNECTION-TEST.md) | 认证失败的原生试验记录 / Native authentication-failure trial |
| [WIFI-DIAGNOSTIC-PATCHES.md](WIFI-DIAGNOSTIC-PATCHES.md) | 可选诊断补丁、独立构建和清理要求 / Optional diagnostic patches, separate build and cleanup requirements |
| [WIFI-TX-DIAGNOSTICS.md](WIFI-TX-DIAGNOSTICS.md) | 管理帧状态与 HT20 诊断 / Management-frame status and HT20 diagnosis |
| [WIFI-CHAN41-TX-REVIEW.md](WIFI-CHAN41-TX-REVIEW.md) | `freq=0/idx 41` 源码解释、5745 MHz 无扫描直连与单次 LAN SSH 验证 / Source explanation of `freq=0/idx 41`, no-scan direct association at 5745 MHz, and one-shot LAN SSH verification |
| [WIFI-2G-PREPARATION.md](WIFI-2G-PREPARATION.md) | 2.4 GHz 试验准备 / 2.4 GHz trial preparation |
| [WIFI-2G-CONNECTION.md](WIFI-2G-CONNECTION.md) | 2.4 GHz 关联、掉线与后续试验 / 2.4 GHz association, loss and subsequent trials |
| [WIFI-NETWORK.md](WIFI-NETWORK.md) | WPA2、DHCP、DNS、证书 HTTPS 与监管核验 / WPA2, DHCP, DNS, certificate HTTPS and regulatory checks |
| [WIFI-INSTALL.md](WIFI-INSTALL.md) | 原 Wi-Fi #10 安装与回退镜像 / Original Wi-Fi #10 installation and rollback images |
| [WIFI-AUTOCONNECT.md](WIFI-AUTOCONNECT.md) | 双 SSID 优先/回退与故障清理 / Dual-SSID priority/fallback and fault cleanup |
| [WIFI-LINK-LOSS.md](WIFI-LINK-LOSS.md) | BEACON_MISS 与后续删钥超时的触发链 / BEACON_MISS and subsequent key-deletion timeout sequence |
| [WIFI-AUTO-ENABLED.md](WIFI-AUTO-ENABLED.md) | 历史自动连接服务启用与观察 / Historical automatic-association enablement and observation |
| [WIFI-RECONNECT.md](WIFI-RECONNECT.md) | 有界重连预算、退避与耗尽记录 / Bounded reconnect budget, backoff and exhaustion |
| [WIFI-RADIO-UP.md](WIFI-RADIO-UP.md) | 未关联/普通掉线仍保留网卡 UP / Interface UP during unassociated/ordinary-loss states |
| [WIFI-CN.md](WIFI-CN.md) | CN 切换与旧文本审计拒绝 / CN transition and old text-audit rejection |
| [WIFI-CN-INDOOR-DIAGNOSIS.md](WIFI-CN-INDOOR-DIAGNOSIS.md) | iw 文本取证缺陷与原始 nl80211 方案 / iw text-evidence defect and raw nl80211 approach |
| [WIFI-CN-RAW-FIX.md](WIFI-CN-RAW-FIX.md) | 原始 INDOOR_ONLY 修复与开机自动连接更新 / Raw INDOOR_ONLY repair and boot-association update |
| [WIFI-SWITCH-RECOVERY.md](WIFI-SWITCH-RECOVERY.md) | 手动切换等待凭据、未收尾 NV 与授权恢复 / Manual-switch credential wait, unclean NV lifecycle and authorized recovery |
| [WIFI-5GHZ-DISCONNECT.md](WIFI-5GHZ-DISCONNECT.md) | 5 GHz AP 断开、同 SSID 重连 US/CN 冲突与保护停机；首次掉线根因未证实 / 5 GHz AP disconnect, same-SSID reconnect US/CN conflict and safety shutdown; first-loss root cause unproven |
| [WIFI-ROUTER-COUNTRY.md](WIFI-ROUTER-COUNTRY.md) | 审阅 US 策略已部署但未验收、三次安全失败、频段国家码冲突与暂缓配置 / Reviewed US policy deployed but unaccepted, three safely cleaned failures, conflicting band countries and deferred router configuration |
| [WIFI-FIXED-CN.md](WIFI-FIXED-CN.md) | 固定 CN 双频策略、新证明、2.4 GHz 持续/同 SSID 重关联及双栈验收；5 GHz 仍超时 / Fixed CN on both bands, new proof, continuous/same-SSID 2.4 GHz and dual-stack acceptance; 5 GHz still times out |
| [WLAN-SSH-PERSISTENT-REPAIR.md](WLAN-SSH-PERSISTENT-REPAIR.md) | 监管快照保护停机、严格有界稳定读取与持久路径 keepalive、新证明/SSH及验证边界；保留 helper 失败 / Regulatory-snapshot safety stop, strictly bounded consistent reads and persistent-loop keepalive, fresh proof/SSH and validation limits; helper failure retained |
| [WIFI-IPV6.md](WIFI-IPV6.md) | 隔离双栈配置、新原生证明、公网 IPv6/IPv4 与入站限制验收；未复验冷启动 / Isolated dual-stack profiles, fresh native proof, public IPv6/IPv4 and retained inbound-policy acceptance; cold start not revalidated |

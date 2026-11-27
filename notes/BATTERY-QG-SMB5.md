# PM7250B QG/SMB5 只读硬件观察 / Read-only PM7250B QG/SMB5 observation

> 2026-11-07 后续开发快照；仓库路径相对于根目录。原始设备标识、摘要和本地路径只保存在受保护 `out/`。本页不是硬件采样、部署、重启或充电许可。 / Follow-up development snapshot dated2026-11-07. Repository paths are root-relative. Raw device identifiers,digests and local paths remain in protected `out/`. This is not hardware sampling/deployment/reboot/charging permission.

> 后续 / Follow-up：[未部署的DTB候选](BATTERY-OBSERVER-DTB.md)已离线准备PM7250B父/观察子节点并验证旧树不变，仍无boot/采样许可、SOC或75%控制；保留下面原模块阶段记录。 / [Undeployed DTB candidates](BATTERY-OBSERVER-DTB.md) prepare parent/observer nodes offline with exact old-tree preservation; still no boot/sampling permission,SOC or75%control. Original module-stage records remain below.

## 中文

### 相比上一阶段新增什么

[电池展示/75%策略](BATTERY-75.md) 已有软件接口，但没有可用QG/SMB5后端。用户再次要求继续后，本轮增加了**实际PM7250B父regmap的只读诊断路径**，而不是继续扩大facade接口：

- `kernel/battery/picasso-pm7250b-observe.c`：可构建的独立GPL模块，不是完整fuel gauge/charger驱动，不注册 `power_supply`，不能接入原facade来冒充已校准gauge。
- `kernel/battery/pm7250b-observe.h`：固定地址/名义ADC换算、SMB5状态与温度/看门狗位解码，以及内核和host测试**共同编译的实际采集控制流**。
- `tools/build-battery75.py --kind observer` 构建只读observer，默认 `--kind facade` 仍构建策略模块。分别选择stage Makefile，验证真实ABI/exports；observer采用单独只读导入白名单，拒绝写regmap、充电setter、IRQ、原始SPMI注册、NV和电源操作API。

**手机电量、准确充电速度与75%实际限制仍未实现/未验收。** 没有安装或加载任何新模块、没有改活动DT/boot、没有访问PMIC。不能把离线模块或模拟测试升级为硬件采样。

### 读数与权限边界

1. 仅匹配Picasso / `7.3.1-picasso-wifi2`、显式 `xiaomi,picasso-pm7250b-observe` 节点和 `xiaomi,diagnostic-read-only` 声明。父必须为已绑定 `pmic-spmi`、SPMI SID2、PM7250B兼容及缓存revision subtype匹配，node的reg为公开QG基址。没有创建缺失PMIC设备或另建regmap。
2. 默认 `allow_reads=false`，probe只验证已有父设备/缓存元数据，不读诊断寄存器。`snapshot` / `capture_state` 都root0400。以后任何启用需独立具体授权与部署方案；目前DT没有该父/子节点，未启用。
3. 显式允许后，每个实例**在第一读前消耗一次attempt**，总窗口最多3秒。两份last-ADC四字节读数必须相同，QG/CHGR前后状态必须相同；读错误、超时、变化、不支持type/gain、QG未ready/电池缺失或reset sentinel均失败且不再读取重试。成功只返回同一缓存结果，错误同样sticky。截止检查不能中断已在底层阻塞的regmap事务，未来运行仍需PID1外层deadline/独立收尾。
4. QG只读type/subtype/status1与last ADC V/I；不读带vendor清除写入helper的status2，不读或更新SOC、SDAM、FIFO、PON/RTC，也不写hold/release。nominal ADC比例来自同一公开MiCode提交，不是pack校准；电流保留vendor“放电为正”约定，未自动改成标准Linux充电速度。
5. 输出显式标记 `measurement_age_unknown` / 非原子且未pack校准。两份相同值不证明数据新鲜。电量、温度和75%状态为null，可靠充电速度为false；不能据此允许充电。SMB5状态 `terminated` 不等于电池100%，`fullon`也不是SOC。
6. SMB5只读CHGR status1/2/7、enable命令值、recharge SOC配置及watchdog配置。硬温度标志不是电池°C、watchdog bite-disables-charging配置位不是已验证watchdog运行或所有并联路径停止。没有写enable、USB suspend、FCC/FV、JEITA、watchdog pet或充电配置。

### 75%实施方向的重要修正

固定公开参考仍为 [MiCode提交](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/tree/236f9eb092623c2bc69fa2e88eb647ad30562049)，主要使用完整 `qg-reg.h`、`qg-util.c`、`qpnp-qg.c`、`qg-soc.c` 和 `smb5-reg.h`。

`CHARGE_RCHG_SOC_THRESHOLD_CFG_REG` 控制**重新充电阈值**；`CHARGE_INHIBIT_THRESHOLD_CFG_REG` 是相对float电压的模拟差值，不是任意SOC上限。因此把75写到recharge寄存器不会建立75%充电上限，改变float电压也不能冒充准确SOC控制。本轮没有这样写入。

完整QG参考的 `process_udata_work` 处理userspace的 `QG_SOC` / `QG_SYS_SOC` 并更新软件SOC/SDAM；缺失准确估算不能靠旧SOC寄存器解决。仍需匹配实际pack的profile/NTC数据、校准/估算/FIFO处理，以及可靠真实电池温度。

更可能需要由真实gauge驱动的**有owner的充电禁止策略**及primary硬件保护/独立失效保护，同时覆盖主和并联充电路径并保持USB供电。原facade要求自主threshold的契约仍不能接到当前observer；尚未证明SMB5可直接提供该契约。看门狗bit7只是后续审计依据，不是给本轮增加写入或启用充电权限。没有实施控制fallback、扩大0–100%范围、禁用CountryIE/热保护或用CPU65°C替代电池温度。

### 实际验证与失败记录

- `observer-build1` 被内核READ宏冲突/7.3.1单group API拒绝，保留日志；修正后 `observer-build2` 又被导入白名单拦下 `mutex_init_generic` / `param_ops_bool`，审计为锁初始化/只读bool参数元数据后加入，仍拒绝任何写/控制API。
- `observer-build3` 成功；最终 `observer-build4-final` 与 `facade-build5-selector` 均成功，vermagic `7.3.1-picasso-wifi2 SMP preempt mod_unload aarch64`，真实built-in exports匹配、ABI参考config/exports/头不变。仅host构建，不加载/刷写。
- 15项新host测试编译**实际C decoder/采集核心**，覆盖许可拒绝零读、成功缓存、每次I/O失败无重试、type/gain、battery/QG状态、两份ADC/前后状态变化、总deadline前后、寄存器白名单与sentinel/符号/比例/温度/watchdog解码。没有真实SPMI、SOC、电池校准或watchdog验收。
- 全套594项：**575通过、19跳过、零失败/错误**，原22项电池策略/工具测试仍保留。
- 后续尝试取得完整 `smb5-lib.c` / `qpnp-smb5.c` 遇网络超时，部分文件不完整；120秒重试仍只取得部分 `qpnp-smb5.c`。保留失败和部分文件，**不把它们作为完整移植源或已验证控制回调**。上述结论只依赖已完整取得的固定参考，不声称完整SMB5移植成功。

受保护证据在 `out/battery-driver/` 的observer tests/build logs、两个最终manifest和源码stage；此前 `BATTERY-75.md`、原生无provider和旧构建失败保留。当前手机没因本轮改变，仍需独立设备接线、pack/profile、可信实时数据、所有充电路径与停止/恢复/看门狗/挂起/重启验收。此页不允许重复旧PON采样或用新observer绕过被消耗的权限。

## English

### What advances beyond the facade

The [battery facade/75% policy](BATTERY-75.md) had software interfaces but no usableQG/SMB5 backend. After another request to continue,this phase adds an **actual read-only diagnostic path through the existingPM7250B parent regmap**, not more facade interfaces:

- `kernel/battery/picasso-pm7250b-observe.c`: independently buildableGPL module,not a complete fuel-gauge/charger driver. No `power_supply` registration; it cannot masquerade as a calibrated facade supplier.
- `kernel/battery/pm7250b-observe.h`: fixed addresses,nominal ADC conversions,SMB5 state/temperature/watchdog decoding and the **actual capture control flow compiled into both kernel and host tests**.
- `tools/build-battery75.py --kind observer` selects the read-only observer; default `--kind facade` still builds the policy. Separate stage Makefiles,genuineABI/exports checks and strict observer import allowlist reject regmap writes,charger setters,IRQ/rawSPMI registration,NV/power APIs.

**Native percentage,reliable charging speed and actual75% limiting remain unimplemented/unverified.** No new module installed/loaded,no activeDT/boot change,noPMIC access. Offline modules/synthetic tests are not hardware captures.

### Reading and permission boundaries

1. Match onlyPicasso / `7.3.1-picasso-wifi2`,explicit `xiaomi,picasso-pm7250b-observe` node and `xiaomi,diagnostic-read-only`. Parent must be bound `pmic-spmi`,SPMI SID2,PM7250B-compatible with matching cached revision subtype; node reg is the publicQG base. No missingPMIC device creation or new regmap.
2. Default `allow_reads=false`. Probe validates existing parent/cached metadata only,no diagnostic register reads. Both `snapshot` / `capture_state` are root0400. Future enabling needs separately specific authorization/deployment; currentDT lacks this parent/child and nothing is enabled.
3. Once explicitly permitted,**consume one attempt before the first register read**,with a total3-second window. Two four-byte lastADC V/I copies and before/after QG/CHGR status must agree. I/O error,timeout,changes,unsupported type/gain,not-ready/missing battery or reset sentinel fail without read retry. Successful reads return the same cache; errors are sticky too. Deadline checks cannot interrupt an already-blocked underlying regmap transaction; future runtime still needs PID1 outer deadline/independent cleanup.
4. Read QG type/subtype/status1 and lastADC V/I only. Avoid status2 whose vendor helper writes to clear it; no SOC/SDAM/FIFO/PON/RTC access or hold/release writes. Nominal scales use the same publicMiCode reference,not pack calibration. Preserve vendor positive-discharge current; do not present it as normalized reliable Linux charging speed.
5. Explicit `measurement_age_unknown`,non-atomic/not-pack-calibrated output. Identical copies do not prove freshness. SOC,temperature and75%state are null,reliable speed false; these data cannot authorize charging. SMB5 `terminated` is not100%SOC,and `fullon` is not SOC either.
6. Read SMB5 CHGR status1/2/7,enable command value,rechargeSOC configuration and watchdog configuration only. Hard-temperature flags are not battery°C,and bite-disable configuration is not verified watchdog operation or stopping every parallel path. No enable,USB suspend,FCC/FV,JEITA,watchdog-pet or charge-configuration writes.

### Important correction for75% implementation

Fixed public reference remains [MiCode commit](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/tree/236f9eb092623c2bc69fa2e88eb647ad30562049),principally complete `qg-reg.h`,`qg-util.c`,`qpnp-qg.c`,`qg-soc.c`,`smb5-reg.h`.

`CHARGE_RCHG_SOC_THRESHOLD_CFG_REG` controls **recharge threshold**. `CHARGE_INHIBIT_THRESHOLD_CFG_REG` is an analog offset from float voltage,not an arbitrarySOC ceiling. Writing75 to recharge therefore cannot establish a75%cap; changing float voltage is not accurateSOC control. Neither was done.

CompleteQG `process_udata_work` consumes userspace `QG_SOC` / `QG_SYS_SOC` and updates softwareSOC/SDAM. Old SOC registers cannot replace reliable estimation. Actual pack profile/NTC matching,calibration/estimation/FIFO handling and trustworthy battery temperature remain necessary.

A likely implementation needs a real-gauge-driven **owned charge-inhibit policy**,primary hardware protections and independent failure protection,covering main/parallel paths while keepingUSB power. The facade's autonomous-threshold contract cannot bind to this observer; SMB5 is not established to supply that contract directly. Watchdogbit7 is future audit input,not new write/charge-enable permission. No control fallback,expanded0–100%range,CountryIE/thermal disabling or use ofCPU65°C as battery-temperature permission.

### Actual validation and preserved failures

- `observer-build1` failed on the kernelREAD macro/7.3.1 single-groupAPI. After correction,`observer-build2` rejected `mutex_init_generic` / `param_ops_bool` imports. Audit confirmed lock initialization/read-only bool metadata; add them without admitting write/control APIs. Preserve logs.
- `observer-build3` passed. Final `observer-build4-final` and `facade-build5-selector` both passed with `7.3.1-picasso-wifi2 SMP preempt mod_unload aarch64`,real built-in exports and unchangedABI config/exports/headers. Host builds only,no load/flash.
-15 new host tests compile the **actualC decoder/capture core**:no-permission zero reads,success caching,everyI/O failure without retry,type/gain,battery/QG state,ADC/endpoint changes,totaldeadline before/after,register whitelist,sentinels/signs/scales/temperature/watchdog flags. No realSPMI/SOC/pack-calibration/watchdog acceptance.
- Full594-test suite: **575 passed,19 skipped,no failures/errors**. Preserve earlier22 policy/status-tool tests.
- Attempts to fetch complete `smb5-lib.c` / `qpnp-smb5.c` timed out with incomplete files; a120-second retry still returned partial `qpnp-smb5.c`. Preserve failures/partials,**not complete port sources or validated control callbacks**. Conclusions above use complete pinned references only,not a claim of fullSMB5 port success.

Protected `out/battery-driver/` retains observer tests/build logs,two final manifests/source stages. Earlier `BATTERY-75.md`,native missing-provider evidence and build failures remain. No phone modification in this phase. Actual wiring,pack/profile,trusted live data,all charge paths,stop/resume/watchdog/suspend/reboot qualification remain separate. This does not authorize repeating oldPON sampling or bypassing consumed permissions via the observer.

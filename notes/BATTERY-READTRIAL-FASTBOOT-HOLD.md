# 已在Fastboot，安全前提未核验 / Already inFastboot; safety prerequisites unverified

> 2026-11-07 阶段快照，非PMICboot/采样验收。路径相对仓库根目录，私有标识/摘要/原始命令输出只存受保护 `out/`。 / Stage snapshot2026-11-07,notPMICboot/capture acceptance. Paths are root-relative;privateidentifiers/digests/rawoutputs remain protected under `out/`.

> 后续 / Follow-up：[已知引导恢复与NV阻断](BATTERY-READTRIAL-UNCLEAN-RETURN.md)。用户确认Linux live时按键，单次安全 `fastboot reboot` 已返回原Fedora/screen；stale dirty保留、1个普通work与last closed不符，WLAN正确拒绝，等新普通文件恢复许可。 / OperatorconfirmedliveLinuxkeys;one safe `fastboot reboot` returnedoriginalFedora/screen;retainedstaledirty/onework-lastclosed mismatch,WLANcorrectlyrefuses,pendingnewordinary-file recoverypermission.

## 中文

承接[普通引导恢复](BATTERY-READTRIAL-RETURN.md)。用户对“额外一次干净shutdown，确认off后Power+Volume Down进入Fastboot”的明确请求回复 `continue`，因此有这次shutdown许可；旧普通reboot许可仍已消耗，旧PON许可仍不可复用。原临时PM7250B一次boot/只读试验及安全返回范围没有扩大到flash/force/kexec/rawNV/校准/PON/RTC/charger/watchdog操作。

执行顺序准备保持为新原生前检、原WLAN/screen正常stop、独立closed checkpoint/descriptors/模块核验、只在关闭后候选普通文件绑定、一次干净shutdown、现场确认off后按键。但是 **最先的strict USB前检在host身份helper以 `StopIteration` 失败，尚未接触native Python**：Linux USB网卡已不存在。

另只读USB/Fastboot枚举显示一个原厂Fastboot设备。新有界identity脚本将当前USB serial/transport与此前已知手机标识比较，读取 `product`、`unlocked`、`partition-size:boot`、`max-download-size`，确认唯一原手机/Picasso/unlocked/128MiB boot边界。没有发送shutdown、reboot、boot、flash、module动作或PMIC采样。

### 暂停原因

- 手机**在本次正常关闭RF/screen和shutdown命令之前已经进入Fastboot**。物理进入方式、是否发生干净文件系统shutdown、是否按了Power组合键均未知；不归咎用户或设备，也不把Fastboot存在当作干净NV/文件系统证明。
- 最近已验证的旧工作状态仍是上一阶段原93资产/屏幕/WLAN active、新boot/session-owned live dirty、实际40/110保护、严格双栈WLAN SSH/TLS成功。**本次没有新owner cleanup、closed普通work/checkpoint及open-descriptor核验**。不能借用上一阶段关闭证据或删dirty来解锁诊断。
- 原runtime仍是上一阶段恢复的原版本；本阶段没有候选3文件重绑。新FDT试验未满足独立runtime/安全门槛，所以**不发送临时诊断 `fastboot boot`**。
- 额外一次干净shutdown许可未执行/消耗；一次诊断boot/permit/读取也未执行。只在Fastboot做了身份只读核验，不是新的PM7250B身份/采样boot。

需要先向现场用户澄清是否已经干净poweroff再按Power+Volume Down；然后协调安全回到已知工作boot并新检查实际文件系统/dirty-owner/NV checkpoint及保护状态。任何恢复命令须验证唯一设备、已知工作镜像/分区和授权边界；本快照没有发送恢复命令，也不是允许重复shutdown/reboot/boot、force或忽略stale dirty的指令。

### 证据

受保护 `out/battery-driver/readtrial1/native-stage2/`：`authorization.json`、`preflight.stderr`（host `StopIteration`）、`preflight.json`（无native结果）、`fastboot-initial.txt`、`usb-initial.json`、`inspect-fastboot.py`/stdout/stderr、`unexpected-fastboot.json`。未新跑host全suite或声称新原生验收。

## English

Follows [normal-boot restoration](BATTERY-READTRIAL-RETURN.md). User `continue` answered the explicitrequest for oneadditionalclean shutdown,thenPower+VolumeDown fromconfirmedoff. Thatshutdown is authorized;oldordinaryreboot remainsconsumed/oldPON permission unavailable. Existingone-shot temporaryPM7250B trial/safe-return scope didnotexpand toflash/force/kexec/rawNV/calibration/PON/RTC/charger-watchdog actions.

Plannedsequence remainsfreshnativepreflight,normaloriginalWLAN/screenstop,independentclosedcheckpoint/descriptors/modules,closed-onlycandidateordinaryfilebindings,onecleanshutdown,operatorconfirmedoff/keys. But **initialstrictUSB preflight failedhostidentityhelper `StopIteration` before nativePython contact**:LinuxUSB networkinterface wasmissing.

Separate readonlyUSB/Fastboot enumerationfoundone stockFastboot device. Newboundedidentityscript comparescurrentUSBserial/transportwithpreviouslyknownphone,queries `product`,`unlocked`,`partition-size:boot`,`max-download-size`,confirmsuniqueoriginalphone/Picasso/unlocked/128MiB bootbound. No shutdown/reboot/boot/flash/moduleaction/PMICcapture.

### Reason for pause

- Phone was**alreadyFastboot beforethisphase'snormalRF/screenclosure orshutdowncommand**. Physicalentry method/cleanfilesystemshutdown/Powerkeycombination unknown;no blameorclaimFastboot itselfprovescleanNV/filesystemstate.
- Latestverifiedworkingstate remainstheprecedingoriginal93assets/active screen-WLAN,newboot/session-ownedlive dirty,actual40/110,strictdual-stackWLAN SSH/TLS. **No newownercleanup/closedordinarywork-checkpoint/open-descriptor checks here**. Do notborrowearlierclosedproof ordelete dirtytoadmitdiagnostics.
- Runtime remainspreviousrestoredoriginal;no candidate3-filerebindingthisphase. NewFDT trial lacksindependentruntime/safety acceptance,so **no diagnostic temporary `fastboot boot`**.
- Additionalclean shutdown grant remainsunused/unconsumed;diagnosticboot/permit/read likewiseunexecuted. Fastbootidentityreadonlyinspection isnotPM7250Bidentity/captureboot.

Firstclarifywhetheroperatorcleanlypoweredoff beforePower+VolumeDown,thencoordinatesafe known-workingboot return andfreshactualfilesystem/dirty-owner/NVcheckpoint/protectionchecks. Recoverycommands stillneedunique device/knownworkingimage-partition/authoritychecks. None was sentinthissnapshot;this isnotpermissionforrepeatedshutdown/reboot/boot,force or ignoringstaledirty.

### Evidence

Protected `out/battery-driver/readtrial1/native-stage2/`:`authorization.json`,`preflight.stderr`(host `StopIteration`),`preflight.json`(nonativeresult),`fastboot-initial.txt`,`usb-initial.json`,`inspect-fastboot.py`/stdout/stderr,`unexpected-fastboot.json`. No newfullhostsuite ornativeacceptanceclaim.

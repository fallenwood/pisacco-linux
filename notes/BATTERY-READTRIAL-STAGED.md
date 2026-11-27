# 只读电池试验已暂存，等待现场引导 / Read-only battery trial staged, awaiting physical boot

> 2026-11-07 阶段快照，非新boot/PMIC采样验收。路径相对于仓库根目录；原始标识、摘要、文件/xattrs和journals只保存在受保护 `out/`。 / Stage snapshot dated2026-11-07,not newboot/PMIC acceptance. Paths are root-relative; raw identifiers,digests,file/xattr contents/journals remain protected in `out/`.

> 后续 / Follow-up：[普通重启未入Fastboot；已恢复](BATTERY-READTRIAL-RETURN.md)。一次干净reboot返回原FDT Fedora，原runtime/screen/WLAN恢复并验证，重启许可消耗、无PMIC试验/采样。以下是之前暂存快照。 / Onecleanreboot returnedordinaryFedora/originalFDT;originalruntime/screen/WLAN restored/verified,rebootpermission consumed,noPMICtrial/capture. Below is the precedingstaging snapshot.

## 中文

用户在 [试验准备](BATTERY-READTRIAL.md) 后确认已在设备旁、准备配合临时Fastboot及返回原工作引导。范围仍仅只读PM7250B身份/固定诊断和安全恢复，不是永久刷写、kexec、rawNV/校准或PON/RTC采样许可。

### 实际已做

- 新只读前检：原boot/屏幕/WLAN PID/live dirty、93资产与旧manifest/activation均匹配，最高36.1°C。完整boot分区 **134,217,728字节 O_DIRECT只读**，image prefix/whole摘要与已接受Fedora45镜像及零尾部匹配；未写分区，结束样本最高35.1°C。
- 手机受保护归档保存原3个要替换的普通文件（screen worker、runtime manifest、activation）及xattrs/UID/GID/mode、原session/dirty/checkpoint证据和8个候选文件。此时先没有改活动文件。
- 通过单次PID1有界service正常停止旧WLAN和screen。父返回 `operator_stop` / `safe_cleanup_complete`，DSP offline、WLAN消失、core/CPU限制恢复、报告共享RAM清零2,621,440字节、checkpoint committed；屏幕WLED正常卸载。
- **另一个原生进程独立复核** DSP/WLAN/模块关闭、dirty由原owner清理且缺席（没有手工删除）、三个普通work副本匹配closed checkpoint、所有PID无work/RMTFS open descriptor。34.1°C结束样本。共享RAM字节计数是父cleanup证据，不是本轮独立raw RAM采样。
- RMTFS退出又有 `TimeoutError: Root controller lease expired`；旧/新失败及新退出journal保留，不reset-failed，不把干净RF/NV清理描述成无失败状态。另一个TFTP child正常停止。
- 独立闭合后才安装8个普通文件：screen仅FDT pin更改、候选runtime/activation绑定、observer/module及3个PID1模板。新trial screen允许、Wi-Fi/probation/power禁止；所有93个候选资产匹配。原65°C screen/WLAN及40/110 CPU保护不改，原credentials/profile/RF证明不重标。

### 一次安装验证错误，如何处理

8个文件已完成写入、daemon-reload后，installer把timer当service访问不存在 `MainPID`，以 `KeyError` 退出。保留失败service和记录，**没有重放install或重写8文件**。新独立只读v2 verifier按unit类型检查：所有新unit inactive/static，service MainPID0，timer不要求MainPID；原文件xattrs与备份一致，全部8文件/93资产、新activation/FDT/boot绑定均匹配。真实手机 `systemd-analyze verify` 全部模板通过。

此时无诊断permit、新module未加载、新unit未启动；原screen/WLAN都成功inactive。boot仍旧镜像/旧FDT，尚无重启、Fastboot、PMIC读/写或rawNV/校准/PON/RTC采样；电量/充电速度/75%上限仍不可用。新runtime对旧live FDT不适用，不能直接启用实验screen/RF。

### 等现场协调与独立恢复保护

手机PID1提前启动600秒临时恢复timer：**只在原boot/旧FDT、RF仍闭合、备份与当前文件为已知旧/候选版本时**恢复原3个普通文件。它不force、不删dirty、不重启、不自动启动RF/屏幕；如果boot已变或owner不闭合则拒绝并留证据。原备份和实验文件保留。不能把这个临时timer当作新boot的永久恢复或PMIC watchdog。

还没有请求用户强制Power重置。现场拟先让用户只按住Volume Down，再确认后发一次**干净普通reboot**，在固件阶段用物理键进入原厂Fastboot；只看到/独立验证唯一设备、产品、解锁、boot/download bounds后执行一次临时 `fastboot boot`。若未进入、恢复timer已触发或任何状态变动，须重新读状态，不重发reboot/boot、不永久flash或绕过许可。

新boot仍需FDT/config/runtime/screen/CPU门槛验收、独立短期PM7250B permit、单次诊断与独立正常卸载。boot/采样授权尚未执行消耗，不把旧PON一次许可重用。现场无法继续时先保持RF/NV闭合和USB可恢复；恢复已知工作文件后正常功能恢复须验证owner及基线，不盲目启动。

### 证据

`out/battery-driver/readtrial1/native-stage1/` 包含fresh前检、plan、完整boot只读核验、准备/原备份metadata、`stopped.json`、`independent-closed.json`、`installed.json`（验证错误）、`installed-verified-v2.json`、`exit-journals.json`及stderr/私有脚本。没有新host全套测试；上一阶段 **622项/603通过/19跳过** 仍为旧host快照，不称新原生boot或采样验收。

## English

The user confirmed readiness to assist with temporaryFastboot and return to known-working boot after [preparation](BATTERY-READTRIAL.md). Scope remains boundedPM7250B identity/fixed diagnostics/safe restoration,not permanentflash,kexec,rawNV/calibration orPON/RTC sampling.

### Actual operations

- Freshreadonly preflight:originalboot/screen/WLAN PIDs/live dirty,all93 assets/oldmanifest/activation match,peak36.1°C. Full **134,217,728-byte O_DIRECT read-only boot** matches acceptedFedora45 imageprefix/whole digest and zerotail,no partitionwrite;endpeak35.1°C.
- Protected phone archive preserves3 original ordinaryfiles(screenworker/runtime manifest/activation),xattrs/UID/GID/modes,sessions/dirty/checkpoint evidence and8 candidates,before live-file replacement.
- SinglePID1-bounded normalstop of oldWLAN/screen. Parent `operator_stop` / `safe_cleanup_complete`,DSPoffline/WLANabsent,restoredcore/CPU limits,reported2,621,440 cleared sharedRAMbytes,committedcheckpoint;normalWLED unload.
- **Separate nativeprocess independently checks** closedDSP/WLAN/modules,dirtycleared byowner—not manualdeletion—threeordinarywork copies matchingclosedcheckpoint,no work/RMTFS descriptors acrossPIDs.Endsample34.1°C. SharedRAMbyte count is parentcleanup evidence,not independentrawRAM sampling here.
- RMTFSexit again reports `TimeoutError: Root controller lease expired`;preserve old/new failures/newexitjournal,no reset-failed or zero-failure claim. TFTPchild stopped normally.
- Onlyafterindependentclosure,install8 ordinaryfiles:screenFDTpins,candidate runtime/activation,observer/collector and3PID1templates. Screenallowed,Wi-Fi/probation/powerdenied;all93 candidate assets match. Preserve65°Cscreen/WLAN,40/110CPU,credentials/profiles and historicalRF proof labels.

### One installer-verification error and response

Afterall8 writes/daemon-reload,installer queried nonexistenttimer `MainPID` as if service and exited `KeyError`. Preservefailedunit/record;**no installreplay or rewriting8 files**. Independentreadonlyv2 verification distinguishes unittypes:allinactive/static,serviceMainPID0,no timerMainPID requirement. Originalxattrs match backups,all8 files/93 assets/newactivation/FDT/boot bindings match. Native `systemd-analyze verify` passes alltemplates.

No diagnosticpermit,moduleload or newunitstart. Originalscreen/WLAN successfullyinactive. Stilloldboot/FDT,no reboot/Fastboot/PMICread/write/rawNV/calibration/PON/RTCsampling;SOC/speed/75%cap unavailable. Candidate runtime is not applicable to oldliveFDT;do not directlyactivate trialscreen/RF.

### Operator coordination and independent restoration

PID1 has a600-second temporaryrestore timer:restore only3 originalordinaryfiles **in originalboot/oldFDT,closedRF and known old/candidate file hashes with matchingbackup**. No force/dirtydeletion/reboot/automaticRF/screen start. Refusechangedboot/unclosedowner and retain evidence;preservebackup/experimentalfiles. This is not permanentnewboot recovery orPMICwatchdog.

No forcedPowerreset request. Plannedcoordination:operatorholdsVolumeDown only,thenconfirmation precedes exactlyone **clean ordinaryreboot**,using physicalkey duringfirmware entry to stockFastboot. Independentlyverifyunique device/product/unlocked/boot-download bounds before one temporary `fastboot boot`. Failedentry,triggeredrestoretimer or changedstate requires readonlyinspection,no reboot/bootreplay/permanentflash/permissionbypass.

Newboot still needsFDT/config/runtime/screen/CPU validation,independentshortPM7250B permit,one diagnostic and independentnormalunload. Boot/sampling grants have not been executed/consumed;no oldPON permission reuse. Ifoperator cannotcontinue,retainclosedRF/NV/USB recoverability;normalfeature restoration afterknownfiles requires owner/baseline checks,not blindstart.

### Evidence

Protected `out/battery-driver/readtrial1/native-stage1/`:freshpreflight,plan,fullbootreadonlyverification,prepared/backupsmetadata,`stopped.json`,`independent-closed.json`,`installed.json`(validatorerror),`installed-verified-v2.json`,`exit-journals.json`,stderr/private scripts. No newfullhostsuite;previous **622 tests/603passed/19skipped** remains a priorhostsnapshot,not newnativeboot/capture acceptance.

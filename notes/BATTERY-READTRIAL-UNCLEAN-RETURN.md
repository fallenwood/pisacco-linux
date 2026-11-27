# 强制按键后的已知引导恢复，Wi-Fi安全阻断 / Known-boot return after live key reset; Wi-Fi blocked

> 2026-11-07 阶段快照，非PM7250B试验boot/采样验收。路径相对仓库根目录；私有标识、摘要、文件系统/控制器原始journal保留在受保护 `out/`。 / Stage snapshot2026-11-07,notPM7250Btrialboot/capture acceptance. Paths are root-relative;privateidentifiers,digests,rawfilesystem/controllerjournals stay protected under `out/`.

> 后续 / Follow-up：[普通NV副本恢复完成](BATTERY-READTRIAL-NV-RECOVERY.md)。新明确许可后，保存旧work/dirty/checkpoint、核验普通backup并恢复，独立闭合与一次原WLAN启动/严格双栈SSH-TLS通过；无新boot/PMIC采样，以下保留恢复前阻断快照。 / Fresh explicitpermission ledtopreservation/verifiedordinarybackups/restoration,independentclosure/oneoriginalWLANstart/strictdual-stackSSH-TLS pass.No newboot/PMICcapture;belowretainspre-recoveryhold snapshot.

## 中文

承接[Fastboot安全暂停](BATTERY-READTRIAL-FASTBOOT-HOLD.md)。用户明确说明在Linux仍运行时按了Power+Volume Down。因此不能认为正常RF/NV owner清理或文件系统shutdown已完成；不是将这个物理操作作为后续许可/可重放方法。

### 实际安全返回

- 在已有“安全返回已知工作引导”范围内，新脚本复核唯一原Fastboot USB transport/身份、Picasso/unlocked/128MiB boot界限，以及host已接受Fedora45恢复镜像字节/大小、之前完整O_DIRECT只读boot证据和上阶段已恢复runtime的boot绑定。
- 持久记录新单次恢复intent后，仅发 **一次 `fastboot reboot`** 返回已安装原boot，returncode0，不重试。没有临时 `fastboot boot`、flash、kexec、强制reset、PMIC/charger/watchdog/PON/RTC或rawNV访问；并未消耗额外一次干净shutdown许可。
- 新原生只读检查确认新的普通boot、原7.3.1-picasso-wifi2 FDT/config、原runtime/activation及 **全部93资产**；screen active，早期thermal policyactive/success、8CPU实际40°Cpassive/110°Ccritical，结束样本最高34.7°C。
- WLAN不存在、DSPoffline，RF/RMTFS模块未加载、所有PID无work/RMTFS open descriptor。诊断module/permit不存在。屏幕服务的65°C软件保护代码不变，WLAN同保护也没有弱化。

### 核心发现：不自动修复或放行

- 原 `dirty.json` 仍在，boot/session明确归属于重置前已记录的live owner，而非当前boot。没有删除、改写、移动或把它交给新owner。
- 只对 **三个已有普通8MiB work文件** 做安全类型/mode/UID/唯一inode和hash检查，**其中1个不匹配最后closed checkpoint**。这不是raw分区/校准寄存器访问，没有导出NV内容。
- 新Wi-Fi controller以 `failed` / MainPID0 / NRestarts0拒绝，`nv_armed=false`，保留完整失败journal及cleanup记录。新boot的初期“未armed cleanup”不能为旧owner的NV生命周期盖章；不能reset-failed、强行启动RF、给当前work摘要盖新checkpoint或仅归档/删除dirty来解锁。
- 文件系统恢复journal单独只读保留；Fedora及screen重新运行不证明被中断的NV写完整或最后work等于clean状态，也不声称文件系统已损坏。

### 当前边界与待新许可方案

当前Fedora/USB SSH与screen已恢复，**Wi-Fi安全阻断**；不是上一阶段双栈WLAN恢复仍有效的当前状态。PM7250B trial继续blocked，无candidate parentboot、permit/采样、真实SOC/速度/75%控制。额外干净shutdown尚未发送；不在恢复检查中自动继续试验。

拟请求另一个明确、有限的 **普通文件恢复许可**：先保存当前3work/旧dirty/checkpoint证据，再核验已有只读普通backup的provenance/bytes，只从这些已有普通backup恢复3work并提交相符closed checkpoint；仅在新boot、旧owner确已死、RF/DSP/modules/offline、无descriptor及40°C/实际40-110保护门槛下退役旧dirty。最后另进程独立闭合核验，然后一次正常原同profileWLAN owner启动。没有rawNV/校准读、原始分区写、credentials导出、新profile/RF证明重标、force或boot。

**上述方案尚未获准/执行**。旧 `out/network-thermal-repair/recover-work.py` 与过去授权只可作为审计参考，不可直接重放。若原backup/所有权/闭合不成立则拒绝；实际保留档案、来源、失败及恢复结果，不能把post-crash work直接宣称为新的calibration/clean checkpoint。

### 证据

受保护 `out/battery-driver/readtrial1/native-stage2/`：`reboot-known-working.py`、`known-working-return-intent.json`/result/stdout/stderr、`inspect-recovered-*`、`recovered-inspection.json`/stderr、`filesystem-recovery-journal.jsonl`/stderr。没有新host全suite、PMICboot或采样验收。

## English

Follows [Fastboot safetyhold](BATTERY-READTRIAL-FASTBOOT-HOLD.md). OperatorconfirmedPower+VolumeDown whileLinux stillrunning. NormalRF/NVowner cleanup/filesystemshutdown cannot be assumed;thisphysicaloperation isnotfuturepermission/replayinstruction.

### Actual safe return

- Underexistingknown-workingreturnscope,newscript validatesuniqueoriginalFastbootUSBtransport/identity,Picasso/unlocked/128MiBbootbound,acceptedhostFedora45recoveryimagebytes/size,priorfullO_DIRECTreadonlyinstalledboot evidence andprecedingrestoredruntimebootbinding.
- Durablenewone-shotrecoveryintent then **one `fastboot reboot`**,returncode0/no retry,returninginstalledoriginalboot. No temporary `fastboot boot`/flash/kexec/forcedreset/PMIC/charger-watchdog/PON/RTC/rawNV operation. Additionalcleanshutdownpermission remainsunused.
- Newnativereadonlychecks confirmnewordinaryboot/original7.3.1-picasso-wifi2 FDT/config/runtime/activation/**all93assets**;screenactive,earlythermalpolicyactive/success,all8CPUactual40°Cpassive/110°Ccritical,endpeak34.7°C.
- WLANabsent,DSPoffline,no RF/RMTFSmodules,allPIDswithoutwork/RMTFSdescriptors. Diagnosticmodule/permitabsent. Original65°Cscreenprotectioncodeunchanged/WLANsameguardnotweakened.

### Key finding: no automatic repair/admission

- Original `dirty.json` retained,boot/sessionbelongtorecordedpre-resetliveowner,notnewboot. Nodeletion/edit/move/reassignmenttofreshowner.
- Safetytype/mode/UID/uniqueinode/hashchecks onlyon **threeexistingordinary8MiBworkfiles**: **one differsfromlastclosedcheckpoint**. Notrawpartition/calibrationregisteraccess/noNVcontentexport.
- NewWi-Fi controllerrefuses `failed`/PID0/NRestarts0,`nv_armed=false`;retainfullfailurejournal/cleanuprecord. Newboot'sunarmedcleanup cannotcertifyoldownerNVclosure. No reset-failed/forcedRFstart/adoptingpost-crashhashesasnewcheckpoint ormerelyretiringdirtytoadmitRF.
- Filesystemrecoveryjournalretainedreadonly. RunningFedora/screendoesnotproveinterruptedNVwritecomplete/workclean;no filesystemcorruptionclaim.

### Current boundary and proposed new permission

Fedora/USBSSH/screenrestored,**Wi-Fi fail-closed**;precedingdual-stackWLANrestoration isnotcurrentstate. PM7250Btrialstillblocked,no candidateparentboot/permit/capture/realSOC-speed-75%control. No additionalcleanshutdownsent/automatictrialcontinuation.

Proposedfresh explicitbounded **ordinary-file recoverypermission**:preservecurrent3work/olddirty/checkpointevidence;validateexistingreadonlyordinarybackup provenance/bytes;restore3workonlyfromthoseexistingbackups andmatchingclosedcheckpoint. Retireolddirtyonlyinnewboot withprovenoldownerdead,RF/DSP/modulesoffline,no descriptors,40°C/actual40-110gates. Separateindependentclosedchecks thenonenormaloriginalsame-profileWLANownerstart. No rawNV/calibrationread/rawpartitionwrite/credentialexport/newprofile-proofrelabelling/force/boot.

**Not yetauthorized/executed**. Historical `out/network-thermal-repair/recover-work.py`/oldpermission areauditreferences,notreplayable. Refuseinvalidbackups/ownership/closure;preservearchives/provenance/failures/results,nevercertifypost-crashworkasnewcalibration/cleancheckpoint.

### Evidence

Protected `out/battery-driver/readtrial1/native-stage2/`:`reboot-known-working.py`,`known-working-return-intent.json`/result/stdout/stderr,`inspect-recovered-*`,`recovered-inspection.json`/stderr,`filesystem-recovery-journal.jsonl`/stderr. No newfullhostsuite/PMICboot/captureacceptance.

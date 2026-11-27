# 普通重启未入Fastboot；已恢复 / Normal reboot missedFastboot; restored

> 2026-11-07 阶段快照。没有PM7250B试验boot或采样验收；路径相对仓库根目录。私有boot/session/设备/网络标识及摘要只保留于受保护 `out/`。 / Stage snapshot2026-11-07,notPM7250B trialboot/capture acceptance. Paths are repository-root-relative;privateboot/session/device/network identifiers/digests remain protected under `out/`.

> 后续 / Follow-up：[已在Fastboot，安全前提未核验](BATTERY-READTRIAL-FASTBOOT-HOLD.md)。额外shutdown获准但新前检前手机已Fastboot，尚未正常stop/shutdown或trial boot；等待现场澄清，不能把本篇恢复快照当作新闭合证明。 / Additionalshutdown authorized butphonealreadyFastboot beforefreshpreflight,no normalstop/shutdown/trialboot;pendingoperatorclarification. Thisrestoration snapshot isnotfreshclosedproof.

## 中文

承接[暂存阶段](BATTERY-READTRIAL-STAGED.md)。用户回复 `holing`，按上一条明确请求理解为只按住Volume Down、保持USB连接。没有请求强制Power复位，也没有猜测软件bootloader target。

### 实际结果与保留的失败

1. 第一handoff前检在任何native reboot intent/command之前拒绝：`systemctl stop <original-boot-restore-timer>` 返回5，timer已600秒到期、完成原3文件普通恢复并被PID1回收。保存失败；独立只读确认原boot未变、native reboot intent缺席、3个原文件匹配、dirty缺席、恢复记录成功。**没有重复reboot命令**。
2. 有条件的新handoff允许“timer缺席且已完成有owner的恢复”，只重新绑定被timer恢复的3个候选文件，不重放8文件install；全部93个候选资产/原liveFDT/config、closed work checkpoint、无work/RMTFS descriptors/原owner模块、40°C门槛复核后，持久写一次native intent，发 **一次 `systemctl reboot`**。SSH返回255且intent已完整收到，故不重发。
3. 没出现Fastboot transport。Linux USB gadget重新枚举；早期strictUSB SSH22拒绝连接。一次已识别USB serial有界只读查询缺少end marker而timeout，保存原始记录，未重试。原始记录显示 **Fedora45已到authenticated serial getty、7.3.1-picasso-wifi2与新boot**；查询文本被getty当login输入，不是root shell，不绕过认证/改host keys。后来strictUSB SSH正常，另原生只读确认新普通boot、**原已工作FDT/config**，不是候选FDT/PM7250B parent probe。
4. 两个普通feature unit启动时因候选activation与原FDT不适用而被 `exec-condition` 跳过，inactive/MainPID0/NRestarts0，而不是模块/RF半加载失败。屏幕/WLAN/DSP关闭、dirty缺席、closed普通work/checkpoint一致，无open work/RMTFS descriptor，thermal policyactive/exited/success、8个CPU实际40°Cpassive/110°Ccritical、样本最高34.4°C。PMICcollector/module/permit仍缺席/未运行。
5. 在明确安全返回范围内，仅恢复有hash/xattrs/UID/GID/mode备份的3个原普通文件，daemon-reload；保留5个新静态诊断文件/受保护证据，不启用它们、不发permit。初次独立return verifier错误要求跳过unit的Result必须success而拒绝；保存失败。另只读检查确认 `exec-condition` 属于无PID的已知skip状态；v2按inactive/PID0/NRestarts0及success/exec-condition区分，独立核验原93资产/FDT、实际40/110、closed checkpoint/descriptors通过，最高34.7°C。没有通过reset-failed掩盖状态。
6. 原runtime独立通过后，单次正常启动原screen及同profileWLAN有owner服务，用原保护/consent/manifest，非盲目insmod/RF重试。另进程复核：原93资产/runtime/activation恢复、新普通boot上screen/WLAN active、NRestarts0、live dirty归新boot/session owner、40/110与65°C软件保护仍原样，样本最高33.7°C。**Strict WLAN SSH及真实IPv4/IPv6 HTTPS TLS均通过**；无battery provider/module。

### 当前边界

- 原工作Fedora45、屏幕/WLAN已经恢复。原boot分区未写、没有 `fastboot boot`/flash/kexec；候选PM7250B身份父节点从未在本轮boot，未发一次诊断permit/读取，SOC/可靠速度/75%上限仍不可用。
- 这次普通重启许可已消耗，不再自动重启。Fastboot未进入的具体原因不确定；不声称物理键确实被固件识别，不猜测用户按错或硬件问题。
- 新试验仍需新明确的额外安全boot协调许可及现场验证；可讨论一次干净shutdown、确认Linux关闭后从off用Power+Volume Down进入原厂Fastboot，但**这只是待授权计划**，不是已经请求/执行或保证可行。仍不允许强制reset、永久flash、未验证kexec、PON/RTC/校准/rawNV、charger/watchdog控制。成功Fastboot也仍需唯一身份/解锁/大小边界、独立新FDT runtime门槛、短permit与一次read/cleanup。
- 保留旧/新RMTFS退出 `Root controller lease expired`、先前regulatory/密钥移除问题、installer timerMainPID失败、timer回收handoff失败、serialtimeout、return skip状态误判；恢复网络并不解决这些历史缺陷或证明新PMIC功能。

### 证据

`out/battery-driver/readtrial1/native-stage1/`：`reboot-handoff.*`、`blocked-handoff-independent.json`、`reboot-handoff-v2.*`、`fastboot-current.txt`（零设备）、`usb-after-reboot.json`、`serial-after-reboot.*`、`linux-reach-after-getty.json`、`normal-return-preflight.json`、`returned-files.json`、`returned-independent.stderr`、`return-owner-result.txt`、`returned-independent-v2.json`、`returned-start-result.json`、`returned-live-preflight.json`、`returned-WLAN-SSH-TLS.json`。私有日志非公开可重放指南。没有新host全suite；622/603/19仍为先前host快照。

## English

Follows [staging](BATTERY-READTRIAL-STAGED.md). User `holing` was interpreted against the preceding explicitrequest as holdingVolumeDown only/keepingUSB attached. No forcedPowerreset request or guessed softwarebootloader target.

### Actual results and preserved failures

1. Initialhandoff refused **before anynative rebootintent/command**:stopping original-bootrestore timer returned5 because600seconds elapsed,owned3-file restorationcompleted andPID1collectedtimer. Preservefailure;independentreadonlychecks confirmedsameboot,no native rebootintent,3originalfiles match,dirtyabsent/successfulrestore record. **No rebootcommand replay**.
2. Conditionalcontinuation admitsmissingtimer onlywithcompletedownedrestore,rebinds only3 restoredcandidatefiles,not8-file installreplay. Recheckall93candidate assets/oldliveFDT/config,closedordinarycheckpoint/no work/RMTFS descriptors/modules/owners and40°C gate;durableintent then **one `systemctl reboot`**. SSH255 withcompleteintent received;no resend.
3. NoFastboot transport. LinuxUSB gadget re-enumerated;initialstrictUSB SSH22 refused. OneidentifiedUSBserialboundedreadonlyquery timedoutmissingendmarker,rawrecord preserved/no retry. It shows **Fedora45authenticatedserialgetty,7.3.1-picasso-wifi2,newboot**;querytext waslogininput,notrootshell. No authentication/host-key bypass. LaterstrictUSB SSHworked;separatenativechecks verifiednewordinaryboot with **originalknownworkingFDT/config**,notcandidateFDT/PM7250Bparentprobe.
4. Originalfeatureunits skipped `exec-condition` duecandidateactivation/oldFDT mismatch:inactive/PID0/NRestarts0,notpartialmodule/RF loadfailure. Screen/WLAN/DSPclosed,dirtyabsent,closedordinarywork/checkpointmatch,no work/RMTFSdescriptors. Thermalpolicyactive/exited/success,all8CPUactual40°Cpassive/110°Ccritical,samplepeak34.4°C. No diagnosticpermit/module/collectoractivity.
5. Withinexplicitknown-workingreturnscope,restoreonly3 originalordinaryfilesfromhash/xattrs/UID/GID/mode backups,daemon-reload. Retain5staticdiagnosticfiles/protectedevidence without enabling/permit. Initialindependentreturnverifier incorrectlyrequiredsuccessResult forskippedunits andrefused;preservefailure. Separatereadonlycheck confirmedknownnoPID `exec-condition`;v2distinguishesinactive/PID0/NRestarts0 andsuccess/exec-condition. Independentoriginal93assets/FDT,40/110,closedcheckpoint/descriptors pass,peak34.7°C. No reset-failed concealment.
6. Afterindependentoriginalruntimechecks,one normalstart oforiginalscreen/same-profileWLAN ownedservices withoriginalguards/consent/manifest,notblindinsmod/RFretry. Separateprocess verifiesoriginal93assets/runtime/activation,newordinaryboot screen/WLANactive/NRestarts0,newboot/session-ownedlive dirty,unchanged40/110 and65°Csoftwareguards,samplepeak33.7°C. **StrictWLAN SSH plus realIPv4/IPv6 HTTPS TLS pass**;no batteryprovider/module.

### Current boundaries

- WorkingFedora45/screen/WLAN restored. No bootpartitionwrite,`fastboot boot`/flash/kexec. CandidatePM7250Bparentnever bootedinthisphase,no diagnosticpermit/read. SOC/reliablespeed/75%cap stillunavailable.
- Ordinaryreboot permissionconsumed;no automaticadditionalreboot. ExactcauseoffailedFastbootentry unknown;no claimfirmware recognizedphysicalkey,no guessingoperator/hardwarefault.
- Anothertrialneedsfresh explicitadditional safe-bootcoordination permission/operatorchecks. Possibleclean shutdown,thenPower+VolumeDown fromconfirmedoff is **unapprovedfutureplan**,notrequested/executed/provableyet. Noforcedreset/permanentflash/unvalidatedkexec/PON/RTC/calibration/rawNV/charger-watchdog controls. Fastbootstillrequiresuniqueidentity/unlocked/sizebounds,newFDT-runtime acceptance,shortpermit/onecapture/cleanup.
- Preserveold/newRMTFS `Root controller lease expired`,priorregulatory/key-removal defects,timerMainPID validatorfailure,collectedtimerhandofffailure,serialtimeout/returnskipmisclassification. Networkrestorationdoesnotfixhistoricaldefects orvalidatenewPMICcapabilities.

### Evidence

Protected `out/battery-driver/readtrial1/native-stage1/`:`reboot-handoff.*`,`blocked-handoff-independent.json`,`reboot-handoff-v2.*`,`fastboot-current.txt`(zerodevices),`usb-after-reboot.json`,`serial-after-reboot.*`,`linux-reach-after-getty.json`,`normal-return-preflight.json`,`returned-files.json`,`returned-independent.stderr`,`return-owner-result.txt`,`returned-independent-v2.json`,`returned-start-result.json`,`returned-live-preflight.json`,`returned-WLAN-SSH-TLS.json`. Privatelogsarenotpublicreplayinstructions.No newfullhostsuite;622/603/19remainspriorhostsnapshot.

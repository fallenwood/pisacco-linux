# PM7250B只读试验准备 / PM7250B read-only trial preparation

> 2026-11-07 授权后的准备快照；仓库路径相对于根目录。私有启动/设备/PID标识、摘要、runtime/网络数据留在受保护 `out/`，不在本文公开。 / Preparation snapshot after authorization on2026-11-07. Repository paths are root-relative. Private boot/device/PID identifiers,digests,runtime/network data stay in protected `out/`,not this page.

> 最新暂存阶段 / Latest staged phase：用户确认现场配合后，RF/screen已正常停止且另进程独立核验闭合；8个普通试验文件已安装/验证，timer验证KeyError保留，无permit/module/boot/PMIC采样；见[暂存与等待现场引导](BATTERY-READTRIAL-STAGED.md)。下面原服务仍active的记录是前检准备快照。 / Following operator readiness,RF/screen stopped normally with independent closed-state checks;8 ordinarytrialfiles installed/verified,retainedtimer-validationKeyError,no permit/module/boot/PMICsampling. See [staging and physical-boot wait](BATTERY-READTRIAL-STAGED.md). Activeoriginalfeatures below describe the earlierpreparation snapshot.

> 后续结果 / Follow-up outcome：[普通重启未入Fastboot并恢复](BATTERY-READTRIAL-RETURN.md)：一次干净reboot已执行/许可消耗，仍原FDT；原runtime/screen/WLAN及strict双栈WLAN SSH/TLS恢复，无PMICboot/采样，另boot尝试待新许可。 / Onecleanreboot executed/grantconsumed,originalFDT remains;originalruntime/screen/WLAN andstrictdual-stackWLAN SSH/TLS restored,noPMICboot/capture,anotherboot attemptneedsfreshpermission.

## 中文

### 新授权与实际当前状态

用户明确同意“guarded reboot and PM7250B identity/read-only diagnostic trial”，范围为有界身份/固定诊断只读试验；不授权永久刷写、充电/看门狗寄存器更改、raw NV/校准、PON/RTC power-reason采样或重复一次操作。此前 [DTB候选](BATTERY-OBSERVER-DTB.md) 的“未授权”是旧准备阶段快照，不删除它。

本轮实际只做**原生只读前检、临时镜像和collector/runtime离线准备**，未启动试验。手机仍原boot、原screen/WLAN PID、93个资产及manifest/activation不变、原live dirty完整保留；两服务和实际thermal-policy服务active/NRestarts0。八组40°C passive/110°C critical保持，前检最高37.1°C、最后只读样本最高37.8°C。无新电池模块/provider，collector未安装。**电量/准确速度/75%实际限制仍不可用。** 没有停RF/屏幕、重启、Fastboot、kexec、刷写、PMIC诊断或raw NV/校准访问。

首份前检把early-cooling unit名称写成不存在的名称；该inactive条目不表示降温失效。保留原记录，另行只读复核真实 `picasso-thermal-policy.service` 为active/exited/success、NRestarts0，实际trip也一直为40/110。

### 为什么需要现场临时Fastboot启动

运行kernel支持KEXEC/OF_OVERLAY，`kexec_load_disabled=0`，但手机无kexec可执行文件，kexec的DTB/保留内存/驱动关闭交接未验收，普通重启许可不自动授权尝试它。当前SPMI core没有动态OF重配置注册，不能仅靠overlay创建新PMIC，再用裸SPMI创建设备绕过边界。

选择之前已审查的原厂 `fastboot boot` 临时路径，不写boot分区；普通Linux重启只会启动原已安装镜像而不是新DTB。需要用户现场协助进入原厂Fastboot，之前先独立闭合RF/NV并停屏幕。**当前尚未要求立即进入或发出boot命令；请勿在live dirty/owner运行时自行重启。** 临时镜像及新runtime不能继承旧FDT成功证明。返回原已知工作镜像/runtime的安全恢复也须在具体试验/现场协调范围内确认。

### 已准备的具体代码/产物

- `tools/prepare-battery-observer-boot.py`：从已接受的Android boot v2中解码copydown的链接指针，抽取**实际Linux字节**，先重新组装旧shim/boot并要求逐字节完全一致。只再组装shim放入新只读DTB，不重新编译kernel，不修改initramfs/config/模块ABI或ABL DTB。
- 布局保持Linux起止、copy-entry、runtime-DTB起点不变；DTB前仅允许shim payload size和审计过的runtime-DTB-end指针对变化，Android header仅随新payload更新。真实候选只改变DTB前2个word，旧shim/boot完全复现，Linux字节完全相同。
- 首次 `boot-candidate1` 拒绝LLD已把近距离ADRP/ADD relax为NOP/ADR的指针；保留失败。明确解码两种合法形式并保持旧镜像逐字节复现前提后，`boot-candidate2` 成功。没有据拒绝猜偏移或忽略校验。
- `tools/collect-pm7250b-readtrial.py`：新独立scope/root0400 per-boot permit、root0700目录、boot/run-token/全部文件SHA、PID/start-time与PID1 invocation租约。许可窗口至多300秒、collector租约15秒、开始/运行/结束严格低于40°C，并核实实际40/110 trip；原65°C screen/WLAN限制不变。
- 读前拒绝活动RF/dirty/remoteproc、错误FDT/config/runtime或已consumed。attempt在module load之前durable O_EXCL+fsync；不自动重试load/read或通过reload重采样。模块正常insmod，固定snapshot单次读由独立子进程执行，parent监控温度/租约，所有raw输入先留证据；不注册power_supply、不写充电/ADC/SDAM/PON/RTC。采集时间近期不等于last-ADC转换新鲜，SOC/温度/上限null与uncertainty字段必须保留。
- `tools/picasso-pm7250b-readtrial.service`：手动一次、无安装段、Restart=no、PID1 20秒启动/8秒收尾界限、control-group；ExecStopPost按owner正常卸载。独立watchdog timer30秒后检查，只能在collector group已完全停且原owner/boot/module匹配时正常收尾；live/hung组或错误owner拒绝，不force。底层阻塞I/O无法靠用户态deadline安全中断，因此仍需独立复核。
- 受保护 `runtime-preparation1/` 准备8个普通文件变更：screen仅2个FDT pin、runtime与activation新boot/FDT/SHA绑定、collector/module和3个PID1模板。新trial只允许screen；Wi-Fi/probation/power明确false，不重标旧RF证明/同意，不改profile/credentials/NV。**未安装、未启用、未生成实际新boot的permit**。

### 验证与下一步边界

14项新测试覆盖独立许可/所有pin/有限时间、PID/start/invocation/boot/owner、fast-exit child race、root目录、durable marker、snapshot uncertainty/采集时间、手动PID1界限、两种指针编码及真实shim组装/抽取/复现。最初测试把comment里的“无Install段”文字误判为安装段，保留失败后改为检查真正的段行，没有取消安全断言。最终全套 **622项：603通过、19跳过、零失败/错误**。这不是collector真实I/O、native PID1 watchdog或新boot验收。

受保护证据在 `out/battery-driver/readtrial1/`：`authorization.json`、原/补充前检、最后只读复核、两次boot准备日志、`boot-candidate2/manifest.json`、`runtime-preparation1/manifest.json` 和各测试日志。此前网络、模块构建、WLAN及RMTFS退出失败记录均保留。

**启动前仍需**现场协调、fresh资产/owner/温度/boot分区只读校验、原文件/xattrs归档和事务安装、正常停RF/屏幕与独立closed checkpoint/descriptor验证，不删除dirty或reset-failed；确认唯一Fastboot设备/产品/解锁/尺寸，只临时boot。新boot再验证FDT/config/runtime、screen65和CPU40/110，发独立短期permit，手动读一次、独立检查卸载/cleanup并归档。用户不在设备旁或任何前提失败则停在当前已知工作状态，不盲目重发reboot/boot/read。真正SOC/profile/NTC/FIFO和全部充电路径75%停止/恢复仍是后续工作。

## English

### New authorization and actual state

The user explicitly approved a “guarded reboot and PM7250B identity/read-only diagnostic trial”: bounded identity/fixed diagnostic reading,not permanent flashing,charger/watchdog register changes,rawNV/calibration,PON/RTC power-reason sampling or repeated one-shot operations. Keep the [DTB candidates](BATTERY-OBSERVER-DTB.md) page's former unauthorized preparation snapshot.

This phase actually performs **native read-only preflight and offline temporary-image/collector/runtime preparation**,not the trial. Same original boot,screen/WLAN PIDs,all93 assets and manifest/activation,with original live dirty intact. Both features and actualthermal-policy service active/NRestarts0. Eightpassive40°C/critical110°C sets retained; preflight peak37.1°C,last read-only sample37.8°C. No new battery module/provider,collector not installed. **NativeSOC/reliable speed/75%cap remain unavailable.** NoRF/screen stop,reboot,Fastboot,kexec,flash,PMIC diagnostics or rawNV/calibration access.

Initial preflight queried a nonexistentearly-cooling unit name; thatinactive entry is not failed cooling. Preserve it and independently read actual `picasso-thermal-policy.service`:active/exited/success,NRestarts0; actualtrip values remained40/110.

### Why physical temporaryFastboot entry is needed

Running kernel supportsKEXEC/OF_OVERLAY,`kexec_load_disabled=0`,but no phonekexec executable and no validated DTB/reserved-memory/driver-shutdown handoff. General reboot consent is not an unvalidatedkexec grant. CurrentSPMI core lacks dynamicOF reconfiguration registration; do not create bareSPMI devices to bypass the boundary.

Choose the previously reviewed stock `fastboot boot` temporary path,no boot-partition writing. OrdinaryLinux reboot starts the installed image,not the newDTB. Operator assistance for physicalstockFastboot is needed,after independentclosedRF/NV and stopped screen. **No immediate-entry request or boot command yet; do not manually reboot with live dirty/owner running.** New image/runtime inherit no oldFDT hardware proof. Safe return to known-working image/runtime must also be confirmed within the specific trial/operator coordination scope.

### Concrete prepared code/artifacts

- `tools/prepare-battery-observer-boot.py`:decode copydown linked pointers from the acceptedAndroidbootv2,extract **actualLinux bytes**,reassemble baseline shim/boot and require byte-for-byte identity first. Reassemble onlyshim for the read-onlyDTB,no kernel recompilation/initramfs/config/moduleABI/ABLDTB change.
- KeepLinux start/end,copy-entry and runtimeDTB start. BeforeDTB,permit onlyshim payload size/auditedruntime-DTB-end pointer changes;Androidheader follows newpayload. Actualcandidate changes only2 pre-DTB words,fully reproducing oldshim/boot with identicalLinux.
- `boot-candidate1` refusedLLD's nearbyADRP/ADD relaxation intoNOP/ADR. Preserve failure;decode both exact legal forms without relaxing byte-identical baseline reproduction. `boot-candidate2` passed,no guessed offsets/ignored checks.
- `tools/collect-pm7250b-readtrial.py`:newindependent scope/root0400 per-boot permit,root0700 dirs,boot/run-token/all-fileSHA,PID/start-time/PID1 invocation lease. Permission at most300s,collector lease15s,start/runtime/end strictlybelow40°C with actual40/110trips;originalscreen/WLAN65°C limits unchanged.
- Reject activeRF/dirty/remoteproc,wrongFDT/config/runtime or consumed permission. DurableO_EXCL/fsync attempt beforemoduleload,no automaticload/read retry or reload-based sampling. Normalinsmod,fixedsnapshot read in a boundedchild,parent monitoring;preserve raw input before interpretation. No power_supply or charger/ADC/SDAM/PON/RTC writes. Recent acquisition is not freshlastADC conversion; preserveSOC/temperature/limit nulls/uncertainty.
- `tools/picasso-pm7250b-readtrial.service`:manualone-shot,no install section,Restart=no,PID1 20s startup/8s cleanup bounds,control-group,owned normalunload inExecStopPost. Independent30s watchdogtimer cleans onlyaftercollector group fully stops with matchingowner/boot/module;rejectlive/hung group/wrongowner,noforce. Userspace deadlines cannot safely interrupt blocked kernelI/O; independent verification remains necessary.
- Protected `runtime-preparation1/` prepares8 ordinaryfile changes:only2screenFDT pins,newboot/FDT/SHA runtime/activation,collector/module/3PID1templates. Screenonly trial activation;Wi-Fi/probation/power false,no relabelledRF proof/consent,profile/credential/NV change. **Not installed/enabled,no actualnew-boot permit issued**.

### Validation and next boundaries

14 new tests cover independent permission/allpins/boundedtime,PID/start/invocation/boot/owner,fast-exit child race,rootdirectory,durablemarker,snapshotuncertainty/acquisition time,manualPID1bounds,bothpointer encodings and actualshim assembly/extraction/reproduction. Initialtest misread comment text describing noInstallsection as a section;preservefailure and inspect actualsection lines without removing assertion. Final **622 tests:603 passed,19 skipped,no failures/errors**. Not realcollectorI/O/nativePID1watchdog/newboot acceptance.

Protected `out/battery-driver/readtrial1/`: `authorization.json`,initial/supplementarypreflight,lastread-only check,two bootpreparation logs,`boot-candidate2/manifest.json`,`runtime-preparation1/manifest.json`,tests. Preserve earliernetwork/module/WLAN/RMTFS-exit failures.

**Beforeboot**:operator coordination,freshasset/owner/temperature/boot-partition read-only checks,originalfile/xattr archives and transactional staging,normalRF/screen stop and independentclosedcheckpoint/descriptors;no dirtydeletion/reset-failed. Verifyuniquefastbootdevice/product/unlocked/size,temporarybootonly. Newboot verifiesFDT/config/runtime,screen65/CPU40/110;issue independentshortpermit,manuallyreadonce,independentlyverifyunload/cleanup/archive. Absentoperator or failedprerequisite means retainknown-workingstate,not blindreboot/boot/read replay. RealSOC/profile/NTC/FIFO and all-path75%stop/resume remain futurework.

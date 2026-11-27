# 普通NV副本恢复完成；WLAN恢复 / OrdinaryNV recovery completed; WLAN restored

> 2026-11-07 阶段快照，非电池/PMIC功能验收。路径相对仓库根目录；私有标识、摘要、原NV副本/metadata留在手机受保护归档，host仅保留受保护 `out/` 核验记录。 / Stage snapshot2026-11-07,notbattery/PMIC acceptance. Paths are root-relative;privateidentifiers/digests/NVcopybytes/metadata remain inprotectedphonearchives,hostverificationrecords underprotected `out/`.

## 中文

承接[按键后恢复与NV阻断](BATTERY-READTRIAL-UNCLEAN-RETURN.md)。用户对“保存被中断work/记录、核验已有只读backup、仅恢复普通NV working copies以修复Wi-Fi，无raw分区/flash/PMIC动作”的明确请求回复 `continue`。本轮因此是 **新授权的有限普通文件恢复**，不是重放旧 `out/network-thermal-repair/recover-work.py` 或其授权，也没有附带boot/充电权限。

### 许可与前检

- 新只读前检确认同一个恢复boot、旧dirty-owner/三work/旧checkpoint摘要与上一阶段一致；原93资产/FDT/config、screen owner、RF/DSP/modules/descriptors关闭状态及实际40/110保护核验，样本最高32.7°C。
- 只核验 **手机已有普通read-only backup** 的固定metadata manifest及三个root0400/8MiB/唯一inode常规文件，hash与已归档来源记录逐字节一致。不解析/访问manifest中记录的raw来源设备，不重新读rawNV/校准，不导出NV内容或credentials。
- 在手机root0700新归档中封存新plan和root0400脚本。新PID1 oneshot `TimeoutStartSec=120s` / `TimeoutStopSec=10s` / `Restart=no`；worker受90秒PID/start-time/invocation/boot lease和持续严格<40°C、实际CPU40/110门槛控制，有独占普通恢复lock。中途失败应保留partial intent/dirty，不重试/启动RF。

### 实际事务

1. 保存当前三个普通work、旧dirty/checkpoint及UID/GID/mode/xattrs，fsync且readback/hash核验。归档仍留在手机root0700 `operator-recovery` 目录；旧snapshot/失败journal不删。
2. 只从已核验的普通root0400 backup复制并atomic replace三个普通work，保留原UID/GID/mode/xattrs；每个readback匹配source hash。raw来源/backup文件不写。
3. 在RF/DSP全关闭、所有PID无work/RMTFS fd、旧owner确属于另一boot的条件下，提交与这些backup/restored work匹配的普通checkpoint并readback。
4. **只有work/checkpoint完整匹配后**将原旧dead-owner dirty原子移入本轮归档。不是删除live dirty，也不是给post-crash work新盖clean checkpoint。原dirty原文同时保留在before副本和retired记录。
5. 原backup三文件及manifest再次hash核验不变；PID1 worker成功退出，峰值34.4°C；未启动RF，无rawNV、PMIC、reboot、flash、credentials动作。

### 独立恢复验收和一次原WLAN启动

另一个原生进程不依赖worker的cleanup结论，重新检查：原93资产/FDT/config、旧work/dirty/checkpoint归档、restored work/source backup/current checkpoint全匹配、原metadata/xattrs、backup0400、RF/DSP/modules offline、无work/RMTFS fd、CPU实际40/110以及screen原PID active/NRestarts0；原WLAN **仍failed/PID0/NRestarts0** 状态保留，样本最高33.7°C。

独立闭合通过后再持久记录新单次start intent，**正常启动原同profile `picasso-wifi-autoconnect-cn-7.3.1.service` 一次**，保留此前failed状态及journal，不执行reset-failed、裸insmod或blind retry。原consent/credentials/regulatory/MAC/NV/PID leases/watchdogs、gateway keepalive、65°C软件保护均来自未改的原93资产；不重新标记旧RF证明。

随后独立live前检确认同一个boot、原runtime/activation/全部93资产、screen仍原PID、screen/WLAN active且NRestarts0、live dirty只属于新的当前WLAN session，CPU40/110及65°C代码完整。样本最高36.1°C。**严格WLAN SSH及真实IPv4/IPv6 HTTPS TLS均通过**。此时work已由live RF owner持有，因此没有再把live work与closed checkpoint比较。

### 当前状态与边界

- Fedora45、screen和WLAN已经恢复，本轮没有额外重启/关机、没有更换runtime或原screen owner。旧work/dirty/失败保留而不是抹去；恢复原backup会放弃被中断work中未验证的变化，但这些字节已受保护归档。
- 本轮不证明新耐久或解决RMTFS退出lease、历史regulatory/key-removal/AP断开问题。
- 电池试验仍没有candidate PM7250B parentboot、diagnostic permit/module/读取、可靠SOC/速度或75%上限。未发送额外已许可的干净shutdown；**不在普通NV恢复完成后自动关机/继续PMIC试验**，还须现场重新协调，先由软件完成干净shutdown再确认off，用户不能提前按reset组合键。
- 这是native普通文件恢复与通信验收；未新跑host完整suite，不把先前622/603/19测试快照描述成新测量/电池验收。

### 证据

受保护 `out/battery-driver/readtrial1/nv-recovery1/`：fresh `preflight.json`/stderr、`plan.json`、`recover-once.py`/`stage-program.py`、`staged.json`、`host-recovery-intent.json`、`recovery-result.json`/stderr、`independent-closed.json`/stderr、`wifi-start-result.json`/stderr、`live-verified.json`/stderr、`WLAN-SSH-TLS.json`/stderr。手机新private archive保存plan/code/intent、before字节与metadata、每个restored记录、旧dirty-retired、result、independent proof、single-start intent/result。私有字节与标识不可公开或按历史脚本重放。

## English

Follows [post-key return/NV hold](BATTERY-READTRIAL-UNCLEAN-RETURN.md). User `continue` answeredtheexplicitrequest topreserveinterruptedwork/records,verifyexistingreadonlybackups,restoreonlyordinaryNVworkingcopiesforWi-Fi,no rawpartition/flash/PMIC action. This is **freshboundedordinary-file recoveryauthority**,notreplayofhistorical `out/network-thermal-repair/recover-work.py`/permission,noboot/chargingauthorityadded.

### Permission and preflight

- Freshreadonlychecks confirmsamerecoveryboot/old dirty-owner/threework/checkpointhashes unchangedfromprecedinginspection,original93assets/FDT/config,screenowner,closedRF/DSP/modules/descriptors,actual40/110,samplepeak32.7°C.
- Verify only **existingordinaryreadonlyphonebackups**:fixedmetadatamanifest/three root0400/8MiB/uniqueinode regularfiles,hashesbyte-match archivedprovenance. Neveropenrawsourcedevicesnamedinmanifest,nofreshrawNV/calibrationread/NVcontent-credentialexport.
- Sealnewplan/root0400codeinnewroot0700phonearchive. FreshPID1oneshot `TimeoutStartSec=120s` / `TimeoutStopSec=10s` / `Restart=no`;worker90sPID/start/invocation/bootlease,continuousstrict<40°C/actual40-110 andexclusiverecoverylock. Partialfailure retainsintent/dirty,no retry/RFstart.

### Actual transaction

1. Preserve threecurrentordinarywork/old dirty-checkpoint/UID-GID-mode-xattrs,fsync/readback-hash checks. Bytesstayphone-root0700 `operator-recovery`;old snapshots/failurejournalsretained.
2. Copyonlyverifiedordinaryroot0400backups,atomicreplace3ordinarywork,preserveoriginalUID/GID/mode/xattrs,eachreadbackmatchessource.Rawsource/backupfilesneverwritten.
3. WithclosedRF/DSP,nowork-RMTFSfd acrossPIDs,oldownerfromdifferentboot,commitordinarycheckpointmatchingrestoredbackupbytes/readback.
4. **Onlyaftercompletework/checkpointmatching**,atomicallymoveolddead-ownerdirtytonewarchive.Notlivedirtydeletion/post-crashhashcleanadoption. Originaldirtyretainedbothbeforecopy/retiredrecord.
5. Reverify3backupfiles/manifestunchanged,PID1workersuccess,peak34.4°C;RFnotstarted,no rawNV/PMIC/reboot/flash/credentialaction.

### Independent acceptance and one originalWLAN start

Separate nativeprocess independentlyrechecksoriginal93assets/FDT/config,oldwork-dirty-checkpointarchives,restoredwork/sourcebackup/currentcheckpointmatching,originalmetadata/xattrs,backup0400,RF/DSP/modulesoffline,no work-RMTFSfd,actualCPU40/110 andoriginalscreenPIDactive/NRestarts0. OriginalWLAN **stillfailed/PID0/NRestarts0**,priorfailurepreserved;samplepeak33.7°C.

Afterindependentclosure,durablesingle-startintent,**one normalstartoforiginalsame-profile `picasso-wifi-autoconnect-cn-7.3.1.service`**. Retainpriorfailedstate/journal,no reset-failed/bareinsmod/blindretry. Originalconsent/credentials/regulatory/MAC/NV/PIDleases/watchdogs/gatewaykeepalive/65°Cguardscome fromunchanged93assets,no oldRFproofrelabelling.

Separate livepreflight thenconfirmssameboot/originalruntime-activation/93assets,screenoriginalPID,screen-WLANactive/NRestarts0,currentlive dirty ownedonlybynewWLANsession,intactCPU40/110/65°Ccode,peak36.1°C. **StrictWLAN SSH and realIPv4/IPv6 HTTPS TLS pass**. Workisnowlive-owner-held;no subsequentlivework/closedcheckpointcomparison.

### Current status and boundaries

- Fedora45/screen/WLANrestored,nofurtherreboot/shutdown/runtime replacement/screenownerchange. Retainoldwork/dirty/failures,noterasehistory. Restoringoriginalbackupsdiscardsunverifiedinterrupted-workchangesfromactivecopies,butpreservesthosebytesinprotectedarchive.
- No newenduranceproof orfixforRMTFSexitlease/historicalregulatory/key-removal/AP-disconnectdefects.
- Stillno candidatePM7250Bparentboot/diagnosticpermit-module-read/reliableSOC-speed/75%cap. Additionalauthorizedcleanshutdownnotsent;**no automaticshutdown/PMICtrialcontinuationfollowingNVrecovery**. Re-coordinateoperator:softwarecleanshutdownfirst/confirmedoffbeforephysicalkeys,noprematureresetcombination.
- Nativeordinary-file/communicationacceptanceonly,no newfullhostsuite;previous622/603/19remainspriorhostsnapshot,notnewbatteryacceptance.

### Evidence

Protected `out/battery-driver/readtrial1/nv-recovery1/`:fresh `preflight.json`/stderr,`plan.json`,`recover-once.py`/`stage-program.py`,`staged.json`,`host-recovery-intent.json`,`recovery-result.json`/stderr,`independent-closed.json`/stderr,`wifi-start-result.json`/stderr,`live-verified.json`/stderr,`WLAN-SSH-TLS.json`/stderr. Newprivatephonearchive retainsplan/code/intent,beforebytes/metadata,per-restoredrecords,old dirty-retired,result,independentproof,single-startintent/result.Privatebytes/identifiers arenotpublicorreplayinstructions.

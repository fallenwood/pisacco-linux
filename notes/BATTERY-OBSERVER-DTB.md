# 电池观察DTB候选 / Battery-observer DTB candidates

> 2026-11-07 后续离线开发快照。路径相对于仓库根目录；受保护DTB、旧runtime和模块摘要留在 `out/`。不是手机部署、重启或采样许可。 / Follow-up offline development snapshot dated2026-11-07. Paths are root-relative; protected DTBs,old runtime/module digests remain in `out/`. Not phone deployment,reboot or sampling permission.

> 后续 / Follow-up：用户已批准有界只读boot trial，完成原生只读前检和临时镜像/collector准备，但未启动，等现场Fastboot协调；见[只读试验准备](BATTERY-READTRIAL.md)。本页仍保留此前未授权阶段快照。 / A later explicit boundedread-only boot-trial grant led to native read-only preflight and temporaryimage/collector preparation,not booted,pending physicalFastboot coordination. See [trial preparation](BATTERY-READTRIAL.md). Earlier unauthorized snapshot below is preserved.

## 中文

### 本轮推进

[QG/SMB5只读模块](BATTERY-QG-SMB5.md)需要PM7250B父设备才能绑定，活动树没有该父设备。本轮增加 `dts/sm7250-xiaomi-picasso-battery-observe.dtso` 和 `tools/prepare-battery-observer-dtb.py`，在**既有已接受的DTB离线副本**上用真实host `dtc` / `fdtoverlay` 产生两份候选，不重新生成整棵基线树。

| 候选 | 新节点状态 | 如被独立批准并启动，会有什么行为 |
|---|---|---|
| `inert` | PM7250B父和observer子都disabled | 新节点不probe、不读PMIC；但DTB摘要已变化，旧启动/runtime许可仍不适用。 |
| `identity-bound` | 两节点okay | `pmic-spmi`可能自动读取SID2 PMIC身份/revision并缓存；若匹配模块已另行安装，它可绑定。observer默认拒绝诊断读数；不能称为无PMIC访问的启动。 |

**两份都是未部署候选，不是可直接启动的完整boot/runtime包。没有可信SOC、充电速度或75%控制新增。** 没有联系手机、安装模块、改活动DT、重启/刷写、采样PMIC/PON/RTC或访问NV；正在运行的WLAN/屏幕及其权限未改变。

### 严格保留与拒绝条件

- 输入必须是仓库受保护 `out/` 下的精确单个有界FDT-v17，且匹配旧runtime manifest中的 `7.3.1-picasso-wifi2` 和DTB摘要。绑定已构建observer receipt、模块字节、实际源文件/构建工具，不把声明当硬件证据。
- 必须是Picasso、唯一且可用的既有SPMI arbiter、原来的2地址/0大小cells；缺失、disabled祖先、不同board/kernel/hash/cells、已有SID2或SID3（即便disabled）都拒绝。绝不通过启用已有父节点连带启动未知ADC/PON/charger子节点。
- 新增仅SID2 PM7250B父和 `observer@4800`，属性值完整白名单验证。不加SID3、ADC、PON、RTC、GPIO、Type-C、regulator、IRQ或charger节点。公开基址和SID来自固定参考；运行时仍须缓存PM7250B subtype与QG type/gain匹配，不能据DT命名猜硬件。
- 应用后每个旧节点、旧属性原始字节和旧节点相对顺序不变；FDT版本/兼容版本、boot CPU以及reservation map不变。新增/删除/改旧节点、插入任何额外子节点或属性、reservation/header变化均拒绝。
- 输入保留内存/显示/USB/RF/PMIC/热树；**没有把运行时40°C被动门槛写成新的DT值**。当前离线基线CPU passive trip为90°C，现有early-cooling服务将实际运行时门槛降到40°C，critical仍110°C。本工具保持它们原状、不重写服务，不把DT90°C误称实际运行门槛。65°C WLAN/屏幕软件保护也未调整。
- 用既有内核ABI构建中的host `dtc` / `fdtoverlay`，记录工具/源码与输出摘要。新输出目录exclusive且0700，失败/旧候选不覆盖；DTB可能含私人boot/设备数据，不公开内容或摘要。

### 7.3.1 PMIC后端审计的新发现

真实 `src/linux-7.3.1/drivers/mfd/qcom-spmi-pmic.c` 的match table**没有专用 `qcom,pm7250b` 项**；兼容列表通过 `qcom,spmi-pmic` fallback匹配，配置为单USID。因此仅实例化SID2，不能据上游其他树假定SID3会自动共享revision。本轮不改kernel driver、不构建新kernel。

该parent probe读取PMIC TYPE/SUBTYPE/revision后创建子设备；不是PON power-reason采样，但仍是**新的PMIC硬件访问**。observer只用已有parent的缓存身份，另行采样许可默认false。新候选启动所需身份读取权限与旧已消耗PON一次读取互不替代；不得借此重复PON/RTC读取。

### 验证与仍然阻塞的硬件步骤

- 首次 `dtb-candidates1` 两份均通过，`dtc` / `fdtoverlay` 日志零警告；加入旧节点顺序检查后，最终 `dtb-candidates2-final` 再次通过。两份只增加2节点，所有旧属性/header/reservations不变。
- 14项新测试：真实libfdt overlay保留旧属性和reservation、两种状态、改旧节点/顺序/温度/PON拒绝、额外功能子节点/IRQ拒绝、board/hash/kernel/cells/disabled祖先、SID2/3冲突、FDT串接/重叠、模块receipt/摘要、独占输出及不签发许可。full-preparer测试使用**合成**receipt/module fixture，不是硬件/真实模块ABI证据；实际构建证据仍见前一页。
- 全套608项：**589通过、19跳过、无失败/错误**，旧策略/observer核心测试保留。没有新手机状态复核或新硬件验收。
- 证据：受保护 `out/battery-driver/dtb-candidates1/`、`dtb-candidates2-final/manifest.json`、`dtb-tests-initial.log`、`full-tests-dtb-candidates.log`。旧模块构建失败、网络失败、无provider检查与原WLAN故障记录不变。

**任何设备使用前**：独立明确授权有界身份/只读诊断boot trial（涉及重启，但不准充电写入/PON/RTC/NV）；审核boot/root/rollback方案；准备新FDT绑定runtime、activation、probation及相应同意。旧screen/WLAN/FDT/probation证明不能复制继承，不能放宽SSH主机密钥校验或绕过RF/NV owner；授权重启前须闭合RF/NV，不能删除live dirty状态。

还需要PID1独立deadline/lease/watchdog/收尾与原40/110/65°C保护、跨reload的一次attempt持久记录和独立复核。这些**未由本工具实现**，没有生成systemd/boot/同意文件。取得hardware telemetry后仍要实际pack/profile/NTC、可信QG SOC/FIFO、所有充电路径停止/恢复/失效保护验证才能实施75%；nominal读数/相同快照不是充电许可。

## English

### Advancement this phase

The [read-onlyQG/SMB5 module](BATTERY-QG-SMB5.md) needs aPM7250B parent absent from the active tree. Add `dts/sm7250-xiaomi-picasso-battery-observe.dtso` and `tools/prepare-battery-observer-dtb.py`,using real host `dtc` / `fdtoverlay` on an **existing accepted offline DTB copy**,not regenerating the whole baseline.

| Candidate | New-node status | Behavior only if separately authorized and booted |
|---|---|---|
| `inert` | PM7250B parent and observer disabled | No new-node probe/PMIC reads; DTB digest still changes and old boot/runtime authorization is inapplicable. |
| `identity-bound` | Both okay | `pmic-spmi` may automatically read/cache SID2 PMIC identity/revision. A separately installed matching observer may bind,but defaults to denied diagnostic reads. This is not a no-PMIC-access boot. |

**Both are undeployed candidates,not ready-to-boot complete boot/runtime bundles. No new trustworthySOC,speed or75%control.** No phone contact,module installation,activeDT change,reboot/flash,PMIC/PON/RTC sampling or NV access; liveWLAN/screen and permissions unchanged by this phase.

### Strict preservation and refusal conditions

- Require protected repository `out/` inputs,an exact single boundedFDT-v17,and matching archived runtime `7.3.1-picasso-wifi2`/DTB digest. Bind existing observer receipt,module bytes,actual source/build tool; declarations are not hardware proof.
- RequirePicasso,the unique available existingSPMI arbiter and original2-address/0-size cells. Reject missing/disabled ancestors,different board/kernel/hash/cells,or any existingSID2/3 even disabled. Never enable an old parent and implicitly activate unknown ADC/PON/charger children.
- Add only SID2 PM7250B parent and `observer@4800`,with full property-value allowlist. NoSID3/ADC/PON/RTC/GPIO/Type-C/regulator/IRQ/charger nodes. Public base/SID come from pinned references; runtime still requires cachedPM7250B subtype and QGtype/gain,not a guessed DT identity.
- Preserve every old node,raw property byte and old-node relative order; preserveFDT version/compatible-version,bootCPU and reservation map. Reject edits/removals/extra children/properties or header/reservation changes.
- Preserve memory/display/USB/RF/PMIC/thermal tree. **Do not encode runtime40°C as a newDT value.** This offline baselineCPU passive trip is90°C; existing early-cooling sets actual runtime40°C,critical remains110°C. Keep those intact,no service rewrite or misrepresentation ofDT90°C as runtime threshold. WLAN/screen65°C software protections unchanged.
- Use existingABI-build host `dtc` / `fdtoverlay`; record tool/source/output digests. Exclusive0700 output,never overwrite old/failing candidates. DTBs may contain private boot/device data; do not publish contents/digests.

### New7.3.1 PMIC backend audit finding

Actual `src/linux-7.3.1/drivers/mfd/qcom-spmi-pmic.c` match table **lacks a dedicated `qcom,pm7250b` entry**. The compatible list binds through the single-USID `qcom,spmi-pmic` fallback. Instantiate onlySID2; other upstream trees do not establish automatic SID3 shared revision. No kernel-driver modification/new kernel build here.

Parent probe readsPMIC TYPE/SUBTYPE/revision before creating children. Not PON power-reason sampling,but still **new PMIC hardware access**. Observer uses parent cached identity and defaults to denied separate diagnostic reads. Candidate-boot identity permission does not replace/reuse consumed PON permission or authorizePON/RTC reads.

### Validation and remaining hardware blockers

- Both `dtb-candidates1` variants passed,zero `dtc` / `fdtoverlay` warnings. After adding old-node order checks,final `dtb-candidates2-final` passed again. Exactly2 added nodes,all old properties/header/reservations preserved.
-14 new tests cover real libfdt preservation/reservations,two states,old-node/order/temperature/PON edits,extra functional children/IRQ,board/hash/kernel/cells/disabled ancestors,SID2/3 conflicts,concatenated/overlappingFDT,receipt/digests,exclusive output and no issued consent. Full-preparer test uses **synthetic** module/receipt fixtures,not hardware/real-moduleABI evidence; actual build evidence remains on the preceding page.
- Full608-test suite: **589 passed,19 skipped,no failures/errors**. Existing policy/observer core tests retained. No new phone-state check or hardware acceptance.
- Protected evidence: `out/battery-driver/dtb-candidates1/`,`dtb-candidates2-final/manifest.json`,`dtb-tests-initial.log`,`full-tests-dtb-candidates.log`. Earlier module/network failures,missing-provider checks and WLAN failures unchanged.

**Before any device use**: separately explicit bounded identity/read-only diagnostic boot-trial authorization,reboot involved but no charger writes/PON/RTC/NV; reviewed boot/root/rollback plan; newFDT-bound runtime,activation,probation and relevant consent. Never copy oldscreen/WLAN/FDT/probation proof or weakenSSH verification/bypassRF/NV owner. Close RF/NV before any authorized reboot; never delete live dirty state.

IndependentPID1 deadline/lease/watchdog/cleanup,original40/110/65°C protections,durable cross-reload one-attempt recording and independent verification remain required. **This preparer does not implement them**,nor emit systemd/boot/consent files. Even after hardware telemetry,actualpack/profile/NTC,trustedQG SOC/FIFO and all-path stop/resume/failure qualification are necessary for75%. Nominal values/identical copies are not charging permission.

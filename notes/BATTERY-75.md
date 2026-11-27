# 电池状态与75%上限：离线驱动和硬件缺口 / Battery status and75% limit: offline driver and hardware gaps

> 2026-11-07 开发快照，非当前电量、充电安全验收或部署/重启许可。代码与 `out/` 路径相对于仓库根目录；原始设备标识、配置/模块摘要和本地路径只保存在受保护产物。 / Development snapshot dated2026-11-07, not current charge level, charging-safety acceptance or permission to deploy/reboot. Code and `out/` paths are repository-root-relative; raw device identifiers, config/module digests and local paths remain protected.

> 后续 / Follow-up：[QG/SMB5只读硬件观察](BATTERY-QG-SMB5.md)已增加可构建的PM7250B寄存器路径及采集核心测试，但未加载、无可信SOC/75%控制；SMB5 recharge阈值不是上限。下面保留最初facade阶段的构建和测试记录。 / [Read-onlyQG/SMB5 observation](BATTERY-QG-SMB5.md) adds a buildablePM7250B register path/capture-core tests,not loaded and not calibratedSOC/75%control. SMB5 recharge threshold is not a ceiling. Initial facade-phase build/test records below remain historical.

## 中文

### 当前能做什么、不能做什么

用户要求真实电池状态/剩余电量/充电速度，并把最大充电限制到75%，随后要求继续开发。本轮完成了**电池展示与自主充电上限后端的策略层**，不是完整 QG/SMB5 硬件移植。

| 能力 | 状态 | 边界 |
|---|---|---|
| 内核电池属性和75%策略 | 离线实现/构建 | 依赖真实、已校准的 gauge 和经过验证的自主 charger backend；未安装或加载。 |
| 电量、状态、电压、电流、温度、功率、可选容量/循环/时间 | 工具和接口实现 | 从 Linux `power_supply` 读取，缺失/错误返回unknown；没有合成电量。 |
| 当前手机的 Linux 电池遥测 | 不可用 | 只读检查无 `power_supply`、无 IIO provider，活动 DT 无 PM7250B 电池节点。 |
| 当前手机的75%实际充电上限 | **未生效、未验收** | 无可用 QG/SMB5 backend；不能通过写一个75文件冒充硬件限制。 |
| QG/SMB5/并联充电路径、电池profile和硬件验证 | 未实现/未验收 | 本模块不替代这些驱动，不改变固件或校准。 |

原来的 `kernel/battery/Makefile` 仅指向并不存在的 `picasso-qg-readonly.c`，不代表曾有可用 gauge。本轮把目标改为实际的策略模块，保留这一历史限制。

### 为什么不直接读取“电量寄存器”

公开参考为 [MiCode picasso-q-oss](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/tree/236f9eb092623c2bc69fa2e88eb647ad30562049)，固定公开提交 `236f9eb092623c2bc69fa2e88eb647ad30562049`。参考 `arch/arm64/boot/dts/qcom/pm7250b.dtsi` 和 `drivers/power/supply/qcom/{qg-reg.h,qg-util.c,qpnp-qg.c,qg-soc.c}`。

该实现的 `QG_SOC_MONOTONIC_REG` 由软件写入，capacity取决于已加载profile、软件SOC及userspace更新；旧寄存器值不能证明本次 Linux 的实时电量。电流路径还使用 hold/release 写入来锁存读数；vendor状态读取helper会额外写入以清除sticky状态。不能用陈旧SOC、默认50%、默认电压、VPH或简单电压百分比代替经过校准的 gauge。因此本轮只读取现有sysfs/DT/config元数据，**没有读取或写入原始 QG/SMB5/ADC/PMIC寄存器**。

### 实际内核代码

- `kernel/battery/picasso-battery75.c`：独立GPL策略模块，限定 Picasso 与 `7.3.1-picasso-wifi2`。不自动创建设备、不探测裸SPMI、不改默认DT或内核配置。
- 只有明确的 `xiaomi,picasso-battery75` 设备节点、已校准gauge/自主charger声明、`gauge-supply` / `charger-supply` 引用和显式电流极性时才尝试probe。供应者必须已绑定，device links保护解绑顺序。这些声明只是部署前提，**不是硬件验证证据**。
- gauge必须真实提供presence、0–100%capacity、电池电压、电流和温度。失败不发布假电池。可选属性unsupported返回无数据；标准电流归一化为充电正、放电负，符号不默认猜测。
- `battery75-policy.h` 在已验证的自主后端上只降低 `charge_control_end_threshold` 到 `min(existing,75)`，最多一次写入并读回。保留更低既有上限；拒绝语义不明确的0、异常百分比、失败写入或读回未确认。失败/卸载不恢复到100%，无重复写入或轮询启停充电fallback。
- facade的上限属性只读；每次向后端读真实上限。如果后端丢失上限，不把缓存75显示成仍有效。facade不直接改动USB输入供电、charger enable、FCC/FV、JEITA、热保护、快速充电或并联pump寄存器；后端必须自身正确处理所有充电路径的上限。
- 标准 `picasso-battery` 属性提供状态、health、presence、技术、电量、电压、电流、净电池功率、温度以及后端支持的charge/cycle/time字段。净功率由电池电压/电流计算，不是USB/墙端功率；分次取样不是原子电气测量。范围检查不是电气安全认证。

**这不是对当前手机的完整实现。** 完成实际75%限制还需真实QG估算/校准与电池温度、SMB5及所有并联路径、标准自主threshold语义和读回、启动前充电抑制与限制初始化顺序，以及实际停止/恢复、电源切换、挂起/重启等验收。绑定后端的主保护/温度/电压限制不能被绕过；不能把充电权限扩大为启动默认禁用的PMIC功能。现有内核没有这些接口，模块没有可probe节点。

### 只读状态工具

仓库中可执行：

```sh
python3 tools/battery-status.py
python3 tools/battery-status.py --json
python3 tools/battery-status.py --watch 5
```

这些是只读代码命令，不是手机部署步骤。工具只选择battery类型，优先 `picasso-battery`；多电池需 `--supply` 明确选择。无provider单次执行返回2、值为unknown/null，不称成功硬件测试。手机上通过已有严格USB SSH以stdin执行代码，实际返回无provider，未安装脚本/模块或修改充电。

输出剩余百分比、mA、W、V、°C、后端上限、原始可选字段、符号/状态矛盾和达到/超过上限仍显示充电的警告。缺失/错误属性为unknown，电压不推算SOC。正电流且Charging才显示充电速度。若完整容量、电量和真实上限可用，可给**恒定当前净电流假设**下到上限的粗略时间；不是充电保证、CV阶段预测或后端原生time-to-full替代。已超过上限不隐藏真实电量，也不强制放电。

### 离线构建与验证记录

`tools/build-battery75.py` 要求完整真实 `7.3.1-picasso-wifi2` ABI参考、原配置仅允许工具链元数据差异、clang22.1.8、固定源码archive/patch receipt及新的 `out/` 目录。只构建外部电池模块；拒绝忽略modpost或伪造export表，验证vermagic、真实built-in exports与不含原始PMIC/文件/IRQ/重启导入。参考 `.config` / exports /生成头保持不变。

示例使用已存在的普通ABI构建目录：

```sh
python3 tools/build-battery75.py \
  --kbuild out/pon-731/build/kbuild \
  --reference-config out/pon-731/build-accepted/reference.config \
  --output out/battery-driver/new-offline-build
```

须先提供相同clang22.1.8/LLVM工具及共享库环境。`out/pon-731/` 在此仅是已有完整ABI参考的目录名，**不会构建/加载PON模块或重新使用已消耗的PON权限**。输出必须新建，不能覆盖旧失败或验收产物；不能把示例作为安装/加载指令。

实际 `build3` 成功；补充供应者尚未绑定时的正确deferred-probe行为后，最终 `build4-final` 再次成功，vermagic为 `7.3.1-picasso-wifi2 SMP preempt mod_unload aarch64`，真实exports匹配且ABI参考不变。初次build1被内核 `current` 宏及7.3.1 `fwnode` API拒绝；build2因匹配LLD共享库路径缺失失败；均保留日志，修正源码/构建环境后build3正常通过，无硬件动作。

22项新测试通过：用host C编译**实际内核策略header**，注入读取/写入/读回失败、边界值、较低上限和禁止恢复100%，并检查状态工具缺失/无效数据、单位/符号、净功率、多电池选择、路径拒绝和只读。初次全套579项为558通过/21跳过；最终在相同LLVM工具可用环境中 **579项：560通过、19跳过、零失败/错误**，两项此前因缺少LLVM而跳过的shim测试也实际执行通过。没有KUnit/真实charger或supplier解绑验收；header测试不是完整硬件驱动测试。

### 证据与授权边界

`out/battery-driver/` 受保护/忽略，保留原生元数据、只读工具结果、固定公开参考、构建1/2失败、构建3、最终构建4/receipt和测试。最初递归GitHub tree请求超时留下不完整JSON；另一个设备DT目录返回404；不当作完整源或正确设备接线。后续目录/原始参考取自同一公开提交。

没有安装模块、改DT/boot/kernel配置、加载ADC/gauge/charger、改变充电/供电、重启/刷写、PON/RTC/PMIC操作或NV访问。之前WLAN修改、故障记录、热/监管/MAC/NV/lease/watchdog保护保持；最终只读复核仍为同一启动，电池模块未加载/provider缺席，原WLAN和屏幕owner仍active且未重启；手机未因本轮改变。下一阶段硬件移植/部署须独立明确范围，并不能把当前CPU65°C软件门槛当作电池充电温度许可。

## English

### What is implemented and what is not

The user requested real battery status/remaining charge/charging speed and a maximum75% charge, then asked to continue. This phase implements a **battery facade and policy over an autonomous charger backend**, not the complete QG/SMB5 hardware port.

| Capability | Status | Boundary |
|---|---|---|
| Kernel battery properties and75% policy | Implemented/built offline | Requires a real calibrated gauge and validated autonomous charger backend; not installed/loaded. |
| Charge, status, voltage/current/temperature/power, optional capacity/cycles/time | Tool/interface implemented | Read Linux `power_supply`; unknown on missing/error; no synthetic SOC. |
| Current phone's Linux battery telemetry | Unavailable | Read-only inspection found no `power_supply`, no IIO provider and no PM7250B battery nodes in active DT. |
| Current phone's actual75% cap | **Not active/not accepted** | No usable QG/SMB5 backend; writing a75 file would not prove hardware limiting. |
| QG/SMB5/parallel paths, battery profile and hardware qualification | Unimplemented/unverified | This module does not replace those drivers or change firmware/calibration. |

The old `kernel/battery/Makefile` only named a nonexistent `picasso-qg-readonly.c`; it was not a working gauge. Change its target to the actual policy module while retaining this historical limitation.

### Why not simply read the “SOC register”

Public reference: [MiCode picasso-q-oss](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/tree/236f9eb092623c2bc69fa2e88eb647ad30562049), fixed public commit `236f9eb092623c2bc69fa2e88eb647ad30562049`; `arch/arm64/boot/dts/qcom/pm7250b.dtsi` and `drivers/power/supply/qcom/{qg-reg.h,qg-util.c,qpnp-qg.c,qg-soc.c}`.

This implementation writes `QG_SOC_MONOTONIC_REG` from software. Capacity depends on a loaded profile, software SOC and userspace updates; an old register does not establish live SOC in this Linux boot. Current reading uses hold/release writes for latching; the vendor status-read helper additionally writes to clear sticky status. Stale SOC, default50%, default voltage, VPH or a simple voltage-percentage conversion must not replace a calibrated gauge. Only existing sysfs/DT/config metadata was read here: **no raw QG/SMB5/ADC/PMIC register access**.

### Actual kernel implementation

- `kernel/battery/picasso-battery75.c`: isolatedGPL policy module, restricted to Picasso and `7.3.1-picasso-wifi2`. No automatic device creation/raw SPMI probing/defaultDT or kernel-config change.
- Probe requires an explicit `xiaomi,picasso-battery75` node, calibrated-gauge/autonomous-charger declarations, `gauge-supply` / `charger-supply` references and explicit current polarity. Suppliers must be bound; device links protect unbinding order. Declarations are prerequisites, **not hardware evidence**.
- Gauge must provide presence, real0–100%capacity, battery voltage/current/temperature. Failure never publishes a fake battery. Unsupported optional fields return no data. Normalize positive charging/negative discharging current without guessing polarity.
- `battery75-policy.h` lowers a validated autonomous backend's `charge_control_end_threshold` to `min(existing,75)`, at most one write with readback. Preserve stricter limits; reject ambiguous0/invalid percentages, write failure or unconfirmed readback. Never restore100 on failure/unload, retry writes or use polling enable/disable fallback.
- Facade threshold is read-only and reads the actual backend each time. If lost, do not report cached75 as effective. The facade does not directly reconfigure USB-input supply,charger-enable,FCC/FV,JEITA,thermal,fast-charge or parallel-pump registers; the backend must correctly limit every charging path.
- Standard `picasso-battery` exposes status/health/presence/technology/SOC/voltage/current/net battery power/temperature and supported charge/cycle/time fields. Net power is battery voltage times current, not USB/wall power; separate readings are not an atomic electrical sample. Plausibility checks are not electrical-safety certification.

**This is not a complete implementation for the current phone.** Actual75% enforcement still needs QG estimation/calibration and battery temperature, SMB5 and every parallel path, standard autonomous-threshold semantics/readback, pre-start charge inhibition and initialization ordering, then stop/resume, power-source, suspend/reboot qualification. Backend primary temperature/voltage protections must not be bypassed, nor may charging permission silently enable default-disabled PMIC functions. Current kernel lacks these interfaces and no node can probe this module.

### Read-only status tool

From the repository:

```sh
python3 tools/battery-status.py
python3 tools/battery-status.py --json
python3 tools/battery-status.py --watch 5
```

These are read-only code commands, not phone deployment. Select battery-type supplies only, preferring `picasso-battery`; multiple batteries require explicit `--supply`. A one-shot missing-provider run exits2 with unknown/null, not a successful hardware test. Executing code via stdin over existing strictUSB SSH on the phone returned missing provider, without installing script/module or altering charging.

Report percentage,mA,W,V,°C,backend threshold,optional raw fields,current/status disagreement and charging at/above the reported limit. Missing/bad fields stay unknown; voltage never estimates SOC. Charging speed requires positive current andCharging. With learned full charge,SOC and a real threshold, offer a rough **constant present net-current** time-to-limit estimate, not charging guarantee/CV prediction or a substitute for native time-to-full. Do not hide SOC already above the cap or force discharge.

### Offline build and validation

`tools/build-battery75.py` requires a genuine complete `7.3.1-picasso-wifi2` ABI reference, original config with only toolchain-metadata differences,clang22.1.8,pinned source archive/patch receipt and fresh `out/` directory. Build only the external battery module; reject ignored modpost/fabricated exports, check vermagic,real built-in exports and absence of rawPMIC/file/IRQ/reboot imports. Reference config/exports/generated headers stay unchanged.

Example using the existing ordinary ABI build:

```sh
python3 tools/build-battery75.py \
  --kbuild out/pon-731/build/kbuild \
  --reference-config out/pon-731/build-accepted/reference.config \
  --output out/battery-driver/new-offline-build
```

First supply matchingclang22.1.8/LLVM tools and shared-library environment. `out/pon-731/` here is only the existing complete ABI-reference directory: **no PON build/load or reuse of consumed PON permission**. Output must be exclusive; never overwrite earlier failures/acceptance. This is not installation/loading permission.

Actual `build3` passed. After adding correct deferred-probe handling for not-yet-bound suppliers, final `build4-final` passed again with `7.3.1-picasso-wifi2 SMP preempt mod_unload aarch64`, matching real exports and unchanged ABI reference. Initialbuild1 failed on kernel `current` macro and7.3.1 `fwnode` API;build2 failed on missing matchingLLD shared-library path. Preserve both logs; corrected source/environment built normally with no hardware action.

22 new tests passed: hostC compiles the **actual kernel policy header**, injecting read/write/readback errors,boundaries,stricter limits and forbidden restoration100. Tool tests cover missing/invalid data,units/signs,net power,multiple batteries,path rejection and read-only behavior. Initial full suite:579 tests,558 passed,21 skipped. Final suite with matchingLLVM available: **579 tests,560 passed,19 skipped,no failures/errors**; two shim tests previously skipped for missingLLVM also ran and passed. No KUnit/real charger/supplier-unbinding acceptance; header tests are not complete hardware-driver tests.

### Evidence and authorization boundaries

Protected/ignored `out/battery-driver/` preserves native metadata,read-only tool results,fixed public references,build1/2 failures,build3,finalbuild4/receipt and tests. Initial recursiveGitHub tree request timed out with incompleteJSON; another device-DT directory returned404. Neither is treated as complete source or verified wiring. Later directory/raw references use the same public commit.

No module installation,DT/boot/kernel-config changes,ADC/gauge/charger loading,charging/supply changes,reboot/flashing,PON/RTC/PMIC operations or NV access. Preserve previous WLAN changes/failures and thermal/regulatory/MAC/NV/lease/watchdog protections; final read-only verification found the same boot,no loaded battery module/providers,and original WLAN/screen owners active without restart. No phone modification in this phase. Hardware port/deployment needs separately explicit scope. ExistingCPU65°C policy is not battery charging-temperature permission.

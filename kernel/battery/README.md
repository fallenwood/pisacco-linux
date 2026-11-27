# Picasso battery policy / Picasso 电池策略

A separate Linux battery facade and maximum75% policy for a calibrated gauge and
validated autonomous charger backend. It is built offline, not a QG/SMB5 hardware
port; native battery telemetry and the75% cap are not active. The status tool
reports unknown rather than synthesizing missing measurements.

独立的 Linux 电池展示与最高75%策略，依赖已校准gauge和已验证的自主charger后端。
目前仅离线构建，不是QG/SMB5硬件移植；手机电池遥测与75%上限尚未生效。
状态工具对缺失测量显示unknown，不伪造电量。

An additional inert-by-default PM7250B observer reads only bounded diagnostic
register snapshots. Nominal ADC/state data are not calibratedSOC or charge control.
另有默认不启用的PM7250B观察模块，只读取有界诊断快照；名义ADC/状态不代表校准电量或充电控制。

See / 详见：[battery status and limits / 电池状态与上限](../../notes/BATTERY-75.md),
[hardware observation / 硬件观察](../../notes/BATTERY-QG-SMB5.md),
[DTB candidates / DTB候选](../../notes/BATTERY-OBSERVER-DTB.md),
[trial preparation / 试验准备](../../notes/BATTERY-READTRIAL.md),
[staging / 暂存](../../notes/BATTERY-READTRIAL-STAGED.md),
[normal-boot return, no PMIC capture / 普通引导恢复，无PMIC采样](../../notes/BATTERY-READTRIAL-RETURN.md).

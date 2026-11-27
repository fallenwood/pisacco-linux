# Picasso Linux

[English](README.md) | 简体中文

面向 **Redmi K30 5G（`picasso`，SM7250 / Snapdragon 765G）** 的实验性 Linux
移植项目，基于 Fedora Server 44 aarch64 用户空间开发，采用默认 Linux 7.3.1、
保留用于救援的 Linux 6.18 LTS 与本地硬件适配。

项目包含内核补丁、设备树、救援 initramfs、启动镜像与根文件系统构建工具，
以及受保护的显示、Wi-Fi 和电源实验工具。**不是完整手机系统或稳定成品 ROM**，
不适合日常手机或无人值守服务器用途。

## 功能状态

“已实现”仅表示在笔记记录的范围内实际运行过，不代表完整硬件验收或实时健康状态。
部分实现、未解决和未验证的项目均不算完成。

| 功能 | 状态 | 范围或限制 |
| --- | --- | --- |
| Fedora Server 启动与 systemd | 已实现 | 已验证原生 Fedora 44、45 用户空间与初始化系统。 |
| Fedora 45 升级后的根系统 | 部分实现 | 引导、屏幕及 Wi-Fi 已验证；历史无线稳定性仍未解决。 |
| 持久 XFS 根文件系统 | 已实现 | 已完成安装、正常重启和文件持久化验证。 |
| 默认 Linux 7.3.1 与 6.18 救援 | 已实现 | Fedora 44/45 默认启动已验证；历史 6.18 救援验收不代表兼容 Fedora 45。 |
| Petitboot 多内核菜单 | 部分实现 | 已有独立引导候选；原生菜单未验收、实键未验证，内核交接未实现。 |
| CPU 与 UFS 存储 | 已实现 | CPU 启动、调频与存储访问；不代表完整内存或存储耐久验收。 |
| USB 网络、串口控制台与 SSH | 已实现 | USB NCM/ACM 与 SSH 公钥登录。 |
| 防火墙与 ZRAM | 已实现 | 压缩交换可用；有意开放全部服务端口。 |
| 文字控制台与背光控制 | 已实现 | 使用继承的 framebuffer，提供原生 tty1、空闲关灯与音量上亮屏。 |
| 2.4 GHz Wi-Fi | 部分实现 | WPA2/CCMP、DHCP、DNS 与 HTTPS 已通过；历史掉线仍未解决。 |
| Wi-Fi IPv4/IPv6 双栈 | 已实现 | 原生双栈连通；NV 生命周期保护保留。 |
| 启动时 Wi-Fi 优先连接与回退 | 部分实现 | 固定 CN 优先连接/回退已验证；耐久未验收。 |
| Wi-Fi 掉线自动重连 | 未启用 | 控制器级重连循环仍禁用。 |
| 5 GHz Wi-Fi | 部分实现 | 连接及数据已验证；耐久及 AP 断开根因仍未解决。 |
| Rootless Podman | 部分实现 | 7.3.1 已运行受限容器负载，广泛负载验收仍未完成。 |
| 原生 DSI 显示、GPU 与触摸 | 未实现 | framebuffer 文字控制台不等于完整原生图形栈。 |
| 蓝牙、音频、蜂窝与相机 | 不可用 | 尚未移植，或尚未验证为可用的设备功能。 |
| 电池、充电与电量计 | 不可用 | 遥测与安全充电尚未建立。 |
| 75%充电上限策略 | 部分实现 | 软件接口已存在；硬件集成与手机实际限制尚不可用。 |
| CPU 提前降温 | 部分实现 | 内核被动降频及 Wi-Fi 与更严格频率上限的兼容已实现，未完成耐久验收。 |
| 整机温控安全 | 未验证 | 运行期温度保护和提前降温不代表完整温控或充电安全。 |
| 挂起与恢复 | 未实现 | 背光熄灭不等于整机休眠。 |
| PON 原因诊断 | 部分实现 | 已通过 7.3.1 单次受控原生采样；电源故障根因仍未证实。 |
| 电源键关机 | 部分实现 | 历史输入与关机失败尚未解决，7.3.1 电源服务保持禁用。 |
| 关机后保持断电 | 未解决 | 已出现关机后自行启动。 |
| SELinux 强制执行 | 未启用 | 原生运行时的 SELinux 已禁用。 |
| 长期稳定性 | 未验证 | 尚未完成日常使用、耐久或无人值守运行验收。 |

## 文档

构建、配置、实验步骤、验收证据与历史状态统一收录于
[双语项目笔记](notes/INDEX.md)。已验收的修复及剩余限制见
[版本 45 屏幕自启动恢复](notes/FEDORA-45-SCREEN-AUTOSTART.md)。后续 WLAN SSH 恢复及边界见
[控制器持久修复](notes/WLAN-SSH-PERSISTENT-REPAIR.md)。电池开发及手机限制见
[电池状态与75%策略](notes/BATTERY-75.md)、[QG/SMB5观察](notes/BATTERY-QG-SMB5.md)、[DTB候选](notes/BATTERY-OBSERVER-DTB.md)、[只读试验准备](notes/BATTERY-READTRIAL.md)、[有界引导与恢复](notes/BATTERY-READTRIAL-RETURN.md)、[NV安全暂停](notes/BATTERY-READTRIAL-UNCLEAN-RETURN.md)、[普通文件恢复](notes/BATTERY-READTRIAL-NV-RECOVERY.md)。电源原因诊断范围见
[7.3.1 PON 适配](notes/PON-AUDIT-7.3.1.md)与[单次原生采样](notes/PON-READ-7.3.1.md)。此前修复范围与剩余限制见
[网络恢复与提前降温](notes/NETWORK-THERMAL-REPAIR.md)，当前门槛见后续的
[软件温度策略](notes/THERMAL-LIMIT-65.md)。代码结构见[项目地图](notes/PROJECT-MAP.md)，
已记录的进展与限制见[项目阶段总记录](notes/PROJECT-LOG.md)。
贡献者文档规范见 [AGENTS.md](AGENTS.md)，来源与许可见
[来源记录](notes/SOURCES.md)和 [LICENSE](LICENSE)。

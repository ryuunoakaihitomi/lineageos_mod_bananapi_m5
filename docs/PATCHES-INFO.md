# 补丁说明文档

每个补丁的作用见下表，补丁文件位于 `patches/`。

## 行为变更

| Patch 文件 | 作用 |
|---|---|
| [0001-m5-tf-boot-layout.patch](../patches/0001-m5-tf-boot-layout.patch) | 配置为通过纯 TF 卡启动，调整分区布局，为 GApps 预留必要空间。<br>\* S905X3 BootROM 的 FIP 偏移与 GPT 主表冲突，因此使用 MBR。<br>\* 移除 AVB/cache 分区，系统更新需重新刷写 TF 卡。<br>\* 允许 `SOURCE_DATE_EPOCH` 透传到 Ninja 环境，供无 `.git` 的离线源码包在 Kleaf/Bazel 构建时使用固定快照时间戳。 |
| [0003-uboot-sd-boot.patch](../patches/0003-uboot-sd-boot.patch) | <a id="desc-0003"></a>配置 U-Boot 从 TF 卡启动的流程，实现基于 `boot_ok` 等空文件的启动控制标志。<br>\* 同时关闭 AVB/eMMC 访问，并恢复 recovery 串口输出。<br>\* 由于出现 CRC 错误，在 U-Boot 引导阶段降低 TF 卡时钟频率，以牺牲速度换取稳定性。<br>\* 较新版本的 binutils 会对 acs.elf 产生 RWX 段警告，追加 `--no-fatal-warnings` 以避免链接失败。<br>\* 离线源码包无 `.git` 时优先使用环境变量 `SOURCE_DATE_EPOCH`，避免收集脚本调用 `git log` 失败。 [参考](#0003-uboot-sd-bootpatch) |
| [0004-raw-super-path.patch](../patches/0004-raw-super-path.patch) | <a id="desc-0004"></a>针对没有 by-name 符号链接的更简化 TF 卡分区布局，在 fs_mgr / first-stage init / recovery 的存储挂载层实现原始块设备路径兼容（用于 TF 卡读写适配）。 [参考](#0004-raw-super-pathpatch) |
| [0005-raw-block-labels.patch](../patches/0005-raw-block-labels.patch) | 为简化的 TF 卡分区布局补充 SELinux 上下文，解决 init 标记 super 分区时被 SELinux 拒绝的问题，并消除相关拒绝日志。 |
| [0006-seriallog-service.patch](../patches/0006-seriallog-service.patch) | 实现常驻串口日志输出服务（无 ADB 时可通过 TTL 串口实时读取日志流）。<br>\* `WITH_CONSOLE ?= true` 让 boot.img 内核命令行默认启用 console，避免内核和 init 在早期启动阶段没有输出，并补充服务启动前最初几秒的 dmesg 输出。 |
| [0016-thermal-hal-ddr-sensor.patch](../patches/0016-thermal-hal-ddr-sensor.patch) | <a id="desc-0016"></a>Thermal HAL 配置 DDR 温度传感器并设置等级阈值（可通过 `adb shell dumpsys thermalservice \| grep ddr_thermal` 查看）。 [参考](#0016-thermal-hal-ddr-sensorpatch) |
| [0019-firstboot-resize.patch](../patches/0019-firstboot-resize.patch) | 新增首次启动自动扩容服务：刷入不包含空分区内容的小体积紧密镜像后，首次启动即可将 data 分区扩展到 TF 卡末尾，充分利用剩余空间。 |
| [0021-recovery-auto-adb.patch](../patches/0021-recovery-auto-adb.patch) | 进入 recovery 后自动加载用户 ADB 公钥并完成授权。<br>\* 修复 `/adb_keys` 悬空符号链接，确保公钥正常写入。<br>\* 删除“启用 ADB”菜单项。 |
| [0024-recovery-apply-from-boot-partition.patch](../patches/0024-recovery-apply-from-boot-partition.patch) | 在 recovery 的“Apply update”菜单中新增“Choose from boot partition”选项，允许用户选择 boot 分区中存放的 zip 卡刷包（用于安装 GApps）。 |
| [0025-firststage-recovery-ext4-resize.patch](../patches/0025-firststage-recovery-ext4-resize.patch) | <a id="desc-0025"></a>super 分区实现自动扩容：刷入紧密镜像后，在首次启动及 recovery 中将 product、system_ext 扩展到完整大小（提供 GApps 安装所需空间）。 [参考](#0025-firststage-recovery-ext4-resizepatch) |
| [0028-preinstall-termoneplus.patch](../patches/0028-preinstall-termoneplus.patch) | <a id="desc-0028"></a>系统预装 TermOne Plus 终端，需要额外拉取 packages/apps/TermOnePlus 源码。 [参考](#0028-preinstall-termonepluspatch) |
| [0030-stay-awake-default-off.patch](../patches/0030-stay-awake-default-off.patch) | 开发者选项“不锁定屏幕（Stay awake）”默认值改为 `false`，并修复 PowerManagerService，使开启该选项后屏幕保持常亮，而非超时变暗。<br>\* 按原先的行为，充电时开启该选项会使屏幕一直保持点亮（超时后仅变暗），容易让人忽略设备不会自动锁定这一情况，存在安全隐患。 |
| [0036-project-info.patch](../patches/0036-project-info.patch) | 在“关于本机 → 法律信息”列表及 recovery 的版本信息小标题中添加本项目信息。 |

## 缺陷修复

| Patch 文件 | 作用 |
|---|---|
| [0007-sd-dts-warm-reboot.patch](../patches/0007-sd-dts-warm-reboot.patch) | <a id="desc-0007"></a>修复 TF 卡系统在重启后无法引导的问题：将相关引脚改为开漏输出，并在关机路径中自动为 TF 卡断电复位。修复启动时内核无法检测到 TF 卡的问题：移除无效的卡检测与稳压器依赖，并将 TF 卡标记为“不可移除”，让内核直接枚举 TF 卡。提升读卡稳定性：参照上游稳定性修复，适当降低内核读卡时钟频率。 [参考](#0007-sd-dts-warm-rebootpatch) |
| [0008-m5-4gb-usable-memory.patch](../patches/0008-m5-4gb-usable-memory.patch) | <a id="desc-0008"></a>移除板级 DTS 中过小的内存上限（硬件实际为 4 GB 内存）。 [参考](#0008-m5-4gb-usable-memorypatch) |
| [0010-wifi-sdio-stability.patch](../patches/0010-wifi-sdio-stability.patch) | <a id="desc-0010"></a>修复 Wi-Fi HAT（RTL8822CS）的稳定性问题（Wi-Fi 断开、无法连接，上游已有报告）：通过降频并移除 SDR104，避免驱动强制使用更高频率配置。 [参考](#0010-wifi-sdio-stabilitypatch) |
| [0014-disable-autosuspend.patch](../patches/0014-disable-autosuspend.patch) | 通过禁止自动休眠，避免 USB 设备因自动挂起而影响 HID 唤醒。代价是待机功耗有所增加。 |
| [0018-hevc-selinux.patch](../patches/0018-hevc-selinux.patch) | <a id="desc-0018"></a>修复 HEVC 硬编码器无法使用的问题（补全所需的 SELinux 上下文和权限）。 [参考](#0018-hevc-selinuxpatch) |
| [0020-recovery-usb-bootdevice.patch](../patches/0020-recovery-usb-bootdevice.patch) | 修复 recovery 初始化阶段无法找到 TF 卡设备的问题，并确保其 ADB/USB 功能可用（移除冲突的 USB 配置，修正 bootdevice 路径）。 |
| [0022-recovery-reboot-bootok.patch](../patches/0022-recovery-reboot-bootok.patch) | 修复 recovery 中“重启进入系统”后反复回到 recovery 的问题。<br>\* SELinux 允许 recovery 读写 boot 分区的 vfat 文件。<br>\* recovery 在重启进入系统前补充创建 `boot_ok` 标记，避免 U-Boot 因缺少标记再次进入 recovery。 |
| [0023-init-reboot-recovery-bootok.patch](../patches/0023-init-reboot-recovery-bootok.patch) | 修复从系统重启进入 recovery 时变成关机的问题。<br>\* 因缺少 `misc` 分区导致 BCB 写入失败时，不中断重启流程。<br>\* 补充重启到 recovery/sideload/fastboot 前移除 `boot_ok` 标记的逻辑，以及所需的 SELinux 权限。 |
| [0027-surfaceflinger-dataspace-vendor-gate.patch](../patches/0027-surfaceflinger-dataspace-vendor-gate.patch) | <a id="desc-0027"></a>避免图形合成时频繁输出日志。<br>\* 在 SurfaceFlinger 与 SkiaRenderEngine 中跳过向旧版 vendor mapper 查询 dataspace/SMPTE 2094-50 元数据。 [参考](#0027-surfaceflinger-dataspace-vendor-gatepatch) |
| [0035-bootanimation-scale-limited-surface.patch](../patches/0035-bootanimation-scale-limited-surface.patch) | <a id="desc-0035"></a>修复切换到 4K 分辨率后开机动画只显示在左上角的问题。<br>\* 为节省显存，开机动画的渲染表面会被限制在 1080p，但 4K 屏幕的实际显示区域仍是完整的；补丁会按真实图层空间尺寸将画面等比缩放并铺满整个屏幕，同时在图层尺寸变化时保持适配，保留低分辨率渲染的显存和性能优势。<br>\* 上游曾发现过这个问题，但只做了现已过时的简单修复。 [参考](#0035-bootanimation-scale-limited-surfacepatch) |

## 性能优化

| Patch 文件 | 作用 |
|---|---|
| [0002-fstab-sdcard-mbr-performance.patch](../patches/0002-fstab-sdcard-mbr-performance.patch) | <a id="desc-0002"></a>为 SD 卡 MBR 布局调整挂载配置，移除 eMMC/AVB 相关条目，并启用延时 commit（牺牲数据可靠性以提升 I/O 性能）。<br>\* fsverity 用于避免 PackageManagerService、ShortcutService 等系统服务产生 verity 错误日志，并有助于校验部分小型配置文件的数据完整性。 [参考](#0002-fstab-sdcard-mbr-performancepatch) |
| [0009-m5-drop-unused-vdin-vm-cma.patch](../patches/0009-m5-drop-unused-vdin-vm-cma.patch) | <a id="desc-0009"></a>禁用未使用的设备节点，并移除对应的 CMA 保留内存池（减少无效预留和碎片化；这些内存在空闲时本来也可复用，因此运行时可用内存提升微弱）。 [参考](#0009-m5-drop-unused-vdin-vm-cmapatch) |
| [0011-gpu-dvfs-opp.patch](../patches/0011-gpu-dvfs-opp.patch) | <a id="desc-0011"></a>修复 GPU 无法动态调频的问题，并采用更稳定的调频策略参数。<br>\* 5.15 内核实现中跳过了旧版调频策略所依赖的 `gp0_pll`，因此启用通用 OPP 调频策略，并适配此版内核的 GPU 功耗模型。<br>\* 测试中出现自动重启，因此略微降低最高频率，并提高升频所需占用率。 [参考](#0011-gpu-dvfs-opppatch) |
| [0013-vendor-performance-props.patch](../patches/0013-vendor-performance-props.patch) | <a id="desc-0013"></a>关闭 SurfaceFlinger 背景模糊，减少 GPU 合成开销（最明显的性能优化措施之一）。 [参考](#0013-vendor-performance-propspatch) |
| [0026-default-animation-scales.patch](../patches/0026-default-animation-scales.patch) | 减轻应用启动时的 GPU 合成负担：禁用窗口动画与过渡动画，并将动画时长缩放默认设为 50%（最明显的性能优化措施之一）。 |
| [0032-zram-multi-comp-recompression.patch](../patches/0032-zram-multi-comp-recompression.patch) | <a id="desc-0032"></a>让 zram 在内存吃紧时更省空间：正在使用的热数据继续使用快速的 lz4 压缩，空闲后的冷页交给 MMD 在后台用 zstd 重新压缩，以获得更小的占用空间。<br>\* zstd 压缩率更高但速度较慢，只用于冷页重压缩，不拖慢前台热路径。<br>\* 补全 5.15 内核的多压缩流与重压缩支持，并移除会与 MMD 冲突的旧 `swapon_all` 启动方式；真机实测表明，活跃 swap 重压缩后 zram 内存占用有所降低。 [参考](#0032-zram-multi-comp-recompressionpatch) |
| [0033-ext4-fast-commit.patch](../patches/0033-ext4-fast-commit.patch) | <a id="desc-0033"></a>在 `mke2fs.conf` 中加入 `fast_commit` 特性，使新建的 `/data` 支持 ext4 fast commit，改善频繁 `fsync` 时的元数据写入性能。 [参考](#0033-ext4-fast-commitpatch) |
| [0034-enable-time-based-gc-trigger.patch](../patches/0034-enable-time-based-gc-trigger.patch) | <a id="desc-0034"></a>启用 Android 17 ART 已有的基于时间触发的 GC 机制，降低 GC 频率与开销（最明显的性能优化措施之一）。 [参考](#0034-enable-time-based-gc-triggerpatch) |

## 体验优化

| Patch 文件 | 作用 |
|---|---|
| [0012-display-density-mapping.patch](../patches/0012-display-density-mapping.patch) | 新增 vendor 显示密度配置，使 4K 分辨率下的 UI 文字元素大小与 1080p 保持一致的视觉比例（否则高分屏上的文字会显得太小）。 |
| [0015-thermal-selinux-app-read.patch](../patches/0015-thermal-selinux-app-read.patch) | <a id="desc-0015"></a>允许普通应用（例如 AIDA64）直接读取硬件温度节点，无需任何特权（为温度监测提供便利，不考虑本地热侧隐蔽信道）。 [参考](#0015-thermal-selinux-app-readpatch) |
| [0017-wifi-validation-cn-urls.patch](../patches/0017-wifi-validation-cn-urls.patch) | <a id="desc-0017"></a>将 Wi-Fi 强制门户检测 URL 改为国内可访问的 Google generate_204 地址，避免默认探测被阻断时误报“无互联网连接”。 [参考](#0017-wifi-validation-cn-urlspatch) |
| [0029-setupwizard-timezone-locale.patch](../patches/0029-setupwizard-timezone-locale.patch) | 在 SetupWizard 选择语言后，按国家/地区自动设置系统时区，而不是始终使用格林尼治时间。 |
| [0031-boot-completed-led-status.patch](../patches/0031-boot-completed-led-status.patch) | <a id="desc-0031"></a>系统启动完成后更改板载 LED 策略：关闭原本用作 heartbeat 闪烁的蓝色 sys_led，并让原本恒亮的绿色 net_led 进入 heartbeat 模式。<br>\* 该策略可用于判断系统是否正常启动完成；蓝灯熄灭、绿灯从常亮改为心跳闪烁，也能减少 LED 耗电。 [参考](#0031-boot-completed-led-statuspatch) |

---

## 参考引用

### [0002-fstab-sdcard-mbr-performance.patch](#desc-0002)

* [Linux 内核文档：fs-verity 只读文件完整性保护](https://docs.kernel.org/filesystems/fsverity.html)
* [AOSP：On-device signing architecture（fs-verity 在 Android 中的用途）](https://source.android.com/docs/security/features/verifiedboot/on-device-signing-architecture)

### [0003-uboot-sd-boot.patch](#desc-0003)

* [U-Boot 文档：Amlogic boot flow](https://docs.u-boot-project.org/en/v2024.01/board/amlogic/boot-flow.html)

### [0004-raw-super-path.patch](#desc-0004)

* [AOSP 文档：动态分区（Dynamic partitions）](https://source.android.com/docs/core/ota/dynamic_partitions)

### [0007-sd-dts-warm-reboot.patch](#desc-0007)

* [Linux-amlogic：sm1-bananapi 降低 SD 卡速度以提升稳定性](http://lists.infradead.org/pipermail/linux-amlogic/2025-May/024420.html)
* [LibreELEC #10027：BPI-M5 相关 SD 卡问题讨论](https://github.com/LibreELEC/LibreELEC.tv/issues/10027)
* [Lakka #2059：BPI-M5 SD 卡兼容性测试与反馈](https://github.com/libretro/Lakka-LibreELEC/issues/2059)
* [主线 Linux BPI-M5 DTS：注释提及 50 MHz 启动失败](https://github.com/torvalds/linux/blob/master/arch/arm64/boot/dts/amlogic/meson-sm1-bananapi.dtsi)

### [0008-m5-4gb-usable-memory.patch](#desc-0008)

* [Banana Pi 官方 Wiki：BPI-M5 硬件规格（4 GB 内存）](https://wiki.banana-pi.org/Banana_Pi_BPI-M5)

### [0009-m5-drop-unused-vdin-vm-cma.patch](#desc-0009)

* [Linux 内核文档：CMA 调试接口](https://docs.kernel.org/admin-guide/mm/cma_debugfs.html)
* [LWN：A deep dive into CMA](https://lwn.net/Articles/486301/)

### [0010-wifi-sdio-stability.patch](#desc-0010)

* [Banana Pi 论坛：BPI-M5 上的 RTL8822CS SDIO 不稳定反馈](https://forum.banana-pi.org/t/rtl8822cs-sdio-board-on-m5/14872)
* [Banana Pi 论坛：官方 Android 镜像无法使用 RTL8822CS 的讨论](https://forum.banana-pi.org/t/unable-to-use-rtl8822cs-on-bpi-m5-with-for-android/23233)
* [Khadas 论坛：meson-gx-mmc SDIO TIMEOUT[0x2800] 报告](https://forum.khadas.com/t/ubuntu24-04-start-up-failed-meson-gx-mmc-ffe03000-sdio-8-0x1aa-timeout-0x2800/24875)
* [CoreELEC 论坛：RTL8822 系列 WiFi/BT 不工作反馈](https://discourse.coreelec.org/t/ce-22-no-looking-for-users-with-no-working-wifi-or-bt/44761/30)
* [Armbian #2279：RTL8822BS SDIO 读取失败问题](https://github.com/ophub/amlogic-s9xxx-armbian/issues/2279)
* [LKML：mmc: meson-gx: fix SDIO interrupt handling](https://lkml.iu.edu/hypermail/linux/kernel/2212.1/05703.html)
* [linux-amlogic：mmc: meson-gx: work around broken SDIO with certain WiFi chips](https://lists.infradead.org/pipermail/linux-amlogic/2017-June/003921.html)

### [0011-gpu-dvfs-opp.patch](#desc-0011)

* [Linux 主线 G12 GPU OPP 表（最高 800 MHz）](https://github.com/torvalds/linux/blob/master/arch/arm64/boot/dts/amlogic/meson-g12-common.dtsi)
* [LKML：meson-s4 GPU OPP 补丁说明 850 MHz 需要 GP0 PLL](https://lkml.iu.edu/hypermail/linux/kernel/2611.0/18252.html)
* [BPI-M5 官方规格（GPU 650 MHz）](https://wiki.banana-pi.org/Banana_Pi_BPI-M5)
* [Armbian 论坛：BPI-M5 缺少 Mali 调压器导致冻结的反馈](https://forum.armbian.com/topic/28266-bpi-m5-freezes/)
* [linux-arm-kernel：Amlogic GPU DVFS 补丁系列（OPP 表来源）](https://lists.infradead.org/pipermail/linux-arm-kernel/2020-July/586796.html)

### [0013-vendor-performance-props.patch](#desc-0013)

* [AOSP 文档：Implement window blurs（OEM 通过此属性声明是否支持背景模糊）](https://source.android.com/docs/core/display/window-blurs)

### [0015-thermal-selinux-app-read.patch](#desc-0015)

* [BitWhisper: Covert Signaling Channel between Air-Gapped Computers Using Thermal Manipulations](https://doi.org/10.1109/CSF.2015.26)
* [High Bandwidth Thermal Covert Channel in 3-D-Integrated Multicore Processors](https://doi.org/10.1109/TVLSI.2022.3203430)
* [Detection and defence against thermal and timing covert channel attacks in multicore systems](https://doi.org/10.1016/j.sysarc.2025.103380)
* [Enhanced Detection of Thermal Covert Channel Attacks in Multicore Processors](https://doi.org/10.1109/ISQED60706.2024.10528679)

### [0016-thermal-hal-ddr-sensor.patch](#desc-0016)

* [AOSP 文档：Thermal mitigation 与 Thermal HAL](https://source.android.com/docs/core/power/thermal-mitigation)
* [AOSP IThermal AIDL 接口定义](https://android.googlesource.com/platform/hardware/interfaces/+/refs/heads/main/thermal/aidl/android/hardware/thermal/IThermal.aidl)

### [0017-wifi-validation-cn-urls.patch](#desc-0017)

* [AOSP NetworkStack：MCC 460（中国大陆）网络验证 URL 配置](https://android.googlesource.com/platform/packages/modules/NetworkStack/+/refs/heads/android14-release/res/values-mcc460/config.xml)
* [AOSP 提交 0c904888：Expose captive portal urls for configuration](https://android.googlesource.com/platform/packages/modules/NetworkStack/+/0c904888ed7d69ff3a8c80dfc9bb699480508c59)
* [AOSP NetworkStack：可覆盖的 captive portal 配置项](https://android.googlesource.com/platform/packages/modules/NetworkStack/+/refs/heads/main/res/values/config.xml)

### [0018-hevc-selinux.patch](#desc-0018)

* [Linux 内核：Amlogic GE2D 2D 图形加速单元驱动说明（Kconfig）](https://github.com/torvalds/linux/blob/master/drivers/media/platform/amlogic/meson-ge2d/Kconfig)
* [LWN：media: meson: Add support for the Amlogic GE2D Accelerator Unit](https://lwn.net/Articles/832862)
* [ge2d-demos：Amlogic GE2D 使用示例与能力说明（GitHub）](https://github.com/sravansenthiln1/ge2d-demos)

### [0025-firststage-recovery-ext4-resize.patch](#desc-0025)

* [LineageOS Wiki：Google Apps（当前版本推荐 MindTheGapps）](https://wiki.lineageos.org/gapps/)
* [MindTheGapps 17.0.0 ARM GitHub 仓库](https://github.com/MindTheGapps/17.0.0-arm/releases/latest)

### [0027-surfaceflinger-dataspace-vendor-gate.patch](#desc-0027)

* [AOSP Gralloc5.cpp：将 `AIMAPPER_ERROR_UNSUPPORTED` 视为旧版 mapper 不支持元数据查询的正常返回](https://android.googlesource.com/platform/frameworks/native/+/refs/heads/main/libs/ui/Gralloc5.cpp)
* [AOSP 文档：IMapper “stable-c” HAL README（mapper v5 与标准元数据类型）](https://android.googlesource.com/platform/hardware/interfaces/+/refs/heads/main/graphics/mapper/stable-c/README.md)
* [AOSP Gralloc4.cpp：旧版 gralloc4 mapper 的 dataspace 元数据读写路径](https://android.googlesource.com/platform/frameworks/native/+/refs/heads/main/libs/ui/Gralloc4.cpp)
* [Android 开发者文档：SMPTE ST 2094-50 动态元数据（Eclipsa Video）](https://developer.android.com/media/platform/integrate-eclipsa-video)

### [0028-preinstall-termoneplus.patch](#desc-0028)

* [TermOne Plus 源码仓库（GitLab）](https://gitlab.com/termapps/termoneplus)
* [TermOne Plus 固定版本提交 03d3c828](https://gitlab.com/termapps/termoneplus/-/commit/03d3c828f024d2503c54b34b1f5a4226578bcabf)

### [0031-boot-completed-led-status.patch](#desc-0031)

* [Linux 内核文档：LED handling under Linux（LED 触发器）](https://docs.kernel.org/leds/leds-class.html)
* [Linux 内核源码：LED heartbeat trigger](https://github.com/torvalds/linux/blob/master/drivers/leds/trigger/ledtrig-heartbeat.c)

### [0032-zram-multi-comp-recompression.patch](#desc-0032)

* [Linux v6.2：drivers/block/zram/zram_drv.c 提交历史](https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/log/drivers/block/zram/zram_drv.c?h=v6.2)
* [zram: preparation for multi-zcomp support（7ac07a26）](https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/commit/?id=7ac07a26dea79c3892436bce41cce03dcbd3c4c7)
* [zram: add recompression algorithm sysfs knob（001d9273）](https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/commit/?id=001d9273570115b2eb360d5452bbc46f6cc063a1)
* [zram: introduce recompress sysfs knob（84b33bf7）](https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/commit/?id=84b33bf7888975d28c0e57011b75c445279c60ec)
* [zram: add size class equals check into recompression（7c2af309）](https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/commit/?id=7c2af309abd24ff4e313246bf9b68f398d95c871)
* [zram: introduce an aged idle interface（755804d1）](https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/commit/?id=755804d16965888bb069a4cd39005b97ba9e11fd)
* [Linux 内核文档：zram](https://docs.kernel.org/6.2/admin-guide/blockdev/zram.html)
* [Memory management daemon (mmd) – AOSP 文档](https://source.android.com/docs/core/perf/mmd)
* [openEuler OLK-5.10：zram 多压缩流回移系列](https://mailweb.openeuler.org/archives/list/kernel@openeuler.org/thread/UAQZCBQFUA5LYCLXXVHHJGAK2GNRA6LC/)

### [0033-ext4-fast-commit.patch](#desc-0033)

* [Linux 内核文档：JBD2 Fast Commits](https://docs.kernel.org/filesystems/journalling.html#fast-commits)
* [Linux 内核源码：fs/ext4/fast_commit.c](https://github.com/torvalds/linux/blob/master/fs/ext4/fast_commit.c)
* [LWN：Fast commits for ext4](https://lwn.net/Articles/842385/)
* [USENIX ATC '24：FASTCOMMIT 论文](https://www.usenix.org/system/files/atc24-shirwadkar.pdf)
* [mke2fs.conf(5) 手册](https://man7.org/linux/man-pages/man5/mke2fs.conf.5.html)

### [0034-enable-time-based-gc-trigger.patch](#desc-0034)

* [Android Developers Blog：How it works: time-based garbage collection triggering](https://developer.android.com/blog/posts/time-based-garbage-collection-triggering)
* [AOSP ART：Time-Based GC Trigger 文档（Android 17）](https://android.googlesource.com/platform/art/+/android17-release/runtime/time_based_gc_trigger.md)

### [0035-bootanimation-scale-limited-surface.patch](#desc-0035)

* [AOSP Gerrit 2890652：BootAnimation 在 max_graphics 限制下缩放（未合并）](https://android-review.googlesource.com/c/platform/frameworks/base/+/2890652)
* [AOSP Gerrit 4154112：BootAnimation layer stack override 支持（未合并）](https://android-review.googlesource.com/c/platform/frameworks/base/+/4154112)
* [LineageOS 提交 0a607d06a1d6：引入 layer stack override 支持](https://github.com/LineageOS/android_frameworks_base/commit/0a607d06a1d6)
* [AOSP Gerrit 3082086：BootAnimation resizeSurface 顺序修复（已合并的旧修复）](https://android-review.googlesource.com/c/platform/frameworks/base/+/3082086)

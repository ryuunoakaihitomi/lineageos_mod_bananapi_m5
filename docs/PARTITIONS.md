# 分区配置

本项目的 TF 卡镜像使用 **MBR + 一个扩展分区（EBR）内的单个逻辑分区** 布局，不使用 GPT。默认布局如下（1 扇区 = 512 字节）：

| 分区 | 类型 | 起始扇区 | 大小（扇区） | 大小 | 文件系统 / 标签 | 用途 |
|---|---|---:|---:|---:|---|---|
| p1 | `0x0c` FAT32 LBA | 8192 | 1048576 | 512 MiB | FAT32 / `boot` | `boot.img`、`recovery.img`、`dtb.img`、`boot_ok`，以及可选的 GApps 卡刷包 |
| p2 | `0x83` Linux | 1056768 | 204800 | 100 MiB | ext4 / `metadata` | Android metadata 分区 |
| p3 | `0x83` Linux | 1261568 | 8388608 | 4 GiB | raw super | 动态分区容器 `super` |
| p4 | `0x05` 扩展分区 | 9650176 | 19709952 | 9624 MiB | 扩展分区容器 | 只包含 p5（前面保留 2048 扇区 / 1 MiB 给 EBR 和对齐） |
| p5 | `0x83` Linux | 9652224 | 19707904 | 9623 MiB | ext4 / `userdata` | `/data`；首次启动会自动扩展到整张 TF 卡末尾 |

各分区起始位置（单位：扇区）关系为：

```text
p1 start = 8192
p2 start = p1 start + p1 size
p3 start = p2 start + p2 size
p4 start = p3 start + p3 size
p5 start = p4 start + 2048      # P5_GAP_SECTORS
p4 size  = p5 size + 2048
总扇区数 = p5 start + p5 size
```

默认 14 GiB 模板的总扇区数为 `29360128`。`4 + 512 + 100 + 4096 + 9624 = 14336 MiB = 14 GiB`。

> p5 在镜像中只是一个初始占位大小。slim 镜像实际在 p3 内的紧凑 super 末尾就结束了，不包含 p4/EBR/p5 的磁盘内容；首次启动由 `firstboot_resize` 根据 TF 卡真实容量重写 MBR/EBR 中的 p4、p5 大小，并创建/扩展 p5 到卡末尾。因此默认只能规划 p1–p4 的布局和 p5 的起始位置；p5 大小最终由卡容量决定。

## 修改分区大小时需要同步修改的文件

### 1. [`scripts/build/package_tf_image.sh`](../scripts/build/package_tf_image.sh)

这是 MBR 分区表的定义处，必须与其它文件保持完全一致：

- `truncate -s 14G "$FULL"`：14 GiB 模板镜像大小；如果调整总容量，改为对应的 `N G`，并保证它等于 `总扇区数 * 512` 字节。
- `cat > "$WORK/mbr.sfdisk"` 中的 5 行分区定义：按上面的公式重新计算每个分区的 `start`、`size`。
- 保持分区类型不变：p1=`0c`、p2/p3/p5=`83`、p4=`5`。
- 保持文件系统与卷标不变：p1 FAT32 `boot`、p2 ext4 `metadata`、p5 ext4 `userdata`。Android 的 fstab、init 和脚本会按这些标签/类型使用分区。
- p3 的扇区数必须等于 `BOARD_SUPER_PARTITION_SIZE / 512`，且足够容纳完整的 `super.raw`；[`package_tf_image.sh`](../scripts/build/package_tf_image.sh) 会用 `dd` 把 super 写入 p3，p3 不会被首次启动扩容。
- 所有分区起始扇区建议保持 2048 扇区（1 MiB）对齐；p4 与 p5 之间的间隔必须等于 `P5_GAP_SECTORS`（默认 2048）。

### 2. [`patches/0019-firstboot-resize.patch`](../patches/0019-firstboot-resize.patch)

该补丁向 `device/amlogic/g12-common/init/firstboot_resize.c` 添加首次启动扩容逻辑。首次启动时它会严格校验 MBR 是否与项目布局一致，不匹配时会输出类似 `MBR is not the project layout` 或 `EBR ... is not the project layout` 并拒绝修改分区表，slim 镜像可能因此没有可用的 p5。

必须同步修改的常量（按新布局填写十进制扇区数）：

```c
#define PROJECT_P1_START   ...
#define PROJECT_P1_SECTORS ...
#define PROJECT_P2_START   ...
#define PROJECT_P2_SECTORS ...
#define PROJECT_P3_START   ...
#define PROJECT_P3_SECTORS ...
#define PROJECT_P4_START   ...
#define P5_GAP_SECTORS     ...   // 默认 2048
```

说明：

- 如果只改数值，保持补丁文件行数不变即可继续用 [`apply_all_patches.sh`](../scripts/build/apply_all_patches.sh) 应用；如果增删行，需要重新生成对应 patch hunk，保证能以 `--fuzz=0` 干净应用。
- 如果源码树已经应用过补丁，需要把同样的改动同步到源码树中的 `device/amlogic/g12-common/init/firstboot_resize.c`（或在干净源码树上重新应用补丁后再全量构建）。
- `firstboot_resize` 只支持 p1–p4 与单个逻辑分区 p5 的布局；如果要在扩展分区里增加更多逻辑分区、保留 p5 末尾空间或修改 EBR 链，需要同时修改该程序及系统的 fstab/init 配置，超出默认支持的调整范围。

### 3. [`patches/0001-m5-tf-boot-layout.patch`](../patches/0001-m5-tf-boot-layout.patch)（调整 super 或动态逻辑分区时）

如果调整 p3 的大小，或调整 super 内的动态逻辑分区大小，需要修改该补丁中的 `device/bananapi/m5/BoardConfig.mk`：

- `BOARD_SUPER_PARTITION_SIZE`：必须等于 p3 分区大小（当前为 `4294967296`，即 4 GiB）。
- `BOARD_PRODUCTIMAGE_PARTITION_SIZE`：当前的 `product` 逻辑分区大小（默认 `2684354560`，即 2.5 GiB）；其它动态逻辑分区也通过对应的 `BOARD_*IMAGE_PARTITION_SIZE` 配置。
- super 内各逻辑分区大小之和必须不超过 `BOARD_SUPER_PARTITION_SIZE`（super 自己的元数据开销也要留出空间）。修改后需要重新编译 `superimage` 并重新打包镜像；[`make_slim_super.py`](../scripts/build/make_slim_super.py) 会自动按新的 super 生成紧凑 slim super，`product`/`system_ext` 的 ext4 空闲尾部会由首次启动/恢复模式自动 `resize2fs` 扩展回来。
- 如果调整了 `BOARD_SUPER_PARTITION_SIZE`（即 p3 容量），还需同步检查 [`make_slim_super.py`](../scripts/build/make_slim_super.py) 中的 `GROUP_MAX_SECTORS`：当前值为 `4290772992 // 512`，对应构建命令 `lpmake --group amlogic_dynamic_partitions:4290772992` 的分组大小；新的分组大小变化时应按实际值更新，否则生成紧凑 super 时会报 `beyond the ... sector super`。
- 如果只是在现有 super 容量内调整 `product` 等逻辑分区大小，则不需要修改 MBR 分区表和 `firstboot_resize` 常量，只需更新这里的 `BOARD_*IMAGE_PARTITION_SIZE` 并重新编译、打包。

## 计算示例：把 p1 从 512 MiB 扩大到 1 GiB

保持 p2 为 100 MiB、p3 为 4 GiB、仍使用 14 GiB（`29360128` 扇区）模板：

```text
p1: start=8192     size=2097152    (1 GiB)
p2: start=2105344  size=204800     (100 MiB)
p3: start=2310144  size=8388608    (4 GiB)
p4: start=10698752 size=18661376
p5: start=10700800 size=18659328
```

对应的 `firstboot_resize` 常量应改为：

```c
PROJECT_P1_START   8192U
PROJECT_P1_SECTORS 2097152U
PROJECT_P2_START   2105344U
PROJECT_P2_SECTORS 204800U
PROJECT_P3_START   2310144U
PROJECT_P3_SECTORS 8388608U
PROJECT_P4_START   10698752U
P5_GAP_SECTORS     2048U
```

## 注意事项

- 重新规划分区会改变最终镜像，现有 TF 卡上的数据布局不兼容；建议使用新卡或重新刷写整盘镜像。
- `firstboot_resize` 只扩大或重写 p5 到当前 TF 卡末尾，并会拒绝缩小已有的非首次启动布局；不要将已扩容的大容量卡布局直接换到更小容量的卡上。
- 确保新布局的 `p4 start` 仍小于目标 TF 卡扇区数，并留出足够 p5 空间；16 GB 卡可使用默认布局，更大容量只影响首次启动后 p5 自动扩展的大小。
- 调整 p1 时要为 `boot.img`、`recovery.img`、`dtb.img`、`boot_ok` 以及可能放入 `boot` 分区的 GApps 卡刷包留足余量，建议不小于默认 512 MiB。
- p2 的 `metadata` 分区、p5 的 `userdata` 分区卷标和文件系统类型不要随意改动，否则 Android 启动时的挂载/格式化逻辑可能失效。
- MBR 使用 32 位 LBA 扇区字段，最大可寻址约 2 TiB；实际使用大容量 TF 卡时仍建议保留足够的 p5 起始空间并验证首次启动日志中的 p5 大小和 `/data` 容量。

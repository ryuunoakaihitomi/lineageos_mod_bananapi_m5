# 刷写指引

准备一张容量为 16 GB 或以上的 TF 卡；刷写会清空卡上原有全部数据。写入完成后，TF 卡的第一个分区为名为 `boot` 的 FAT32 分区，根目录包含 `boot.img`、`recovery.img`、`dtb.img` 和 `boot_ok`。

## Windows

1. 下载并打开 [Rufus](https://rufus.ie/)（当前最新版本为 4.16）。
2. 将 TF 卡插入读卡器并连接到电脑。
3. 在 Rufus 的“设备”中选择该 TF 卡，“引导类型选择”中选择 `out/tf-image/lineage-24.0-m5_tab-tf.img.xz`。
4. 点击“开始”，确认清空 TF 卡数据，等待写入完成。
5. 写入完成后，在资源管理器中应能看到名为 `boot` 的分区。若未出现，可安全弹出并重新插入读卡器。

## Linux

以下命令中的 `/dev/sdX` 为 TF 卡整盘设备，执行前务必用 `lsblk` 确认，不要误写系统盘；`$LINEAGE_ROOT/out/tf-image/lineage-24.0-m5_tab-tf.img.xz` 是镜像路径，可按实际存放位置修改：

```bash
lsblk -o NAME,SIZE,MODEL,TRAN
xz -dc "$LINEAGE_ROOT/out/tf-image/lineage-24.0-m5_tab-tf.img.xz" | \
  sudo dd of=/dev/sdX bs=4M conv=fsync status=progress
sync
sudo blockdev --rereadpt /dev/sdX
sudo mkdir -p /tmp/bpi-m5-boot
sudo mount /dev/sdX1 /tmp/bpi-m5-boot
```

如果 `blockdev --rereadpt` 失败或没有出现 `/dev/sdX1`，重新插拔读卡器后再挂载。完成后可执行 `ls /tmp/bpi-m5-boot` 确认其中有 `boot.img`、`recovery.img`、`dtb.img` 和 `boot_ok`。

## 可选：使用 Magisk

需要 root 时，使用 TF 卡 `boot` 分区根目录下的 `boot.img`，按 [Magisk 官方安装文档（Patching Images）](https://topjohnwu.github.io/Magisk/install.html#patching-images) 的“Patch Image”方式修补：

1. 不安装 GApps 时，先正常启动一次系统（首次开机会自动扩展分区），安装 [Magisk App](https://github.com/topjohnwu/Magisk/releases/latest)。
2. 将 TF 卡 `boot` 分区中的 `boot.img` 复制到用于修补的 Android 设备存储（Windows 下可直接从资源管理器复制，Linux 下可执行 `adb push ~/boot.img /sdcard/Download/boot.img`）。
3. 打开 Magisk App，点击“安装”→“选择并修补一个文件”，选择 `boot.img`，等待生成 `magisk_patched-*.img`。
4. 将生成的 `magisk_patched-*.img` 复制回电脑，取出 TF 卡（如已插入设备请先关机），将其复制到 `boot` 分区根目录并覆盖原 `boot.img`（文件名必须保持为 `boot.img`）。
5. 安全弹出 TF 卡，重新插入设备并开机。

**如果还需要安装 GApps，请不要先正常启动系统**；LineageOS 要求 GApps 必须在系统首次启动前刷入，如果已经先启动过系统，需要先恢复出厂设置再安装，否则会出现应用崩溃。可以在另一台 Android 设备上安装 Magisk App，用 Patch Image 功能修补 TF 卡 `boot` 分区中的 `boot.img`，再将修补后的镜像覆盖回 TF 卡的 `boot.img`，然后继续按下面的 GApps 步骤放入卡刷包并删除 `boot_ok`，最后再统一首次开机。请使用自己生成的镜像，不要使用他人分享的 `magisk_patched-*.img`。

Linux 下将修补后的镜像写回 `boot` 分区：

```bash
sudo cp ~/magisk_patched-*.img /tmp/bpi-m5-boot/boot.img
```

## 可选：安装 GApps

需要 Google 服务时，下载适用于 LineageOS 24.0（Android 17）ARM 的 MindTheGapps 卡刷包：[MindTheGapps 17.0.0-arm Releases](https://github.com/MindTheGapps/17.0.0-arm/releases/latest)。

**以下操作必须在 TF 卡插入 Banana Pi M5 并正常启动过系统之前完成。** LineageOS 要求 GApps 必须在系统首次启动前安装（见 [LineageOS Wiki：Google Apps](https://wiki.lineageos.org/gapps/)）；如果已经正常启动过系统，请先恢复出厂设置后再执行以下步骤，否则可能出现应用崩溃。

1. 将下载的 `MindTheGapps-17.0.0-arm-*.zip` 放到 TF 卡 `boot` 分区根目录（不要解压）。Linux 下可执行：
   ```bash
   sudo cp /path/to/MindTheGapps-17.0.0-arm-*.zip /tmp/bpi-m5-boot/
   ```
2. 删除 `boot` 分区根目录下的 `boot_ok` 文件，使设备下次启动进入 recovery。Linux 下可执行：
   ```bash
   sudo rm -f /tmp/bpi-m5-boot/boot_ok
   ```
3. 安全弹出 TF 卡，插入 Banana Pi M5，上电开机。
4. 设备会进入 recovery。依次选择 **Apply update** → **Choose from boot partition**，找到并选择 `MindTheGapps-17.0.0-arm-*.zip`，确认安装；若提示 `Signature verification failed`，选择 `Install anyway`。
5. 安装完成后回到主菜单，选择 **Reboot system now**。recovery 会重新写入 `boot_ok`，随后正常启动 Android；以后开机将直接进入系统。

## 卸载与启动

所有准备完成后，安全弹出读卡器并取出 TF 卡，插入 Banana Pi M5 后上电开机。Linux 下卸载并弹出：

```bash
sync
sudo umount /tmp/bpi-m5-boot
sudo eject /dev/sdX
```

- 未修改 `boot_ok`：直接进入 LineageOS 24.0；首次启动会自动扩展逻辑分区，耗时较长，请耐心等待。
- 已按 GApps 流程删除 `boot_ok`：先进入 recovery，按上文刷入 GApps 并选择 **Reboot system now** 后进入系统。

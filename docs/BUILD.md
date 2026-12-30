# 构建指南

本文说明如何为 Banana Pi M5（S905X3 + RTL8822CS Wi-Fi/蓝牙 HAT）构建可从 TF 卡启动的 LineageOS 24.0 镜像。

## 参考文档

本项目流程参考以下文档：

- [LineageOS 官方 m5_tab 构建文档](https://wiki.lineageos.org/devices/m5_tab/build/)
- [AOSP 构建文档](https://source.android.google.cn/docs/setup/)

## 环境要求

| 项目 | 要求 |
|---|---|
| 构建机架构 | x86_64 |
| 操作系统 | Ubuntu 26.04 LTS（`resolute`），具备 `sudo` 权限 |
| 可用磁盘 | 至少 300 GiB，建议 400 GiB 以上（源码解压后约 110 GiB） |
| 内存 | 建议 64 GB 以上（LineageOS 21+ 官方建议） |

本指南假定环境干净，尚未经过任何修改配置，否则请自行随机应变。

## 安装依赖

> 以反斜杠 `\` 结尾的命令为续行，复制时请一直复制到不以反斜杠结尾的那一行（含该行）为止，再粘贴执行。

```bash
sudo apt-get update

# bc... Android / LineageOS 编译依赖
# gdisk... 镜像打包、文件系统和设备树工具
# gcc-aarch64-linux-gnu... U-Boot 离线构建用的交叉工具链

sudo apt-get install -y \
  bc bison build-essential ccache curl erofs-utils flex g++-15-multilib gcc-15-multilib \
  git git-lfs gnupg gperf imagemagick kmod protobuf-compiler python3 python3-protobuf \
  lib32readline-dev lib32z1-dev libdw-dev libelf-dev libgnutls28-dev lz4 \
  libsdl1.2-dev libssl-dev libxml2-16 libxml2-utils lzop pngcrush rsync schedtool \
  squashfs-tools xsltproc xxd zip zlib1g-dev \
  gdisk dosfstools e2fsprogs util-linux device-tree-compiler zstd xz-utils mtools \
  python3-pip python3-venv cmake ninja-build unzip \
  gcc-aarch64-linux-gnu gcc-arm-none-eabi
```

## 设置环境变量

**以下命令都在同一个 shell 中执行；新开终端需要在此处重新执行。**

> 执行命令中所有以 `/path/to/` 开头的路径均为示例占位路径，请自行替换为实际指定路径。

```bash
# 按本项目实际路径修改
export PROJECT_ROOT="/path/to/project"
export FIP_CACHE="$PROJECT_ROOT/.fip-cache"
export PATCH_DIR="$PROJECT_ROOT/patches"
# 指定源码树和系统构建产物的存放路径：确保所在路径的分区有足够空间
export LINEAGE_ROOT="/path/to/lineage"
export TARGET_BOOTDEVICE=sdcard
# 本次构建的源码快照（同步新快照时更新下面三行）
export SNAPSHOT=20261228
export MANIFEST_REV=9854c8bf32faedb2f23c3976601f75213a753597
# 源码快照同步时间（离线源码包无 .git，供 Kleaf/Bazel 与 U-Boot 构建读取时间戳）
export SOURCE_DATE_EPOCH=1798462733
```

配置 ccache：

```bash
# ccache 缓存目录可按需更改位置（例如改到其他分区）
export CCACHE_DIR="/path/to/ccache_dir"
rm -rf "$CCACHE_DIR"
mkdir -p "$CCACHE_DIR"
export USE_CCACHE=1
export CCACHE_EXEC=/usr/bin/ccache
ccache -M 40G
ccache -o compression=true
```

> ccache 用于保存编译缓存，以便重试时节省时间。失败后重试时不要删除 `out/` 或切换这些变量，直接修正错误并重跑未完成的步骤即可复用缓存。

## 获取源代码

以下两种方式任选其一，最终都得到干净的源码树。**由于方式一更容易受网络环境干扰甚至静默中断，因此更推荐使用方式二。**

### 方式一：`repo init`（联网）

准备 repo：

```bash
sudo apt-get install -y repo
```

配置 git：

```bash
git config --global user.name "Your Name"
git config --global user.email "you@example.com"
git lfs install
```

初始化并同步：

```bash
mkdir -p "$LINEAGE_ROOT"
cd "$LINEAGE_ROOT"

repo init \
  --repo-url=https://mirrors.bfsu.edu.cn/git/git-repo \
  -u "file://$PROJECT_ROOT/manifests/m5-manifests.git" \
  -b "$MANIFEST_REV" \
  -m "m5-pinned-$SNAPSHOT.xml" \
  --git-lfs --no-clone-bundle --depth=1

repo sync -c -j4 --no-clone-bundle
```

根据网络环境的不同，同步所需时间可能需要数十分钟甚至一两小时不等。

> 如果 `repo sync` 中途失败，直接重新执行同一条命令即可，通常重试几次就能完成。它会继续同步尚未完成的项目，已经同步好的项目不会重新下载，**不要删除 `$LINEAGE_ROOT` 或 `.repo/`。** 如果多次重试仍卡在同一个项目或持续报网络错误，可以降低并发数（例如把 `-j4` 改为 `-j2` 或 `-j1`）后再试。

源码拉取使用的镜像地址见[镜像配置](MIRRORS.md)。

> 开发者笔记：源码同步完成后、应用补丁或开始构建前，在此处备份源码树：
>
> ```bash
> bash "$PROJECT_ROOT/scripts/pack/make_source_archive.sh"
> ```
>
> 在 `$PROJECT_ROOT` 下生成 `lineage-24.0-source-$SNAPSHOT.tar.xz`。

### 方式二：离线源码包（断网）

把全部分片和 `.parts.json` 下载到同一个目录，在接下来的命令中把 `/path/to/download` 替换成此目录路径，用仓库内的合并脚本还原并自动校验：

```bash
python3 "$PROJECT_ROOT/scripts/pack/merge_file.py" \
  --parts-dir /path/to/download \
  --output "$PROJECT_ROOT/lineage-24.0-source-$SNAPSHOT.tar.xz"
```

分片拆分、校验与合并的完整操作说明见[源码包分片与合并](SOURCE-ARCHIVE.md)。

解压完整源码包：

```bash
mkdir -p "$(dirname "$LINEAGE_ROOT")"
tar -xJf "$PROJECT_ROOT/lineage-24.0-source-$SNAPSHOT.tar.xz" -C "$(dirname "$LINEAGE_ROOT")"
mv -T "$(dirname "$LINEAGE_ROOT")/lineage-24.0-source-$SNAPSHOT" "${LINEAGE_ROOT%/}"
```

### 提权自身脚本并应用补丁（在完成获取源代码两种方式其一之后执行）

```bash
cd "$LINEAGE_ROOT"
mkdir -p scripts/build
cp -a "$PROJECT_ROOT/scripts/build/." scripts/build/
chmod +x scripts/build/*.sh

bash scripts/build/apply_all_patches.sh "$LINEAGE_ROOT"
```

干净源码树应输出 `applied <number> patches from ...`。

## 自定义签名

```bash
cd "$LINEAGE_ROOT"
mkdir -p vendor/lineage-priv
cp -r lineage/scripts/lineage-priv-template vendor/lineage-priv/keys
cd vendor/lineage-priv/keys
./keys.sh
```

## 准备构建环境

进入源码树并加载编译环境：

```bash
cd "$LINEAGE_ROOT"
source build/envsetup.sh
breakfast m5_tab
```

> 输出应包含：
>
> TARGET_PRODUCT=lineage_m5_tab  
> TARGET_BUILD_VARIANT=userdebug  
> OUT_DIR=out

准备工具链和 FIP 缓存（缓存只需解压一次）：

```bash
bash "$PROJECT_ROOT/scripts/build/setup_uboot_toolchain.sh"
export PATH="$HOME/toolchain/bin:$PATH"

mkdir -p "$FIP_CACHE"
tar -xzf "$PROJECT_ROOT/downloads/fip/deadpool_u-boot-aml-fip-fb9edf8d.tar.gz" \
    -C "$FIP_CACHE"
```

## 开始构建

按顺序**逐条**执行：

```bash
cd "$LINEAGE_ROOT"

bash scripts/build/build_final_dtb.sh "$LINEAGE_ROOT"
bash scripts/build/build_uboot_offline.sh "$LINEAGE_ROOT"

make bootimage recoveryimage vendorimage systemimage system_dlkmimage superimage -j"$(nproc)"

sudo -v
bash scripts/build/package_tf_image.sh
```

> **注意**：
> - 以普通用户运行上述命令，不要用 `sudo` 运行整段流程，过程中请保持终端可交互。
> - 全量构建，根据硬件配置情况，可能需要数小时。请耐心等待。

## 校验交付物

```bash
cd "$LINEAGE_ROOT/out/tf-image"
```

目标镜像文件为 `lineage-24.0-m5_tab-tf.img.xz`。接下来请转到[刷写指引](FLASH.md)进行刷机操作。

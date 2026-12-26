# Banana Pi M5 LineageOS Mod

Banana Pi M5 基于 LineageOS 24.0 的补丁集项目，并提供对应的构建脚本和文档。

由 [OpenCode Go](https://opencode.ai/console/go) 的 [DeepSeek V4.1 Flash 1214](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1214) 模型协助开发。

## 目录

- [`patches/`](patches/)：补丁集。
- [`docs/BUILD.md`](docs/BUILD.md)：完整构建文档（含离线工具链和构建配置）。
- [`docs/FLASH.md`](docs/FLASH.md)：TF 卡刷写、Magisk 与 GApps 安装指引。
- [`docs/PATCHES-INFO.md`](docs/PATCHES-INFO.md)：补丁说明文档。
- [`scripts/build/`](scripts/build/)：公开构建流程所需的源码树内脚本。
- [`scripts/pack/`](scripts/pack/)：源码包备份、分片与合并脚本。
- [`manifests/`](manifests/)：固定到 2026-12-21 源码快照的 repo 清单（[`m5-pinned-20261221.xml`](manifests/m5-pinned-20261221.xml) 与裸清单仓库 [`m5-manifests.git`](manifests/m5-manifests.git/)）。
- [`downloads/fip/`](downloads/fip/)：U-Boot 离线构建所需的 FIP 固件仓库备份。

### 仅开发者

- [`docs/PARTITIONS.md`](docs/PARTITIONS.md)：分区布局及重新规划分区大小说明。
- [`docs/SOURCE-ARCHIVE.md`](docs/SOURCE-ARCHIVE.md)：源码包分片、校验与合并操作说明。
- [`docs/MIRRORS.md`](docs/MIRRORS.md)：源码镜像地址配置及失效后的修改方法。

## 发布文件

GitHub Releases 包含分片后的源码树备份：

- `lineage-24.0-source-20261221.tar.xz.part-000` ～ `.part-013`、`lineage-24.0-source-20261221.tar.xz.parts.json`、`SHA256SUMS`：干净源码快照的 1900 MiB 分片及校验文件。

构建说明见 [`docs/BUILD.md`](docs/BUILD.md)，刷写说明见 [`docs/FLASH.md`](docs/FLASH.md)。

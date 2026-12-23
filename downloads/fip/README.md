# FIP 固件仓库备份（2026-12-21）

- 源仓库：`https://github.com/Stricted/deadpool_u-boot.git`
- 分支：`aml-fip`
- 上游源 commit：`fb9edf8d14470dc7c9fef52212c568948fbb524b`
- 备份压缩包：`deadpool_u-boot-aml-fip-fb9edf8d.tar.gz`（71 MB）
- SHA256：`e547f441dcbda7126ba9e0724dd5c4ac986d8ecc1e91a438710be3bd1633cc34`

压缩包内是一个已检出（checked out）的 git 仓库 `deadpool_u-boot/`，包含 `.git`、分支 `aml-fip` 和工作树文件；它是 `hardware/amlogic/u-boot_build/collect-m5_binaries-git-refboard.sh` 所需路径的稀疏镜像：

- `bl2/bin/g12a`
- `bl30/bin/g12a`
- `bl31/bl31_1.3/bin/g12a`
- `fip/`（完整的 FIP 工具/脚本和 g12a 固件）

压缩包内不包含自动生成的说明文档；元数据文件保存在本目录外部（`FIP-REPO-INFO.txt`、`README.md`）。

已使用解压后的检出目录验证过离线 clone 与稀疏检出流程（`GIT_ALLOW_PROTOCOL=file` 和 `url.file://...insteadOf` 重写），全程无需网络。使用方法见 [`docs/BUILD.md`](../../docs/BUILD.md) 和 [`scripts/build/build_uboot_offline.sh`](../../scripts/build/build_uboot_offline.sh)。

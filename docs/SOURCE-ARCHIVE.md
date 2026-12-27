# 源码包处理操作

GitHub Releases 单个附件大小上限为 2 GiB。发布较大的源码归档时，使用 `scripts/pack/` 下的两个通用 Python 脚本进行分片与还原；脚本只依赖 Python 3 标准库，默认分片大小为 1900 MiB。发布到 GitHub Release 时，建议使用 `--chunk-size-bytes 2146009088`（即 `2 GiB - 1440 KiB`），为单个附件上限留出 1440 KiB 余量。

以下命令默认在项目根目录执行；如果不在项目根目录，请把 `scripts/pack/...` 换成实际脚本路径。

## 合并分片（还原完整源码包）

### 1. 准备文件

将 GitHub Release 中的全部分片文件、`.parts.json` 和 `SHA256SUMS` 下载到同一个目录，并确保该目录所在分区有足够空间写出完整归档。

### 2. 合并并校验

```bash
python3 scripts/pack/merge_file.py \
  --parts-dir /path/to/download \
  --output /path/to/lineage-24.0-source-<快照>.tar.xz
```

脚本会读取 `.parts.json`，校验每个分片的大小和 SHA256，再校验合并后的总大小与整包 SHA256；任何一项不匹配都会报错退出。合并结果先写入 `<output>.partial`，成功后再替换为最终文件。

只校验分片而不写出完整归档：

```bash
python3 scripts/pack/merge_file.py \
  --parts-dir /path/to/download \
  --verify-only
```

常用选项：

- `--parts-dir DIR`：分片所在目录（必填）。
- `--output FILE`：合并输出路径；省略时写到当前目录下的归档文件名。
- `--verify-only`：只校验分片与整包 SHA256，不写输出文件。
- `--metadata FILE`：目录内有多个 `*.parts.json` 时手动指定元数据文件。
- `--force`：当输出文件已存在但校验不一致时覆盖；已有文件校验一致会直接成功返回。

合并完成后，按 [`BUILD.md`](BUILD.md) 的说明解压完整源码包即可。

## 拆分源码包（生成 Release 分片）

把完整源码归档拆分为发布分片：

```bash
python3 scripts/pack/split_file.py \
  /path/to/lineage-24.0-source-<快照>.tar.xz \
  --output-dir /path/to/parts
```

脚本按顺序生成：

- `<archive>.part-000`、`.part-001`……：按字节顺序切分的二进制分片，按顺序拼接即可还原原归档。
- `<archive>.parts.json`：记录整包大小/SHA256、分片大小、分片数量和每个分片的 SHA256。
- `SHA256SUMS`：分片文件的 `sha256sum -c` 校验清单。

常用选项：

- `--chunk-size-bytes N`：每片大小（字节）；必须大于 0。发布到 GitHub Release 时建议使用 `2146009088`（`2 GiB - 1440 KiB`）。
- `--chunk-size-mib N`：每片大小（MiB），默认 `1900`；必须大于 0。与 `--chunk-size-bytes` 互斥。
- `--sha256 <HEX>`：指定原归档 SHA256，拆分时顺带校验，不匹配则失败。
- `--force`：覆盖输出目录中已有的同名分片、`.parts.json` 和 `SHA256SUMS`；不加时遇到已有输出会拒绝执行。
- `--output-dir DIR`：分片输出目录（必填）。

拆分过程中如果出错，脚本会清理本次已写出的分片和元数据文件。拆分完成后可单独检查分片：

```bash
cd /path/to/parts
sha256sum -c SHA256SUMS
```

发布时将全部分片、`.parts.json` 和 `SHA256SUMS` 一起上传到 GitHub Release，并在 Release Notes 中说明归档名称、大小、SHA256 和分片信息。

## 注意事项

- 输出目录需要有足够的可用磁盘空间；分片与合并过程不会压缩数据。
- 合并目录中不要放多余的 `<archive>.part-*` 文件，否则脚本会报存在未在元数据中列出的分片。
- 全部分片必须齐全；缺片、分片大小变化或任意一片内容变化都会导致校验失败。
- 下载或上传后建议先执行 `--verify-only` 校验，再进行解压或发布。

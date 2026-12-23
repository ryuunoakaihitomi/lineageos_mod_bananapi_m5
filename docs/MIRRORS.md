# 镜像配置

本项目的联网源码拉取依赖以下镜像地址。如果某个镜像失效、变慢或无法访问，请按下表找到对应配置位置并替换为可用的镜像或上游地址。

| 用途 | 当前地址 | 配置位置 |
|---|---|---|
| `repo` 工具源码 | `https://mirrors.tuna.tsinghua.edu.cn/git/git-repo` | [`docs/BUILD.md`](BUILD.md) 中 `repo init --repo-url=...` |
| AOSP 项目（`aosp` remote） | `https://mirrors.tuna.tsinghua.edu.cn/git/AOSP` | [`manifests/m5-pinned-20261221.xml`](../manifests/m5-pinned-20261221.xml) 的 `<remote name="aosp" fetch="...">` |
| LineageOS 项目（默认 `lineage` remote） | `https://mirrors.tuna.tsinghua.edu.cn/git/lineageOS/` | [`manifests/m5-pinned-20261221.xml`](../manifests/m5-pinned-20261221.xml) 的 `<remote name="lineage" fetch="...">` |
| GitHub 项目（`github` remote） | `https://github.com/` | [`manifests/m5-pinned-20261221.xml`](../manifests/m5-pinned-20261221.xml) 的 `<remote name="github" fetch="...">` |
| TheMuppets 设备厂商仓库（`muppets` remote） | `https://gh-proxy.com/https://github.com/TheMuppets` | [`manifests/m5-pinned-20261221.xml`](../manifests/m5-pinned-20261221.xml) 的 `<remote name="muppets" fetch="...">` |
| TermOnePlus（`termoneplus` remote） | `https://gitlab.com/termapps` | [`manifests/m5-pinned-20261221.xml`](../manifests/m5-pinned-20261221.xml) 的 `<remote name="termoneplus" fetch="...">` |

常见上游地址：

- `repo` 工具官方：`https://gerrit.googlesource.com/git-repo`
- AOSP 官方：`https://android.googlesource.com/`
- LineageOS 官方：`https://github.com/`
- TheMuppets 官方：`https://github.com/TheMuppets`

## 修改清单中的镜像地址

Manifest 中的 `fetch` 地址会与项目 `name` 拼接成实际仓库 URL（例如 `fetch="https://github.com/"` 对应项目 `LineageOS/xxx` 的仓库 `https://github.com/LineageOS/xxx`）。因此替换镜像时要保留正确的基础路径和结尾 `/`，不要改动项目的 `name`、`revision`、`upstream`、`dest-branch` 等字段。

需要修改的文件和对应的 `remote`：

- [`manifests/m5-pinned-20261221.xml`](../manifests/m5-pinned-20261221.xml)：
  - `aosp`：AOSP 平台项目（当前使用 TUNA 的 AOSP 镜像）
  - `lineage`：默认 remote，大部分 LineageOS 项目使用该地址（当前使用 TUNA 的 LineageOS 镜像）
  - `github`：6 个 LineageOS 的 GitHub 项目；如 GitHub 无法访问，可改为可用的 GitHub 镜像/代理基础地址
  - `muppets`：2 个 TheMuppets 设备厂商仓库（当前通过 gh-proxy.com 访问 GitHub）
  - `termoneplus`：TermOnePlus 仓库（当前在 GitLab）
  - `private`：清单声明但当前没有项目使用，可不改

修改 [`manifests/m5-pinned-20261221.xml`](../manifests/m5-pinned-20261221.xml) 后，还需要把它提交到裸清单仓库 [`manifests/m5-manifests.git`](../manifests/m5-manifests.git/)，因为构建文档中的 `repo init` 实际使用的是该仓库指定 commit 中的清单，而不是直接读取单独的文件：

```bash
cd "$PROJECT_ROOT"

TMP_DIR=$(mktemp -d)
git clone manifests/m5-manifests.git "$TMP_DIR/m5-manifests"
cp manifests/m5-pinned-20261221.xml "$TMP_DIR/m5-manifests/m5-pinned-20261221.xml"
cd "$TMP_DIR/m5-manifests"

git add m5-pinned-20261221.xml
git -c user.name="Mirror Maintainer" -c user.email="maintainer@example.com" \
    commit -m "Update source mirrors"

git push origin main
git rev-parse HEAD
```

把最后输出的 commit ID 填回 [`docs/BUILD.md`](BUILD.md) 中“设置环境变量”小节的：

```bash
export MANIFEST_REV=...
```

之后按构建文档重新执行 `repo init` 和 `repo sync` 即可使用新的镜像。

## 修改 `repo` 工具地址

[`docs/BUILD.md`](BUILD.md) 中初始化源码树时使用：

```bash
repo init \
  --repo-url=https://mirrors.tuna.tsinghua.edu.cn/git/git-repo \
  ...
```

如果该 `git-repo` 镜像失效，把 `--repo-url=` 改为 `https://gerrit.googlesource.com/git-repo` 或其它可用的 `git-repo` 镜像地址即可；无需修改清单文件。

# 镜像配置

需要更改镜像地址时，修改下表中的对应位置：

| 用途 | 当前地址 | 修改位置 |
|---|---|---|
| `repo` 工具 | `https://mirrors.bfsu.edu.cn/git/git-repo` | [`docs/BUILD.md`](BUILD.md) 的 `repo init --repo-url=...` |
| AOSP 项目（`aosp`） | `https://mirrors.bfsu.edu.cn/git/AOSP` | [`manifests/m5-pinned-20261228.xml`](../manifests/m5-pinned-20261228.xml) 的 `<remote name="aosp" fetch="...">` |
| LineageOS 项目（`lineage`） | `https://mirrors.bfsu.edu.cn/git/lineageOS/` | [`manifests/m5-pinned-20261228.xml`](../manifests/m5-pinned-20261228.xml) 的 `<remote name="lineage" fetch="...">` |
| GitHub 镜像（`github`） | `https://gh-proxy.com/https://github.com/` | [`manifests/m5-pinned-20261228.xml`](../manifests/m5-pinned-20261228.xml) 的 `<remote name="github" fetch="...">` |
| TheMuppets（`muppets`） | `https://gh-proxy.com/https://github.com/TheMuppets` | [`manifests/m5-pinned-20261228.xml`](../manifests/m5-pinned-20261228.xml) 的 `<remote name="muppets" fetch="...">` |
| TermOnePlus（`termoneplus`） | `https://gitlab.com/termapps` | [`manifests/m5-pinned-20261228.xml`](../manifests/m5-pinned-20261228.xml) 的 `<remote name="termoneplus" fetch="...">` |

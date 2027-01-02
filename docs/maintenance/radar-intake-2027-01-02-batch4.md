# 雷达收录审核 · 2027-01-02 第四批

专用第一方发行适配，不将任意 AltStore JSON 直接导入目录。

| 应用 | 版本 / build | iOS | 大小 | SHA-256 |
|---|---|---|---|---|
| [LemoNX](https://ltchipotle.codeberg.page/LemoNX.Binaries/source.json) | 2026.12.30 / 465 | 17.0 | 139978228 | `c32c4bfd43c92c9d45a0f4626a0dc4a38f8bf8088b86eb5b45e556a4bc023028` |
| [BuildBox](https://mikevillarroel.github.io/mikebuilds-source/source.json) | 2.3.0 / 487 | 18.0 | 29946650 | `1c13bbfc8499c5d9dedbd793aef24a0c28676e5fd3de5932748884cb6cc5aa6d` |

- [雷达第 3 轮](https://github.com/laincat/AltStore/actions/runs/53286517539) 完整验证两包内容。报告 artifact 18460684447 的 ZIP SHA-256 为 `701202925a0575240e304d93a3f4c3d6c27392db2f072c0bd411727ae9195556`。LemoNX 的本地 Codeberg 访问返回 HTTP 503，初始条目使用该已验证远端完整包证据，生成器后续独立核对第一方源与实际 IPA；图标暂用订阅源标识。
- BuildBox 独立本地整包复核通过；锁定作者 Git 提交 `73b40c53ac4405ccf2cf235952de5e2c63bd41b8`，Git blob `3be2f77f3ea0547d670d0f72c91986993846da33`，另核对实际 SHA-256，不直接提供 mutable main URL。
- 仅接受两个明确的源 URL、仓库、Bundle ID 和发行文件路径。校验完整大小/摘要、iPhoneOS 平台及实际版本信息。Codeberg 可用强 ETag 复核；Git raw 使用固定 commit 与 blob。BuildBox 若切回同作者 GitHub Release，也必须有正式发行与权威摘要，不接收第三方 URL。
- 回归覆盖首次成功后的传输失败、新版摘要不合格、旧 URL 内容冲突时停止发布、Git blob 固定及身份恢复。现有 166 项保持原样；这两个非 GitHub Release 路径由通常的 Actions 全量刷新维护，不依赖 Worker。
- Decryptonite 涉及 Apple ID、配对数据和应用解密，尽管完整 IPA 已核验，仍待进一步确认账户安全及合法授权边界。未进行真实账户/凭据、签名、安装或功能测试。

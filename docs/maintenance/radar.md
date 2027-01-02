# IPA 候选发现雷达

[维护索引](README.md) · [雷达运行记录与报告](https://github.com/laincat/AltStore/actions/workflows/ipa-radar.yml) · [收录门禁](intake.md)

雷达与正式订阅分离：每六小时或手动触发发现新仓库，读 GitHub Releases、读取已知作者软件源的候选线索。**仅输出 Markdown 运行摘要和 JSON artifact，不修改 apps.json、不提交议题、不自动发布 IPA。** 维护者可以用现有收录流程处理已审核条目。

## 发现来源

- GitHub 仓库查询：IPA、sideloading、iOS Swift 以及 IPA/iOS 名称简介，每次每组最多 25 个；排除已归档、私有或禁用项目，按已有目录与配置仓库去重。
- AltGallery：只提取指向 GitHub 官方 Release 的仓库地址，发行与包元数据重新向官方 API 核验，不复用第三方 Bundle ID。
- [LemoNX 官方源](https://ltchipotle.codeberg.page/LemoNX.Binaries/source.json)：只接受其作者在 Codeberg 的独立 Release 仓库路径，记为作者源证据，不把网页索引等同 GitHub Release。
- [MikeBuildsApps](https://mikevillarroel.github.io/mikebuilds-source/source.json)：只接受该作者的 GitHub Release URI，并独立核验标签、文件名、大小及包信息；BuildBox 作者 raw 发布路径绑定到 GitHub 主线的固定提交与 Git blob，核验同一文件的大小、Git blob 哈希和实际 SHA-256，不冒充 Release。

显式作者源优先核验；GitHub 候选按最近未核验时间轮换，并综合 Stars、新鲜度、上期七日 Stars 增长和来源交叉信息排序。保存 14 日 Stars 历史与已检查时间，通过前一轮成功报告继承。任何搜索、源读取或探测失败都明确标记，不据此删除现有目录内容。

## 审核状态

- `digest_verified`：大小和发布方 SHA-256 经完整文件读回一致，并解析了同一文件中的主 App Info.plist。
- `blob_verified`：作者仓库 raw 文件已绑定不可变提交，并完成 Git blob 哈希和完整文件大小校验；同时计算 SHA-256（不是发布方预先声明的 SHA-256）。
- `metadata_verified`：用严格 Range 读取同一资产，核对大小和 Info.plist 所声明的真实 Bundle ID、版本、构建、最低系统，并要求明确 iPhone/iPad 平台；未完成全文件哈希，不可把声明的摘要称为读回校验。
- `bundle_conflict`、`already_catalogued`：与现有目录或其他候选冲突、已收录。
- `pending`、`rejected`、`no_ipa`、`excluded`：暂不可核验、证据不符、无合适 IPA 或不适合候选。

按资产区分不同版本和构建，排除明显 tvOS、macOS、watchOS、visionOS、模拟器、debug 包；不会依赖文件后缀就认定可安装。单文件完整哈希上限 160 MiB、本轮总预算 384 MiB；大包或缺少官方摘要仅做元数据探测，供后续针对性审核。不执行 IPA、不要签名或输入账号；元数据/哈希通过不保证代码安全、版权归属、签名能力和真机运行，仍需审核授权、来源与包变体。

```sh
python -m unittest discover -s tests -p 'test_ipa_radar.py' -v
python tools/ipa_radar.py --limit 12 --out /tmp/ipa-radar
```

GitHub Token 可用于公开 API 的查询配额，权限只读，不发送到发布资产或第三方源。报告为独立 artifact（30 日保留）；不会触发发布流程或部署 Worker。

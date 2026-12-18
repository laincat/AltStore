# 安装注意事项

[安装与使用](README.md) · [应用索引](../apps/README.md) · [首页](../../README.md)

- **签名与扩展**。免费 Apple ID 通常只能同时侧载三个应用，签名有效期为七天。多数 IPA 需由用户签名，SideStore 可续签。EhPanda 的分享扩展和 PicaX 的 Widget 会额外占用 App ID。源中 PicaX 使用不含 Watch 组件的 `PicaX-unsigned.ipa`。各版本最低系统见[应用索引](../apps/README.md)。
- **Recon Bolt Revived**。总源和「工具与其他」提供小组件版，占用两个 App ID。需要节省一个 App ID 时，可从上游手动选择 `NoWidgets`。两个包的 Bundle ID 和版本相同。[上游发行](https://github.com/TMaume/Recon-Bolt-Revived/releases)
- **Venera 系阅读器**。VeneraX、Venera Prime、VeneraNext 和 Venera-SSR 的 Bundle ID 各异，可同时安装。Venera-SSR 的 iOS IPA 为标准版，配有图像增强和 OCR 等功能。[ACG 与阅读](../apps/acg.md)
- **HGhubX**。2.x 使用 `com.hghubx.app`，升级时不会覆盖使用 `com.hghub.huangguo` 的旧应用。[影视与视频](../apps/video.md)
- **分类迁移**。原分类地址和标识继续有效。原 ACG 的通用视频与音乐分别去了「影视与视频」「音乐」，原工具源的社交应用去了「社交与通讯」，UTM 从游戏移至「工具与其他」。[订阅入口](../../README.md#添加订阅)

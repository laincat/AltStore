# 上游数据与校验

[维护索引](README.md) · [客户端选版](../usage/versions.md) · [首页](../../README.md)

应用包内的 Bundle ID、版本、构建、最低系统和响应总字节数写入订阅。GitHub 标签单独保存为 `releaseTag`，同仓库的不同应用先按配置分离，再逐包校验 Bundle ID。上游提供摘要时保存资产摘要；One 及带 SHA-256 的 AltStore 官方 IPA 同时核对完整字节与摘要。其他大包使用 HTTP Range 读取 ZIP 中央目录和主应用的 `Info.plist`。

HTTPS 使用系统 CA 与主机名校验，GitHub 授权只发给 API 并拒绝认证请求重定向。Range 响应必须匹配请求区间和长度。缓存绑定资产 ID、`updated_at`、大小和摘要，旧的 URL 缓存会重新探测。没有可验证身份的资产需要重新探测，离线时可保留已验记录。

图标优先使用应用配置中的资源，验证失败时回退到上游仓库头像。源图标使用维护者的 GitHub 头像。Venera 家族使用各自的应用图标来源。

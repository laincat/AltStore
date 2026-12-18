# 应用收录

[维护索引](README.md) · [提交收录请求](https://github.com/laincat/AltStore/issues/new?template=app-request.yml) · [首页](../../README.md)

必填应用名称、上游仓库、Bundle ID、分类和简介。可填 IPA 文件名规则、最低系统和图标。维护者加上 `收录请求` 后，自动化验证上游资产，按 Bundle ID 去重，把配置写入 `tools/apps_upstream.py` 并执行构建、订阅校验和离线测试。成功后提交 `main`、回复版本和订阅链接，并关闭 issue。共用仓库的独立包可用不同 Bundle ID 和匹配规则分别收录。

- `待补充信息` 表示缺少有效信息或可用 IPA。补齐后重新加 `收录请求`。
- `自动收录失败` 表示门禁失败并回滚。按评论摘要修正，再加 `收录请求`。
- `已收录` 表示已合并目录。调整分类或说明可另提变更。

相同 issue 串行运行，机器人自加结果标签和评论不会触发重复收录。`main` 发生推送冲突时，流水线基于新主线重跑门禁并重试一次。

```bash
python tools/auto_intake.py --body-file /tmp/issue.md --dry-run --offline
python tools/auto_intake.py --body-file /tmp/issue.md --dry-run --force-new
python tools/auto_intake.py --issue-number 7 --dry-run --check-assets
```

前两条可检查生成配置，最后一条会核查上游资产并使用 `GH_TOKEN`。`tests/fixtures/issue7.md` 保留 PixAP 的实际请求案例。

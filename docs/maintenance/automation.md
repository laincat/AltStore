# 自动更新与发布

[维护索引](README.md) · [首页](../../README.md)

GitHub Actions 每小时安排 :07、:27、:47 三个 UTC 槽位，也接受手动触发和 `upstream-release` 派发。GitHub 的仓库间 Release 事件不互通，且定时可能延迟或漏跑。2026-12-08 的 24 小时观察中，只有四轮定时真正启动，最长空档 14.4 小时。

`altstore-upstream-watch` 每五分钟检查三路上游。AltStore 按仓库批查发行与资产（每轮最多 10 批、每批 12 仓；超过 120 仓时按 5 分钟时段均衡轮换，不影响 Actions 的全量刷新），并用官方订阅跟踪 AltStore、Delta、One，用作者站点跟踪 AvPlay。GeoIP 和 Rules 检查各自公开列表中的 URL 与 HTTP 校验头。出现候选变化时派发，真正的 IPA 选择和验证由生成器完成。对无上游变化且陈旧的目标，按 90、120、180、240 分钟退避补发。超过 20 分钟未启动的排队运行允许补发，进行中的运行继续等待。

Actions 在同一检出上跑离线回归、生成七份订阅、校验结构并模拟三个客户端。`main` 前进时停止发布旧结果。订阅变化时，GitHub 的固定 `latest` 标签只从预期的祖先提交推进到产物提交，Release 仅覆盖内容变化的附件。CNB 通过 `CNB_USER`、`CNB_TOKEN` 同步已提交的文件和 Release。GitHub Actions 日志和 job summary 会报告 `apps.json` 的年龄，达到 90 分钟时提示维护者检查。

## Worker 部署

`watch/` 的测试用 `npm ci --ignore-scripts`、`npm test`，打包验证用 `npx wrangler deploy --dry-run --outdir .wrangler/dry-run`。发布代码后需独立部署 `watch/` 中的 Worker。部署前核对 Cloudflare 账号、原实例和 `STATE`、`GITHUB_TOKEN` 绑定。GitHub token 仅发给 GitHub API。部署后通过 Worker 日志和定时运行确认，避免访问会触发派发的请求入口。

Workers 免费版单轮 50 个子请求，重定向也占额度。生产样本的三路请求和同轮补发的预算应分别复核。KV 保存已观察状态和退避，暂时缺失后再出现的已观察资产可去重。

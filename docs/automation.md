# 自动更新

`.github/workflows/update-source.yml` 配置成**每小时查三次**上游（:07 / :27 / :47），但 cron 实际大半会被丢掉 —— **真正保证每 5 分钟一轮的是 `watch/` 里的 Worker**（见下）。也可以随时手动触发：Actions → 更新 SideStore 源 → Run workflow。

> ⚠️ GitHub 的定时任务是 **best-effort**，不是保证：实测会迟到几分钟，负载高时还会直接丢掉这一轮，而且**频率越高丢得越多**（对照实测：每天一次 100% 准点、每小时基本不漏、10 分钟粒度只跑到约一半）。
> 丢一轮不影响结果——下一轮会补上，所以实际延迟通常 15~40 分钟，偶发更长。
> 2026-12-07 实测到更糟的情况：**11:26 之后整整 6 小时没有任何 schedule 运行启动，`repository_dispatch` 打进去的那次也卡在 `queued`、连取消都被拒**（API 回 “has not been queued yet”）。所以现在每小时是三个错开的槽位而不是一个：一个槽位被吞掉，20 分钟后还有下一次。
> 2026-12-08 复核：**三个槽位照样大半被丢**（24 小时里只跑出 4 次），槽位数不解决问题，见本文末「cron 只能算抽奖」。
> 另：**新建的工作流，cron 要先被 GitHub「认领」**。本仓库实测：cron 变更后 **4 小时 48 分**才跑出第一次定时；推一个默认分支上的提交能有效催熟。这期间配置是对的，**别反复改表达式 —— 每改一次，认领倒计时就重置一次**。

每轮做的事：

```
检查上游 Release（--refresh） → 重新生成 apps.json → verify_source.py 结构校验
  → split_sources.py 生成并校验 ACG、游戏、其他三个分类源
  → 总源与分类源跑 SideStore / LiveContainer 解析模拟
  → 有变更才提交 → 更新 GitHub Release 附件 → 同步 CNB 分支与 Release
```

- 单次实测约 **12 秒**，公开仓库的 Actions 分钟数免费不限量
- 只在检测到真实变更时才产生提交，没有新版本就不动；没变更时日志会显式打出 `apps.json 本次未变；源最后更新于 N 分钟前`
- 每轮最后一律跑一遍 **源新鲜度自检**（任何触发都跑）：量一次 `apps.json` 的实际年龄，**≥90 分钟**就在 job summary 里写一条 ⚠️、并在日志里打一条 `::warning::`。它不解决调度不可靠，但保证「Worker 停摆」不会被一片绿色的运行记录盖住 —— 打开 Actions 就能看到源已经旧了
- Releases 页那个 `latest` 是**固定 tag 滚动覆盖**的：只在内容变化时重传，永远只留**一个** release。之所以不做成「一次更新一个 tag」，是因为这条流水线每小时跑一轮 —— 那样一天就是 24 个 tag
- **校验不通过就不提交**：宁可这轮不动，也不把一个结构坏掉的源推上去（某个 app 的 `releases` 变成空数组时，SideStore 会整体解码失败、整个源都加载不了）
- 某个仓库抓取失败时会**沿用上一次生成的数据**，不会把那个应用从源里抹掉
- 同步到 cnb.cool 需要仓库里配好 `CNB_TOKEN` 与 `CNB_USER` 两个 Secrets；没配就自动跳过，只更新本仓库
- 有变化时同时刷新 README 的应用清单，并把这一轮的版本变化追加到 [Changelog.md](Changelog.md)

## 为什么是轮询，不是「上游发版就触发」

想做到「上游一发版立刻同步」，需要在别的仓库发生 release 事件时触发本仓库的工作流。**GitHub 做不到这件事**：release 事件只在事件发生的那一个仓库里触发工作流，跨仓库收不到；官方给外部事件准备的机制是 `repository_dispatch`，但那需要上游主动往我们的 API 发请求——而给别人的仓库配 webhook，得先有那个仓库的管理权限。

所以现实可行的就是短间隔轮询。按官方文档，定时任务最短只能 5 分钟一次，且负载高时会被延迟、甚至丢弃排队中的任务（整点前后最严重，所以这里错开了整点）。对轮询来说偶尔丢一轮无所谓，下一轮会补上。

想更快的话，`watch/` 下有一个 Cloudflare Worker（`altstore-upstream-watch`），每 5 分钟检查一次上游，**上游版本真的变了就**通过 `repository_dispatch`（事件类型 `upstream-release`）触发对应仓库的流水线；上游没动但源本身陈旧超过 90 分钟时也会补一次（自愈，见下）。它同时盯三个仓库：

| 目标 | 判断依据 |
|---|---|
| AltStore | 批量观察最近 12 个发行中各前 50 个附件，另查 nightly 和小果影视的滚动标签。使用校验值或附件标识去重；One 和 AvPlay 查官方来源。生成器核验包内版本，Worker 只判断是否值得重跑。 |
| GeoIP | `config.json` 里列出的公开 IP 数据源，比对 `ETag` / `Last-Modified` |
| Rules | `source-status.json` 里列出的规则源，比对 `ETag` / `Last-Modified` |

- **额度**：Workers 免费版每次调用最多 50 个子请求。AltStore 每批查 12 个仓库。GeoIP 和 Rules 各探测至多 12 个地址。
- **状态**：KV 里按目标记一份上次的签名，首轮只写基线；记录已观察资产，暂时缺失的资产重新出现时不会重复派发，流水线正在运行时延后处理。GitHub 授权头仅发送给 GitHub API。
- **凭据**：GitHub token 只存在 Worker 的 secret（`GITHUB_TOKEN`）；`repository_dispatch` 只要 Contents 写权限，不需要 Actions 权限。
- **自愈（2026-12-08 加）**：一次派发丢了不该代价 5 小时。现在 Worker 有两条冗余：
  1. **卡死的运行不算“正在跑”**：`queued` 超过 20 分钟还没启动的 run 视为 GitHub 侧故障，不再阻塞重发（只有真正 `in_progress` 的才等）。
  2. **陈旧重发**：上游没有新版本，但发布出去的源（`apps.json` 最后提交、Release 附件上传时间、上一次成功运行的完成时间，取最新）已经超过 **90 分钟**没动，就再派发一次，让流水线重跑确认。连续重发按 **90 → 120 → 180 → 240 分钟**退避，避免刷爆；真实版本变化会把退避重置。

     > 上面这 90 分钟阈值也就是**单次卡死 / 单次派发丢失的滞后上界**：90 分（阈值）+ ≤5 分（Worker 每轮间隔）+ 约 2 分（一次运行）≈ **90–100 分钟**。
     > ⚠️ 这个数字是**从代码推出来的，不是实测** —— 2026-12-08 上线后 13 小时实测最大滞后只有 **4.1 分钟**，stale 补发一次都没触发过（源的陈旧度始终 <6 分钟，够不到阈值）。别把它当实测结论引用。
- **维护**：`cd watch && npx wrangler deploy`；看日志 `npx wrangler tail`；直接访问部署地址会立即跑一轮并返回每个目标的结果（含 `stale` 分钟数与 `reason`）。改完 Worker 源码必须重新 `deploy` 才生效 —— 推送仓库不会自动部署。
- **cron 只能算抽奖，不是兜底**：2026-12-08 实测 24 小时里只有 **4 次** schedule 真正启动（01:51 / 11:57 / 12:22 / 13:06 UTC，没有一个落在配置的 :07 / :27 / :47），12-07 11:26 → 12-08 01:51 之间整整 **14.4 小时**没有一次。结论：**订阅新鲜度实际上完全依赖 Worker 每 5 分钟的那一轮，Worker 是单一依赖**。它停摆时没有任何步骤会报错，唯一能发现问题的就是上一节那个「源新鲜度自检」——而那需要有人打开 Actions 去看。想靠加槽位来兜底没用，越密丢得越多。

### Worker 的部署（改完源码必须重新部署）

**推送仓库不会部署 Worker。** 2026-12-08 这次的自愈逻辑只改了源码，开关仍然是线上旧版本 —— 需要人工跑一次部署才真正生效（部署需要 Cloudflare 账号，别在 CI 里代跑）。

```bash
cd watch
npm test                                     # 离线单测（node:test，不需要网络与凭据）
npx wrangler deploy --dry-run --outdir .wrangler/dry-run   # 只打包，确认能构建
npx wrangler login                           # 首次：浏览器授权 Cloudflare 账号
npx wrangler deploy                          # 真正上线
npx wrangler tail                            # 看几分钟日志，应出现每 5 分钟一轮
```

- 部署后确认：`curl -s https://altstore-upstream-watch.<你的子域>.workers.dev` 会立即跑一轮并返回 JSON；关注 `results[].stale`（源已陈旧多少分钟）、`reason`（`changed` / `stuck-run` / `stale`）。
- 控制台方式：Cloudflare Dashboard → Workers & Pages → `altstore-upstream-watch` → 右上 `Edit code`，把 `watch/src/index.js` 全量粘进去 → `Deploy`；KV 绑定 `STATE` 与 `GITHUB_TOKEN` secret 已在配置里，不用再建。
- KV 里多了一个 `nudge:<目标>` 键（退避阶梯），旧版本 Worker 读不到也不受影响；回滚只需重新部署旧源码。

> 为什么不用 cnb.cool 自带的定时构建：CNB 免费额度只有 160 核时/月，且构建前要预冻结 5 分钟（0.08 核时），额度见底时**所有构建**都会在 Prepare 阶段失败（2026-09 就被 `laincat/Rules` 一个仓库烧光了）。GitHub 公开仓库的 Actions 分钟数免费不限量，且 runner 原生直连 GitHub Release，不需要任何镜像代理。

## 仓库自身的依赖更新（Dependabot）

这个仓库的根目录**没有任何传统依赖** —— `tools/` 下的脚本 import 全部来自 Python 标准库，也没有 `requirements.txt` / `pyproject.toml`。仓库里唯一有依赖图的地方是 `watch/`：Cloudflare Worker 的 `wrangler`（连同它下面的 workerd 与 miniflare），靠 `watch/package-lock.json` 钉住。其余的依赖就是流水线用的那几个 Action。

`.github/dependabot.yml` 因此配了两个生态：`github-actions`，以及从 2026-12-09 起覆盖 `/watch` 的 `npm`。两者都是每天 09:00（北京时间）检查一次，minor + patch 合并成一个 PR，**major 单独开**（这条流水线负责发布源文件，major 升级可能改行为，要单独看清再合）。

Action 已固定到完整 commit SHA（保留版本注释）；Dependabot 每日提出更新，patch/minor 仅在对应提交验证通过后自动合并，major 单独审核。生成与发布前会在同一 checkout 上执行离线回归测试、结构校验和客户端模拟；`watch/` 的离线单测（`npm ci --ignore-scripts` + `npm test`）也在 `Dependency validation` 里跑，所以新纳入的 npm PR 一样要过测试才会被合。

**本仓的 Dependabot PR 由 validated-merge 在 validation 绿后自动合**（`.github/workflows/dependabot-auto-merge.yml` + `.github/scripts/dependabot_merge.py`）。说清楚这条路径是什么：自动合并只在验证通过之后发生，不是无门槛自动合并。VeneraCat 家族（Core / Sources / Nekophage / Nekularity / nsgo-pilot）一律人工合并。

## 网络与缓存安全

- 所有 HTTPS 使用系统 CA 与主机名校验；不修改全局 SSL 上下文，不回退公共 GitHub 代理。
- GitHub token 仅发送到 `https://api.github.com`；携带认证的请求拒绝全部重定向，普通资源禁止降级 HTTP。
- IPA Range 必须返回精确的 206、Content-Range 和响应长度；单次最多 8 MiB，IPA 总长上限 8 GiB，Info.plist 压缩与展开均最多 2 MiB。ZIP64、多卷 ZIP、不支持的压缩算法和损坏 CRC 会失败并保留上一版条目。
- IPA 探测缓存绑定资产 ID、updated_at、size、digest；旧的仅 URL 缓存会重新探测。`--refresh` 重新抓取发布和资产身份；`--reprobe` 强制探测。缺少资产身份时不永久缓存。
- 完整发布时间用于排序，再按版本和构建号确定顺序；BETA 标记按完整发布身份判断，不能只比较版本号。
- 如果曾在旧脚本中使用 GitHub token 且触发公共代理回退，应自行检查相关 token 的历史使用与撤销需求。本次代码修复不更改凭据或账号设置。

离线测试：`python -m unittest discover -s tests -v`，再运行 `.github/scripts` 的合并门禁测试。测试使用模拟网络和虚拟 token，不访问真实凭据。

## 自动收录（收录请求 issue）

`.github/workflows/auto-intake.yml` 把「手工收录一个应用」这件事自动化了。触发条件只有一条：**issue 上带着 `收录请求` label**。

```
issue（opened / labeled，且带 收录请求）
  → 解析正文（必填：应用名称 / 上游仓库 / Bundle ID / 分类 / 简介；可选：IPA 匹配规则 / 最低系统 / 图标）
  → 严校验：owner/repo 正则、地址必须 https、Bundle ID 形态、正则必须能编译且只指向 .ipa
  → 缺必填项、分类无法识别、或没有可用 .ipa 资产：只评论 + 待补充信息，issue 保持 open
  → 核对上游 Release 里真的有匹配的 .ipa 资产
  → 写进 tools/apps_upstream.py（游戏、模拟器和游戏启动器进 apps-games.json；漫画、影音、音乐或正文指定 apps-acg.json 的非游戏条目写入 ACG_AND_VIDEO；工具和其他应用进 apps-other.json）
  → 完整门禁：build_source --refresh → verify_source --min-apps auto → split_sources → render_docs
                → 总源和三个分类源各跑 simulate_client --client both → tests → .github/scripts → compileall → git diff --check
  → 全绿：提交并 push main → 评论致谢（应用名 / Bundle ID / 版本 / 最低系统 / 归类 / 订阅链接）→ 加 已收录 → 关闭
  → 任何一步失败：git checkout -- . 回滚 → 评论错误摘要（凭据已抹掉）→ 加 自动收录失败 → issue 保持 open
```

### 门禁为什么是 label

* 没打 label 的 issue **不会**被读、被改、被评论；模板也故意不自动加这个 label，否则任何人都能让流水线往默认分支写提交。
* 分类与简介是必填项：缺了不会静默落到 `utilities`，也不会拿一句话凑描述 —— 分类决定进哪份订阅，猜错比让人补一次更贵。
* 触发事件限定 `opened` / `labeled`，且 `labeled` 只认「加上的正好是 `收录请求`」。脚本自己加的 `待补充信息` / `已收录` / `自动收录失败`、以及它自己的评论，都不会再喊起流水线。
* 同一个 issue 用 `concurrency` 串行，不同 issue 互不阻塞。

### 人工介入

| label | 脚本做了什么 | 人做什么 |
|---|---|---|
| `待补充信息` | 只评论缺什么/哪里不合法（缺分类或简介、分类无法识别也走这里），issue 保持 open，工作树没动 | 补齐正文，重新加一次 `收录请求` |
| `自动收录失败` | 已回滚，评论失败步骤与输出尾部 | 按摘要修 issue 正文（多数是 Bundle ID 或 IPA 规则写错），重新加 label |
| `已收录` | 已推送到 `main` 并关闭 issue | 无需操作；想调分类/副标题/主题色就再提一个小 PR |

脚本每次开始处理时会先摘掉旧的 `待补充信息` / `自动收录失败`，所以重试不需要人工清理。

### 重名与去重

* 同一个上游仓库已在目录里（`tools/apps_upstream.py` 或 `tools/build_source.py` 的 `repo` 字段）时**不重复写入**，只评论「已收录 + 版本 + 订阅链接」并关闭。
* 同一仓库下的另一个独立应用（不同 Bundle ID）属于新条目，照常收录。

### 推送冲突

`main` 在门禁期间被别的提交推进时，推送会被拒。脚本会 `fetch` → 把工作树重置到新的 `origin/main` → **重新写条目、重跑整套门禁** → 再推一次；只重试一次，仍失败就回滚并评论 `自动收录失败`。

### 本地试用

```bash
# 只看它会生成什么、会不会判成「已收录」，完全不写文件、不联网
python tools/auto_intake.py --body-file /tmp/issue.md --dry-run --offline

# 对已收录的 issue 也走一遍「如果现在重新生成」，并和现有条目对照
python tools/auto_intake.py --body-file /tmp/issue.md --dry-run --force-new

# 需要时再核对上游资产（要 GH_TOKEN）
python tools/auto_intake.py --issue-number 7 --dry-run --check-assets
```

`tests/fixtures/issue7.md` 是 #7 的真实正文（当时没写分类/简介），`tests/test_auto_intake.py` 里同时覆盖「原样 → 需要补充」与「补齐后 → 正常生成」两条路径。

`--dry-run` 的对照输出里，`✗` 是关键字段差异（Bundle ID / repo / 名称 / 图标 / asset 行为），必须为空；`~` 是 `category`、`subtitle`、`tintColor`、`description` 这些脚本给的默认值，维护者可以按喜好微调。

## 手动更新

```bash
# 本地跑（需要 Python 3.8+，只用标准库）
python tools/build_source.py --refresh      # 重新抓上游
python tools/verify_source.py --min-apps 30  # 校验（数字取「等于当前应用数」）
python tools/render_docs.py                  # 刷新 README 清单并记录 Changelog
```

# Contributing to backlink-radar

English below 中文.

## 两种 Issue + 一条人工 PR 通道

**候选建议（不用实测也可以提）：** 用 [New site suggestion 模板](https://github.com/jiusanzhou/backlink-radar/issues/new?template=new-site.yml)，填域名、提交入口、类型、费用、注册门槛。未实测建议只进入 `data/candidates.csv`，不代表 live backlink。

**实测报告：** 用 [Measured report 模板](https://github.com/jiusanzhou/backlink-radar/issues/new?template=measured-report.yml) 报告一次真实、手动的单站提交或复测。`live` 必须有公开 evidence URL 和实测 `rel`；`submitted` 必须有真实回执或确认说明；`dead` 必须说明失败原因。分数不接受手工填写，由 `scripts/score.py` 复算。

两种 Issue 的生命周期相同：

1. CI 立即离线校验并更新一条评论。通过只表示字段和数据合同有效，**不等于证据审核通过**。
2. 维护者打开证据核查后，添加 `ready-to-intake`。只有这个标签事件（或仍带该标签的人工重试）能生成自动化分支和 PR。
3. Issue 编辑会撤销尚未执行的审核标签，必须重新审核。已有自动化 PR 不会被后续编辑自动刷新，需先由维护者处理旧 PR。
4. 实测 PR 在同一次变更中添加/更新 `data/backlinks.csv` 并删除同 host 候选；不同 `target_site` 的 host 冲突会被拒绝。完全重复的报告不会创建空 PR。
5. 维护者审查 PR 中的证据链接和准确 diff 后人工合并。没有自动批准、自动合并或直接写入实测 main 的通道。

自动化只解析 Issue、校验数据、复算分数并生成 CSV/README/公开快照 PR；**不会执行真实外链提交，不会批量操作，也不会处理验证码**。

仍可直接发人工 PR（要求同样的实测证据）。规则如下——

## 核心原则：实测，不是转抄

这个仓库的价值 = 每一行数据都经过真实提交验证。所以：

1. **贡献一个新站点 = 你真的去提交过**。附上你的提交结果（成功 / 待审 / 被拒 / 跳过及原因）。
2. **禁止搬运其他清单的数据**，尤其是无许可证仓库的列表。别人的数据没有你的提交记录，也不干净。
3. **rel 必须是实测值**：等你的条目 live 后，在目标页面上检查指向你站点的 `<a>` 标签，记录 `dofollow`（无 nofollow）或 `nofollow`。只写站点宣称的策略时，必须在 notes 里注明依据。

## 每行必须提供的证据

| 字段 | 证据要求 |
|---|---|
| `verified_date` | 你实测当天日期（YYYY-MM-DD） |
| `status` | submitted：提交回执（截图或确认页）；live：evidence_url 必填；dead：notes 说明原因 |
| `rel` | live 条目必须附目标页 URL；如只测了站点文档，notes 注明 |
| `fee` / `login` | 提交流程里实际遇到的（付费墙、注册墙都要如实记） |
| `submit_url` | 直接可用的提交入口链接 |

无证据的 PR 不合并。证据不足时我们会请你补测，而不是猜。

## 提交纪律（硬性要求）

- **手动提交，逐个进行，节奏拉开**。一天怼十几个目录不是这个项目的用法，也会害了你的域名。
- **需要注册或付费的站，跳过并如实记录**（`login=account` 或 `fee=paid`），不要为了凑数硬交。
- **不写脚本批量提交**。这个仓库的工具只做数据校验、评分、表格生成和只读预筛，绝不自动提交。

## 技术要求

- 新行加在 `data/backlinks.csv`，按表头顺序，`score` 先按公式估填，维护者会跑 `score.py --check` 复算。
- 跑一遍：

```bash
python3 scripts/score.py --check   # 分数与公式一致
python3 scripts/validate.py        # schema、枚举和跨文件完整性
python3 scripts/render.py           # 重新生成 README 表格并提交
python3 scripts/export_site_data.py # 重新生成公开快照
python3 -m unittest discover -s tests -p 'test_*.py' -v  # 离线回归测试
```

维护者本地复现 Issue 校验（示例时间需替换为 Issue 的真实 `createdAt`）：

```bash
gh issue view 42 --json body -q .body > /tmp/backlink-radar-42.md
python3 scripts/intake.py validate --kind candidate --body /tmp/backlink-radar-42.md \
  --issue 42 --created-at 2026-12-26T00:00:00Z --result /tmp/backlink-radar-42-result.json
```

`prepare` 还会要求 `--expected-body-sha256` 和独立的 `--output-dir`，用于在隔离目录生成并验证 payload，不修改源 CSV。发布后在首次远端验收前，维护者需一次性确认/创建 `site-suggestion`、`measured-report` 和 `ready-to-intake` 三个标签；失败时可在确认标签仍存在后，从 Actions 手动重试 `issue-intake`。

- PR 里同时包含 CSV 变更 + render.py 重新生成的 README 表格及公开快照。README 表格手改会被 `render.py --check` 打回。

- 一行一个 host；同一站点状态更新时改原行，不要加重复行。

---

## Core principle: measured, not copied

The value of this repo = every row is backed by a real submission. Therefore:

1. **Contributing a new site means you actually submitted to it** — include your outcome (accepted / pending / rejected / skipped and why).
2. **Do not copy data from other lists**, especially unlicensed repos. Someone else's list has no submission record of yours and unclear licensing. (Candidate host names from unlicensed sources are kept in `data/candidates.csv` for internal measurement only, with their measured fields stripped.)
3. **rel must be measured**: once your entry is live, inspect the `<a>` tag pointing to your site on the target page and record `dofollow` (no nofollow) or `nofollow`. If you only verified the site's stated policy, say so in notes.

## Two Issue forms + the manual PR channel

**Candidate suggestion (no measurement required):** use the [New site suggestion template](https://github.com/jiusanzhou/backlink-radar/issues/new?template=new-site.yml) for host, submit URL, category, fee, and login barrier. Unmeasured suggestions enter only `data/candidates.csv`; they are not live-backlink evidence.

**Measured report:** use the [Measured report template](https://github.com/jiusanzhou/backlink-radar/issues/new?template=measured-report.yml) for a real, manual, single-site submission or recheck. `live` requires a public evidence URL and measured `rel`; `submitted` requires real receipt details; `dead` requires the measured failure reason. Scores are recomputed by `scripts/score.py`, never accepted from the Issue.

Both forms follow the same lifecycle:

1. CI validates offline and upserts one comment. Validation proves the data contract, **not the authenticity of the evidence**.
2. A maintainer inspects the evidence and applies `ready-to-intake`. Only that label event, or a manual retry while the label remains, can prepare an automation branch and PR.
3. Editing an Issue revokes an unexecuted approval and requires fresh review. Existing PRs are never automatically refreshed by later edits and must be handled by a maintainer first.
4. A measured PR adds/updates `data/backlinks.csv` and removes the matching candidate in the same change. Conflicting `target_site` values are rejected; exact repeats create no empty PR.
5. A maintainer reviews the evidence links and exact diff before merging manually. There is no auto-approval, auto-merge, or direct measured-data write to main.

Automation only parses Issues, validates data, recomputes scores, and prepares CSV/README/public-snapshot PRs. **It never submits to external sites, performs bulk actions, or handles captchas.**

Manual PRs remain available under the same evidence rules —

## Evidence required per row

| Field | Evidence |
|---|---|
| `verified_date` | the date you measured (YYYY-MM-DD) |
| `status` | submitted: receipt (screenshot or confirmation page); live: evidence_url required; dead: explain in notes |
| `rel` | live rows: URL of the target page; if based on the site's docs only, note it |
| `fee` / `login` | what you actually met in the flow (paywalls, registration walls recorded honestly) |
| `submit_url` | the direct submission entry link |

PRs without evidence will not be merged. If evidence is thin we'll ask you to re-measure — guessing is not an option.

## Submission discipline (hard requirements)

- **Manual, one-at-a-time, spaced out.** Submitting to a dozen directories in a day is not how this project is used — and it can hurt your domain.
- **Sites that require registration or payment: skip and record honestly** (`login=account` or `fee=paid`). Don't force it to fill a quota.
- **No bulk-submission scripts.** The tools in this repo validate data, compute scores, render tables, and perform read-only recon; they never automate submissions.

## Technical requirements

- Add rows to `data/backlinks.csv` in header order; fill `score` from the formula — maintainers re-audit with `score.py --check`.
- Run:

```bash
python3 scripts/score.py --check   # scores match the formula
python3 scripts/validate.py        # schema/enum/cross-file integrity
python3 scripts/render.py           # regenerate the README table and commit it
python3 scripts/export_site_data.py # regenerate public snapshots
python3 -m unittest discover -s tests -p 'test_*.py' -v  # offline regression tests
```

For local maintainer validation, save `gh issue view 42 --json body -q .body` to a file and run `python3 scripts/intake.py validate --kind candidate --body FILE --issue 42 --created-at ISSUE_CREATED_AT --result RESULT.json`. `prepare` additionally requires the body SHA-256 and a separate output directory; it validates an isolated payload without modifying source CSV files.

Before the first remote rollout, maintainers confirm/create the `site-suggestion`, `measured-report`, and `ready-to-intake` labels. After a failure, confirm approval is still attached and retry `issue-intake` manually from Actions.

- A PR should contain the CSV change, README table regenerated by `render.py`, and current public snapshots. Hand-edited tables are rejected by `render.py --check`.

- One row per host; update the existing row on status changes, don't add duplicates.

## Submit flows (for agent execution)

After a **successful human submission**, you may contribute a machine-readable flow at `data/submit-flows/<host>.json` following the schema in [docs/AGENT-PROTOCOL.md](docs/AGENT-PROTOCOL.md). A flow is a record of something that worked — include the measured form fields, captcha type, verification steps, and success signals. Flows written without a real submission behind them will be rejected.

# xavier skills

[English](README.md)

一套給 coding agent 用的 spec-first 開發流程：一個 change 先設計、用範例寫成 spec、切成幾個 phase，然後每個 phase 各自 build、對真實介面 verify、review、land，一個 phase 就是一個 pull request。每個 phase land 進來的內容會搬進 living spec，所以 repo 裡的 spec 永遠描述程式碼現在真正的行為。整套流程不依賴外部工具：檔案都是放在 `specs/` 底下的純 Markdown，由兩支只用標準函式庫的 script 維持格式。

這個 repo 是唯一的 source of truth，下面用 symlink 的安裝方式會跟著它走，要改就改這裡，不要去動安裝出去的副本。

## 流程

```mermaid
flowchart LR
  adopt["adopt<br/>(每個專案一次)"] --> design --> specify --> sequence
  subgraph phase["每個 phase，一個 pull request"]
    build --> verify --> inspect --> tour["tour<br/>(可選)"] --> land
  end
  sequence --> build
  land -- 下一個 phase --> build
  land -- 最後一個 phase --> weed
```

需求已經清楚到可以直接寫 spec 時，`design` 可以跳過。review 把某個 finding 標成重複出現時，也會跑 `weed`。

## Skill 一覽

| Skill | 做什麼 | 寫出什麼 |
| --- | --- | --- |
| [`adopt`](skills/adopt/) | 用一個 commit 把專案接上這套流程，或用 `adopt local` 讓所有流程檔案都不進 git；已完成的 spec 文件逐字搬入，仍在使用的原地登記，並起草 invariants | `specs/` 骨架、`verification.md`、`current/invariants.md`、`AGENTS.md` 的規則區塊 (local 模式放在 `CLAUDE.local.md`) |
| [`design`](skills/design/) | 把一篇文章、一個 library 或一個目標收斂成確認過的方向；開出 change 分支 | `changes/<name>/design.md`、`glossary.md` |
| [`specify`](skills/specify/) | 寫給人讀的範例、變化表、invariants 與待決問題，加上最後要 land 的區塊；等你核准 | `changes/<name>/spec.md` |
| [`sequence`](skills/sequence/) | 把 spec 切成 phase 和 vertical-slice task；一次核准就涵蓋範圍與執行契約 | `tasks.md`、`record.md` |
| [`build`](skills/build/) | 無人值守地實作目前的 phase，每個 task 在用完即丟的 worktree 裡派一個全新 agent；記下缺口與決策 | 程式碼 commit、`tasks.md`、`record.md`、`handoff.md` |
| [`verify`](skills/verify/) | 在隔離的 instance 裡對真實介面跑完這個 phase 的每個範例；附上可以直接複製貼上的手動複查步驟 | `verification/phase-<N>.md`、每次 run 的 evidence |
| [`inspect`](skills/inspect/) | 全新的 reviewer 對照 standards 與 spec 檢查這個 phase 的 diff；確認過的 finding 分小批修掉 | `review/phase-<N>.md`、`deferred.md` |
| [`tour`](skills/tour/) | 可選：以圖為主，帶一個範例走過 review 過的程式碼，讓你能為這個 pull request 背書 | `tour/phase-<N>.md` |
| [`land`](skills/land/) | 用 script 把這個 phase 的 spec 區塊搬進 `current/`，開 pull request (絕不自己 merge)；merge 後準備好下一個 phase；最後一個 phase 時把 change 歸檔 | `current/*.md`、`archive/` |
| [`weed`](skills/weed/) | 由另一個模型家族的 reviewer 追查重複出現的 finding，或清理 deferred 清單；你裁決之前什麼都不改 | 提案、`deferred.md` |
| [`spec-viewer`](skills/spec-viewer/) | 把整個 `specs/` 渲染成一頁 HTML：flow map、進度、待決事項、spec 圖、verification、review、tour | `specs/review.html` (git-ignored) |

Script：`skills/adopt/scripts/progress.py` 重新產生進度區塊和每份 `handoff.md` (包含下一步)；`merge.py` 把一個 phase 的 spec 區塊逐字搬進 `current/`；`survey_docs.py` 列出專案追蹤的文件、所有指向它們的引用和它們對位置的依賴，並算出哪些可以搬。全都只用 python3 標準函式庫。

## 檔案放在專案的哪裡

```
specs/
  README.md          索引加上自動產生的進度區塊
  glossary.md, verification.md, deferred.md
  current/           living spec，只有 land 會改它
  changes/<name>/    design.md, spec.md, tasks.md, record.md, handoff.md,
                     verification/, review/, tour/
  archive/<date>-<name>/
```

檔案契約 (contract) 在 [`skills/adopt/references/contracts/`](skills/adopt/references/contracts/)。

## 角色

Skill 派工時指定的是角色，不是模型名稱。每個角色的等級寫在它自己的 frontmatter 裡。

| 角色 | 等級 | 工作 |
| --- | --- | --- |
| `Explore` | 最小 | 本機唯讀查詢 |
| `too-te` | 小而快 | 預設的實作者，也做機械性工作 |
| `sai-hu` | 比 `too-te` 高一級 | task 的第二次嘗試、跨 task 整合、診斷 |
| `kiam-tsa` | review 等級 | 獨立的 verifier 與 reviewer，從不改 source |

角色檔：`agents/claude/*.md` (Claude Code，用 symlink) 和 `agents/codex/*.toml` (Codex，用複製)，詳見 [`agents/README.md`](agents/README.md)。沒裝 roster 時，派工會降級成帶著角色一句話契約的普通 subagent，並在回報裡註明。

## 安裝

> **TL;DR**：用你的 agent (Claude Code 或 Codex) 打開這個 repo，說 **「照 [AGENTS.md](AGENTS.md) 的 setup runbook 做」**，它會裝好 skills 和 roster，之後在每個專案跑一次 `adopt`。

1. **Skills**，擇一：
   - `npx skills add xavierforge/skills` (vercel-labs 的 `skills` CLI，支援所有 Agent-Skills harness，用 symlink 安裝)
   - 或手動：`for s in skills/*/; do ln -sfn "$PWD/$s" ~/.claude/skills/"$(basename "$s")"; done` (可重複跑；新增 skill 後再跑一次)
   - 或裝成 Claude Code plugin (skills 的副本，不含角色)：`claude plugin marketplace add xavierforge/skills`，再 `claude plugin install xavierforge-skills@xavierforge`
2. **角色**：照 [`agents/README.md`](agents/README.md)。
3. **專案**：在目標專案跑 `adopt`，把它的 commit merge 進去 (或跑 `adopt local`，讓流程不進 git)，再用 `design` 或 `specify` 開始一個 change。

需要的工具：`git`；`land` 要用 `gh`；script 需要 `python3` (或 `uv`)。

## 慣例

- **不寫死安裝路徑**：skill 內文用 `<skill-base>/scripts/...` 抓自己的檔案；鄰居的 script 走 sibling 路徑 (`<skill-base>/../adopt/scripts/...`)，skill 之間從不互相 symlink。
- **乾淨的 script**：全部放在 `scripts/`，只用 python3 標準函式庫或純 bash，不依賴專案設定檔。
- **兩種 harness**：每個 skill 附一份 `agents/openai.yaml` 給 Codex；frontmatter 的額外欄位只有 Claude Code 看得懂；`disable-model-invocation: true` 讓手動跑的 skill 不佔常駐清單。roster 在 Codex 那邊的落差列在 [`agents/README.md`](agents/README.md)。唯一刻意綁定模型的是 spec-viewer (能跑 script 的最便宜等級)。

## 舊流程

下面這些 skill 來自之前以 OpenSpec 為基礎的流程。它們仍然裝著、也能用，但已經不是推薦的路線。標示需要的地方要裝 [OpenSpec](https://github.com/Fission-AI/OpenSpec)，再加上 [`openspec-rules/`](openspec-rules/) 的規則範本；找不到 spec 資料夾時，大多會退回使用逐字存在 `.review/<branch-slug>/mini-spec.md` 的 mini-spec。

| Skill | 做什麼 | OpenSpec |
| --- | --- | --- |
| [`grill`](skills/grill/) | 把 change 問到定案；最後產出一份由 `begin` 存成 spec 的 brief | 不需要 |
| [`begin`](skills/begin/) | 同步預設分支，開一條乾淨的 feature branch | 不需要 |
| [`factory`](skills/factory/) | 推進進行中的 change，每輪一個 section，每輪一個全新 subagent | 必要 |
| [`section`](skills/section/) | 執行 `tasks.md` 的單一編號 section，逐 task TDD，一個 commit | 必要 |
| [`cross-check`](skills/cross-check/) | 對 diff 做 standards 與 spec 審查；留下 verdict | 可選 |
| [`vibe-diff`](skills/vibe-diff/) | 對照 change 意圖來讀的 self-contained diff review 頁面 | 可選 |
| [`preflight`](skills/preflight/) | 開 PR 前的閘門：對帳、跑各審查層、裁決 findings | 可選 |
| [`land-old`](skills/land-old/) | 品質閘門、對抗式審查、整理 commit、寫 PR body | 可選 |
| [`retro-old`](skills/retro-old/) | lessons ledger；同類錯誤重複出現時，經核准後變成 script、check 或 test | 可選 |

`spec-viewer` 照舊可以渲染單一個 OpenSpec change。[`evals/EVALUATION.md`](evals/EVALUATION.md) 的行為評測只涵蓋這些舊 skill，新流程還沒有 eval。評測 harness 在用完即丟的沙盒 checkout 裡用 `--dangerously-skip-permissions`，好讓整批無人值守跑完，平常工作不建議這樣用。

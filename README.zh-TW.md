# xavier skills

[English](README.md)

一套給 coding agent 用的 spec-first 開發流程：一個 change 先設計、寫成一份你審閱並核准的短 spec、切成 task，然後 build、對真實介面 verify、review，最後以 pull request land。整套流程不依賴外部工具，也不在專案的 repository 裡留下流程檔案。

這個 repo 是唯一的 source of truth，下面用 symlink 的安裝方式會跟著它走，要改就改這裡，不要去動安裝出去的副本。

## 流程

```mermaid
flowchart LR
  adopt["adopt<br/>(每個專案一次)"] --> design --> specify --> sequence --> build --> verify --> inspect --> land
  subgraph deliver["deliver (無人值守)"]
    sequence
    build
    verify
    inspect
    land
  end
  tour["tour<br/>(需要時)"]
```

需求已經清楚到可以直接寫 spec 時，`design` 可以跳過。spec 核准後，`deliver` 會在你不在場的情況下跑完 `sequence` 到 `land`，只有該由你決定的事才會叫你回來。意圖留在簡短的 commit subject、pull request 描述、測試和 decision record 裡；工作檔案只留在本機。
## Skill 一覽

| Skill | 做什麼 | 寫出什麼 |
| --- | --- | --- |
| [`adopt`](skills/adopt/) | 每個專案一次，記下它的慣例 | `specs/project.md` |
| [`design`](skills/design/) | 用範例收斂出一個方向 | `spec.md` 草稿 |
| [`specify`](skills/specify/) | 補完 spec、交給人挑戰、取得核准 | `specs/<change>/spec.md` |
| [`sequence`](skills/sequence/) | 把 spec 切成可以逐一檢查的 task | `specs/<change>/tasks.md` |
| [`build`](skills/build/) | 逐個 task 實作，每個通過的 task 各一個 commit | 程式碼與測試 |
| [`verify`](skills/verify/) | 在真實介面上展示每個核心行為 | 不保存結果 |
| [`inspect`](skills/inspect/) | 獨立的 code review | 不保存結果 |
| [`land`](skills/land/) | 從預設分支更新、寫 pull request，絕不 merge | pull request |
| [`deliver`](skills/deliver/) | 核准後跑完 `sequence` 到 `land` | draft pull request |
| [`tour`](skills/tour/) | 需要時帶你走過程式碼 | 不保存結果 |
| [`weed`](skills/weed/) | 由另一個模型家族的 reviewer 清掃重複出現的錯誤 | 提案 |
| [`spec-viewer`](skills/spec-viewer/) | 把一個 OpenSpec change 渲染成一頁 HTML | `review.html` |

## 檔案放在專案的哪裡

`adopt` 會建立本機的 `specs/` 資料夾，並透過 repository 自己的 exclude 檔排除它，所以永遠不會被 commit。

```
specs/
  project.md         專案的慣例
  <change>/spec.md, tasks.md
```

研究筆記記下調查得來的發現，每條附日期與來源。預設只留在本機的 `specs/research/`；自己的專案可以在 `specs/project.md` 改成進 Git 的路徑。

Backlog (`specs/backlog.md`) 同樣只留在本機：每件擱置的事一行，寫明為何現在不做、何時再看。

合併後，該 change 的資料夾搬到 `specs/archive/<日期>-<change>/`，只留在本機、不再修改：它保存當時為什麼這樣做，不是對程式現況的描述。

詞彙表 (glossary，放在 repository 根目錄的 `GLOSSARY.md`，或專案原本用的路徑) 是流程文件中唯一進 git 的：記錄專案自己的領域詞彙，由 `design` 與 `specify` 在詞義確定的當下寫入。

留在 repository 裡的：程式碼、測試、描述了被改動行為的既有文件 (只更新，流程絕不新建)，以及少數長期決策的 decision record。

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
3. **專案**：在目標專案跑 `adopt` (它不 commit 任何東西)，再用 `design` 或 `specify` 開始一個 change。

需要的工具：`git`；`land` 要用 `gh`；`spec-viewer` 需要 `python3` (或 `uv`)。

## 慣例

- **不寫死安裝路徑**：skill 內文用 `<skill-base>/scripts/...` 抓自己的檔案；鄰居的檔案走 sibling 路徑 (`<skill-base>/../adopt/references/...`)，skill 之間從不互相 symlink。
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

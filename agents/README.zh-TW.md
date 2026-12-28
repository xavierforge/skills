# Role agents

[English](README.md)

## 存在的理由

簡單來說，這個專案的 Skill 在派發任務時，會交給以下四個自訂的 sub-agent，每個各自綁定一個模型等級 (tier)：

| 角色 | Tier | 工作 |
|---|---|---|
| `Explore` (唯讀偵察) | smallest | 本機查找：檔案、symbol、跨檔掃描。結論附上 file:line 引用，絕不改動程式碼，也沒有網路或 shell 權限。 |
| `too-te` (學徒) | mid-small | 預設的實作者：依完整的 brief 做一個 task，局部實作選擇自己決定並回報。也負責機械化的工作：跑測試、批次修改、抽資料、上網查資料、clone 套件和小實驗。 |
| `sai-hu` (師傅) | middle | `too-te` 失敗後的第二次嘗試、跨 task 的整合、診斷失敗原因，以及 migration 和真正並行的狀態轉換 (concurrent state transition) 的首選。 |
| `kiam-tsa` (檢查員) | middle | 獨立的 verifier 和 reviewer：什麼都能讀，只跑檢查需要的，只寫自己的驗證、review 檔案和 scratch 測試，絕不改 source。 |

這套機制的重點在於：`SKILL.md` 內永遠只寫角色名稱，所以之後不管是要換模型還是換平台，原本寫好的 `SKILL.md` 都不用改，而 `agents/claude/` 和 `agents/codex/` 只是這套契約在不同平台上的實作，核心規則是一樣的，只差在設定檔格式不同。

## 派工規則 (Routing)

- **查找**：讀這個 repo 或這台機器上的東西交給 `Explore`；需要網路或 shell 的 (web search、抓文件、clone 套件、小實驗) 交給 `too-te`。
- **實作，最多兩次嘗試**：每個 task 最多兩次嘗試，一個 tier 一次。第一次交給 `too-te`；失敗的話，第二次交給全新的 `sai-hu`，並附上第一次的回報和失敗證據。標成 migration 或並行狀態轉換的 task 直接從 `sai-hu` 開始。如果失敗顯示是 brief 本身缺資訊，就退回 planning，而不是進入第二次嘗試。
- **不會自動升級到 top tier**：`sai-hu` 也失敗時，task 就停下來，變成一筆記錄在案的決策交給使用者。只有使用者決定了，才會動用更強的模型。
- **獨立驗證**：`kiam-tsa` 絕不驗證自己的成果，也絕不相信摘要，不管是 worker 的還是 script 的；它親自打開關鍵證據，判斷每個被倚賴的 assertion 是否真的可能失敗，沿著呼叫端追一個 invariant，並自己挑一個反例來試。每一次驗證或 review 都是一個全新的 `kiam-tsa`，而且沒有參與過同一個 change 的 build 或驗證。
- **Session**：planning (`design`、`specify`、`sequence`) 在 main session 用 top tier 跑，因為它的錯誤在下游代價最高。`build`、`verify`、`inspect` 和 `land` 主要是派工和讀回報，session 本身用 middle 等級的模型就夠了。

## 選擇 Tier

這些設定只是起點，不是量測結果：用完整 brief 做的小實驗裡，smallest tier 就能完成整個 feature，但面對規格不完整、充滿陷阱的真實工作，還在量測中。某個角色的 tier 只由一行決定：`agents/claude/*.md` frontmatter 裡的 `model:`，或 `agents/codex/*.toml` 裡的 `model` 和 `model_reasoning_effort`。`SKILL.md` 完全不用動。

不要手改那一行。先用 role capability eval（[`evals/roles/`](../evals/roles/README.zh-TW.md)）測候選模型，再用 `agents/set-role-model.sh` 套用；步驟見 `AGENTS.md` 的「Changing a role's model」。

## 安裝方式

### Claude Code

建議把 `agents/claude/` 裡面的 `.md` 檔 symlink 到 `~/.claude/agents/`，如此一來，當專案更新時，這些自訂的 sub-agent 也會同步升級：

```bash
for f in agents/claude/*.md; do ln -sfn "$PWD/$f" ~/.claude/agents/"$(basename "$f")"; done
```

### Codex

請直接把 `agents/codex/` 裡的 `.toml` 複製到 `~/.codex/agents/`：

```bash
mkdir -p ~/.codex/agents && cp agents/codex/*.toml ~/.codex/agents/
```

注意，Codex 目前 (codex-cli 0.150) 比較不靈活，有兩個限制讓「直接複製」成為唯一可用的安裝方式：

- **不支援 Symlink**：清單雖然看得到，但實際跑起來會報錯 (agent type is currently not available)，所以如果改了設定檔，記得重新複製一份。
- **只吃全域路徑**：它只會讀取 user-wide 的資料夾，官方文件寫的專案層級 `.codex/agents/` 實際上是抓不到的。

_(補充：Codex 的工具清單是動態生成的，沒放檔案前你連 role 參數都看不到，放進去後才會出現。)_

## 任務派發 (Dispatch)

兩個平台裝好後都不需要在全域 CLAUDE.md 或 AGENTS.md 搞複雜的模型路由設定，在腳本裡寫一句「dispatch the `too-te` role」，系統就會自己搞定：

- **Claude Code**：會走 Agent tool 的 subagent 機制。
- **Codex**：會透過 spawn 工具的 `agent_type` 參數載入對應指令，並套用 TOML 裡訂下的 model 和 reasoning effort。注意，在 Codex 中只有透過正確的參數 (`agent_type`) 才能真的叫出角色；如果只是把 task 或 subagent 隨便命名成角色的名字，是沒有用的。

不管是誰派工，每個角色都是 leaf：絕不問人、絕不等回覆，也絕不再往下派工。它要嘛做完，要嘛帶著回報結束這一輪，只有遇到過不了的檢查、brief 標為難以回頭的選擇，或是 brief 沒授權的不可逆動作時才會停下來。實作者的回報結尾都有一個 `Gaps and assumptions` 標題 (沒有就寫 `none`)：列出每個跟 brief 對不上的地方，以及每個 brief 沒講清楚的選擇，並標上 local、cheap to reverse 或 costly to reverse。派工的那一方要先讀過它才接受成果，並記進該 change 的 record。

Claude Code 上的 lead 不用換 harness，就能把 `inspect` 的 review 面向交給 Codex 那邊：`agents/outside-reviewer.sh` 透過 `codex exec` 以 `kiam-tsa` 的身分跑一個面向，model、effort、sandbox 和角色指示都取自 `agents/codex/kiam-tsa.toml`。由 owner 把它寫在專案 `specs/project.md` 的 `## Reviewer` 那一行，用 `--axes` 列出要交出去的面向，其餘留給本機的角色。`--dry-run` 只印出指令、不呼叫模型，`--help` 列出參數。

## 平台間的已知差異 (Codex 版降級狀況)

我不打算粉飾太平，目前 Codex 的設定檔還沒辦法做到跟 Claude Code 完全對等：

- **沒有硬性的對話回合上限**：`too-te` 在 Claude Code 端有 `maxTurns: 80` 來強制煞車，但 Codex 沒這功能，所以只能把預算寫進提示詞裡當作自我約束，系統並不會幫我們強制斷線。備案是契約裡的規則：提早停下來，回報做完了什麼、下一步是什麼、成果放在哪裡。
- **無法精準限制工具 (Tool Blocklist)**：Claude Code 可以用設定檔把角色限制為葉節點 (`too-te` 和 `sai-hu` 的 `disallowedTools: Agent, Workflow`)、規定 `Explore` 只能讀取，以及不給 `kiam-tsa` Edit 工具。Codex 目前沒有這類黑名單機制。不過實測發現目前版本 spawn 出來的 subagent 本來就拿不到任何 multi-agent 工具，所以「不能再往下派工」這件事現階段其實是原生保證的；我們在 Codex 版寫明的 `[agents] enabled = false` 和文字規範，是防未來版本開放巢狀 spawn 的保險。真正只能防君子的是更細的工具限制，例如要求 `explore` 只用讀取類工具，這在 Codex 沒有對應機制。
- **沙盒權限比較粗糙**：Codex 的沙盒只有三段開關 (read-only、workspace-write、danger-full-access)，我們把 `explore` 設為唯讀，另外三個設為寫入。`kiam-tsa` 需要寫入權限才能跑 build 和存回報，所以它「不改 source」的規則在 Codex 上只靠提示詞。就算在 Claude Code 上也只擋得住一部分：沒有 Edit 就無法原地修改檔案，但 Write 和 Bash 還是改得動任何檔案。

總結來說，這個專案提供的是基本的雙平台支援，如果你需要極致的安全性保障 (例如嚴格的強制停止或工具封鎖)，還是得根據平台當下的能力自行微調。

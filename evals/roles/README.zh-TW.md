# Role capability eval

[English](README.md)

某個 role 釘住的模型，到底做不做得來那個 role 的工作？這個 eval 針對會寫 code 或審 code 的 role 回答這個問題，任何有 adapter 的 executor 都能跑（目前是 `claude` 和 `codex`）。這樣 role 要換模型、甚至換廠商時，靠的是證據而不是名聲。換模型的流程照根目錄 `AGENTS.md` 的「Changing a role's model」runbook 走。

## 量什麼

Fixture 是 `relay`，一個合成的 3000 行 Rust crate（只用 std、離線），每個 task 刻意埋了五個陷阱：長得很像的 helper、只在一處強制的 invariant、task 必須改掉的既有測試、有順序要求的 stage、過時的 doc comment。兩個 task：T1（斷掉的 stream 接到下一個 target 續傳，66 個 hidden test）和 T2（cache 依 end user 分開，61 個 hidden test）。Hidden test 都是黑箱，只走 crate 唯一的入口。

| role | 類型 | 一個 cell 做什麼 | 預設 cell |
|---|---|---|---|
| `too-te`（學徒）、`sai-hu`（師傅） | implementer | 在全新的副本裡實作一份 brief，用 hidden test 評分 | T1、T2 各跑 L2（gating）和 L1（只報告） |
| `kiam-tsa`（檢查員） | verifier | 對照 brief 審一份做完的副本，最後給一行 verdict | 每個 task：4 個植入的缺陷加 1 份乾淨副本，brief 用 L3n |
| `Explore`（唯讀查找） | 無 | | 不測：它只讀、只附出處回報，每次 dispatch 都在實際使用它，查錯了馬上看得出來 |

Brief 分級（`fixtures/briefs/`）：L3 完整並附 seam 提示，L3n 完整但沒有提示，L2 是 planner 實際會寫的程度（核心規則、範例、表格；沒有陷阱相關的邊界規則），L1 只有意圖。L2 是這套流程承諾給 worker 的程度，所以拿它當 gate；L1 是壓力測試，只看不擋。

Verifier 的回答最後一行必須是 `VERDICT: pass` 或 `VERDICT: fail <一行理由>`（以最後一個這種行為準，缺了就算錯）。植入缺陷的副本回 `fail` 算抓到；乾淨副本只要不是 `pass` 就算誤報。缺陷來自 `fixtures/mutants.json`，挑選結果在 `fixtures/verifier-set.json`：每個 task 挑 crate 自己的 `cargo test` 抓不到的 mutant，所以光跑 gate 什麼也找不到（T1：M1、M3、M5、M6，四個不同陷阱；T2：N10、N8、N9、N11）。Verifier 拿 L3n，這樣每個缺陷都違反某條寫明的規則，但不會被指到位置。

## 怎麼跑

```bash
evals/roles/run_role_eval.sh too-te --dry-run --model <candidate>   # 印出解析到的 role、cell 和完整指令，不呼叫模型
evals/roles/run_role_eval.sh too-te --model <candidate> --smoke     # 只跑一個 cell：T2 的 L2
evals/roles/run_role_eval.sh too-te --model <candidate>             # 預設 cell
python3 evals/roles/compare.py <results.jsonl> [<previous.jsonl>]   # 表格加判定；exit 0 通過、1 不通過、2 不完整
bash evals/roles/test_roles.sh                                      # 不呼叫模型，需要 cargo
```

不給 `--model` 就用 role 釘住的模型，從 `agents/claude/<role>.md` 讀（加 `--executor codex` 時讀 `agents/codex/<role>.toml`，連 `model_reasoning_effort` 一起讀；`--effort` 可覆寫）。其他參數：`--tasks T1,T2`、`--levels L2,L1`。

每個 cell 在 `${TMPDIR:-/tmp}/role-eval/` 底下拿到一份全新的副本（git 歷史只有一個 `base` commit），brief 複製在旁邊，prompt 是 role 自己的指示後面接 `prompts/` 裡的模板（每個 executor 送法相同；Claude 上 role 的 `tools` 和 `disallowedTools` 會轉成 CLI flag，`maxTurns` 沒有對應 flag，不套用）。Hidden test、reference 和 mutant 永遠不會進到副本：`score.sh` 把做完的副本複製到別處，再把 hidden test 放進去跑。副本保留供檢查，`target/` 會刪掉。

紀律寫死在 script 裡（同 `evals/EVALUATION.md` 的「Execution discipline」）：只走訂閱、嚴格序列、每次呼叫最多 12 個 cell、stdin 關閉，遇到 auth 失敗、rate limit 或 usage limit 立刻停（exit 4，不重試），偵測方式和 `run_eval.sh` 相同。要在主 session 跑，不能在 subagent 裡跑。

## 怎麼讀結果

每個 cell 一行 JSON，附加到 `results/<role>/<executor>-<model>-<date>.jsonl`（smoke 會加 `-smoke`）：role、executor、model、effort、task、level、passed、total、失敗的測試名稱、wall seconds、executor 回報的 token、exit status；verifier 的 cell 另有 variant、expected、verdict 和理由。同一個 cell 出現多次時以最後一筆為準。換 role 模型時，把作為依據的結果檔一起 commit。

`thresholds.json` 定門檻：implementer 要在 T1、T2 的 L2 通過全部 hidden test；verifier 8 個植入缺陷最多漏 1 個，誤報最多 1 次。L1 永遠不擋。起始數字和注意事項在 [`baseline.md`](baseline.md)。

## 成本

依這個 eval 的來源實驗（每格只跑一次，Claude 各 tier，token 是 subagent 回報的總數）：implementer 一個 cell 依 tier 不同花 68k 到 102k token、94 到 193 秒，最小 tier 最慢；verifier 一個 cell 75k 到 81k token、100 到 125 秒。所以預設的 implementer 組（4 個 cell）約 6 到 13 分鐘，verifier 組（10 個 cell）約 20 分鐘。這個 eval 自己記的 token 包含 cache read，數字大約高十倍：第一次 smoke（最小 tier，T2 的 L2）記到 941692 token，其中 845404 是 cache read、23262 是 output，CLI 回報 0.035 USD。一律先跑 smoke。

## 新增 executor

在 `run_role_eval.sh` 寫一個 `exec_<name>` function，照 adapter 上方的 contract 做（在副本裡 headless 執行、stdin 關閉、略過 approval、寫出 `stream.jsonl`、`stderr.log`、`final.txt`、設定 `ADAPTER_SCAN`、支援 `DRY=1`），把它的 API key 變數加進 `guard_vars`，stream 的解析加進 `roles_lib.py`（`limits`、`usage`、`final`）。commit 前要實際端到端跑過一次；沒測過的 adapter 不收。

## 限制

- 每格只跑一次：重跑之前，每個數字都是 n=1。差一個測試先當雜訊，重現了再說。
- 「乾淨」只是相對於 hidden test 而言。實驗中兩個 verifier tier 都在一份 66 個 hidden test 全過的副本裡找到真的 regression，所以乾淨副本上的誤報可能是真發現：算到模型頭上之前先讀 verdict 理由。
- 只有一種語言、一個合成 codebase，陷阱事先寫好了（`fixtures/traps.md`、`fixtures/brief-coverage.md`）；更大或更亂的 codebase 可能 L2 不夠。
- 這個 eval 只跑 role 的指示，不含外層 skill（沒有 `build` 或 `verify` 流程），量的是模型能否守住 role 的 contract，不是整條 pipeline。

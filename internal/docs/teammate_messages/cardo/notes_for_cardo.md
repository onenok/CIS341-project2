# 給 Cardo 的注意事項（2026-12-08）

你這兩天負責兩件事：**1. 刪多餘 code 同描述　2. 翻譯英文**，之後才做 PPT。
以下是做這兩件事之前必須知道的邊界。全部附可驗證的依據，你可以自己重跑確認。

---

## 0. 先做的事：把你的分支對到最新 main

> 本文提到的 **cell 編號是 0-based**（第一格 = cell 0），所以在 Jupyter 的「大綱」看標題對位置比較快，不要直接數格子。

PR #12 我沒有合，原因是它 base 在 `ee5583c`，落後 main **21 個 commit**，GitHub 顯示 conflict 也是同一個原因。`.ipynb` 幾乎無法解衝突，所以請**不要試著 rebase PR #12**，直接重開：

```powershell
git fetch origin
git checkout -B cardo/main_format origin/main
```

現在 `origin/main` 的狀態（2026-12-08，`7deac75`）：

| 項目 | 數字 |
| --- | --- |
| `notebooks/gallery_dev.ipynb` | **69 格**（36 code ＋ 33 markdown） |
| `src/gallery/` | **15 個模組** |
| `pytest -q` | **146 passed** |
| 介面分頁 | **7 個** |
| 索引 | `artifacts/index` 50 張、`artifacts/index_300` 300 張 |

你 PR #12 裡那份是 60 格，差 9 格，所以整檔比對一定會全部衝突。

---

## 1. 「刪多餘 code 同描述」可以刪什麼、不可以刪什麼

### ✅ 可以刪

| 位置 | 為什麼 |
| --- | --- |
| 你 6.4／6.5／6.6 初版留下的 `filter_engine = ...` 全域宣告 | 已經搬進 `ui.py` 的 `ExtraTab` 機制，notebook 裡不需要再有一份 |
| 你初版裡重複的 `import` | 6.11.1 的 builder 只用 `gr`，其他 import 都在 `src/gallery/` |
| 你初版最後那行 `filter_interface.launch(...)` | 一份 notebook 只能有一個 Gradio app，那個已經被 6.11.2 取代 |
| 明確過時、而且**你自己當初寫的**說明文字 | 例如「三個分頁」改成「七個分頁」這種 |

### ❌ 不可以刪（這幾項一刪就扣分）

1. **`## 1.` 到 `## 5.` 每一節的「必要事項」`- [ ]` 清單**
   那是評分對照用的。PR #12 裡這幾段整段不見了 —— 我在整份 PR 全文搜 `Install dependencies`、`Detect GPU`、`Stable`，出現次數都是 **0**。
   現行位置：cell 5（Step 1）、cell 8（Step 2）、cell 11（Step 3）、cell 16（Step 4）、cell 18（Step 5）。

2. **附錄 A（cell 65）開頭的編號規則 ＋ 4 條填寫規則**
   `項次格式為 A.<組員編號>-<部分編號>`、`-0` 到 `-8` 的對照、以及「只保留你實際參與的項目」那 4 條。
   PR #12 把這一整段砍成只剩 `## Appendix A. AI Usage Disclosure` 一行，這樣評分者不知道怎麼讀三張表。

3. **3.2 的「要驗證三件事」與「為何不用 `artifacts/index`」**（cell 14）
   PR #12 從 12 行砍成 4 行。

4. **任何表格的列**（A.1 37 列、A.2 10 列、A.3 8 列、E-0 的 10 列）
   刪列等於刪別人的揭露紀錄。

5. **6.8（影音，cell 53–57）與 6.11（cell 62–64）**
   PR #12 裡沒有 6.8，6.11 還是「四個分頁」的舊版。

6. **`# 6.11.1` 的三個 builder**（cell 63：`build_browse_tab`／`build_upload_tab`／`build_photo_tab`）
   這三個就是你的 6.4／6.5／6.6 的版面，已經搬好位置了。**它們不是多餘 code。**

> 一句話：**刪「重複的程式碼」可以，刪「規格要看的文字」不行。**

---

## 2. 「翻譯英文」的邊界

| 可以翻 | 不要動 |
| --- | --- |
| 你自己寫的說明文字 | `- [ ]` 清單的**項目數**（翻譯可以，項目不能少） |
| 各節開頭的段落 | 表格的**欄位數與列數** |
| 6.4／6.5／6.6 的說明 | `A.1-x`／`A.2-x`／`A.3-x` 的**編號**（那是交叉引用） |
| | `6.11.1`／`6.11.2` 這種編號標題 |
| | 程式碼註解**不要整批翻**：`# 6.11.2 整份 notebook 唯一的介面` 這種跟程式行為有關，翻了之後對不上 |

拼字請順手檢查。PR #12 裡有：`Funcntion`（Function）、`Comparation`（Comparison）、`serach()`（search）、`Boader Collie`（Border Collie），另外中英混用時全形括號 `（）` 和半形 `()` 混在一起。

---

## 3. 不要 commit / 不要手改的東西

- ❌ `data/sample/sample/` —— PR #12 帶進 50 張圖、1,372,981 bytes，跟 `data/photos/` 完全重複，`.gitignore` 沒排除它。
- ❌ `submission/CIS341_Group06_Project_Gallery.ipynb` —— **不要手改**。改 `notebooks/gallery_dev.ipynb`，然後跑：

  ```powershell
  .\.venv\Scripts\python.exe tools\sync_submission.py
  ```

  跑完只會印 `gallery_dev.ipynb (69 cells -> 69 cells) -> submission\...`。**這支工具只複製、不比對**，印出這行不代表兩份一致；要驗證得自己用 Python 逐格比 `source`／`outputs`／`execution_count`。
- ❌ `artifacts/`（索引、Decider 存檔、圖）—— 已在 `.gitignore`，不要 `git add -f`。

`git add` 請用明確路徑，不要 `git add -A`：

```powershell
git add -- notebooks/gallery_dev.ipynb submission/CIS341_Group06_Project_Gallery.ipynb
```

---

## 4. 你這幾天動 notebook 之前的兩個前提

### 4.1 先確認你的環境跑得動

```powershell
.\.venv\Scripts\python.exe -m pytest -q          # 應該是 146 passed
.\.venv\Scripts\python.exe -m ruff check src tests  # 應該 All checks passed
```

你機器是 RTX 5060，如果 `torch.cuda.is_available()` 是 `False`，先看 `pyproject.toml` 的規則：**不要**把 torch 改成 CUDA 版，改 notebook cell 0.2 的常數就好（`AGENTS.md` 規則 3 有對照表）。

### 4.2 dev 和 submission 的輸出已同步（2026-12-08 14:2x）

兩份現在 `source`／`outputs`／`execution_count` **三項全部 0 差異**（69 格、36 code）。
（先前曾有 `outputs` 7 格、`execution_count` 9 格不同，跑一次 `sync_submission.py` 已統一。）

**你動任何一格之前**，仍先跑一次 `sync_submission.py` 確認起點一致；否則你的 PR 會混進一堆跟你無關的輸出差異，review 時看不出你真正改了什麼。

---

## 5. 開 PR 前的自檢清單

- [ ] `git fetch origin` 之後 `git log --oneline origin/main..HEAD` 只有你自己的 commit
- [ ] `pytest -q` 是 146 passed（你新增測試的話數字會更多，不能更少）
- [ ] `ruff check src tests` 全部通過（E501 是 100 字元）
- [ ] `python tools/sync_submission.py` 跑過，且你自行確認 dev 與 submission 逐格相同（工具只印 cell 數，不比對內容）
- [ ] 整份 notebook 搜 `Install dependencies`、`Detect GPU`、`Stable`，**都還在**
- [ ] 附錄 A 三張表的列數還是 37／10／8（或更多，不能更少）
- [ ] `git status` 只有 `notebooks/` 和 `submission/` 兩個檔（加上你新寫的 `docs/`）
- [ ] 沒有 `data/sample/sample/`

PR 標題請寫清楚是「英譯」還是「刪多餘 code」，**兩件事分兩個 PR**，這樣我比較好審；合成一個我沒辦法只退回其中一半。

---

## 6. 最後

- 我不會替你決定要刪哪一段文字。上面第 1 節列的是「不能刪」的硬邊界，邊界內你自己判斷。
- 有疑問的地方（例如某段你覺得是廢話但不確定能不能刪），直接在 PR 描述裡列出來問，不要先刪了再說。
- 12/13 23:59 是第一次繳交，12/14 簡報。英譯如果 12/10 前沒完成，我會用你 PR #12 裡結構完整的那 29 格當底稿自己補 —— 不是要搶你的工作，是時間不夠時的備案。
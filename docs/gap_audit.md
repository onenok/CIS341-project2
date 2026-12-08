# 缺口稽核（2026-12-04 22:2x）｜**2026-12-08 結案**

> ✅ **本檔的三個缺口已全部補完，不再有未完成項。** 保留原文作決策紀錄，實際落點：

| 缺口 | 當初的修法 | 現在的落點 | 完成日 |
| --- | --- | --- | --- |
| 1. 搜尋結果與預覽沒有顯示標籤 | `format_results()` 接 `labels.tags()`、caption 加標籤 | `ui.py` 的 `describe_labels()`，caption 為 `ID — similarity: 分數｜評級｜標籤`；4 種狀態（有標籤／`無標籤`／`未標註`／無快取） | 2026-12-05（`95c7817` 一帶） |
| 2. 搜尋結果與預覽沒有顯示品質 | 與缺口 1 同一處 | 同一個 caption，`3：清晰` / `2：部分細節流失` / `1：難以辨認` / `Unrated` | 2026-12-05 |
| 3. 品質評分「我會給不同評級」的討論 | 新增一格 markdown，寫案例 | notebook 6.3.7：cell 42 列出 14 張人工與模型不同的相片並存 `artifacts/quality_disagreements.png`；cell 43 是組員本人寫的結論 | 2026-12-08 |

> 原始的「缺口 1／2／3」描述保留在下面，只作為當時的推理紀錄。**不要再照它施工。**

---

本檔記錄「規格要求 vs 目前 main 實況」的落差，以及每一項的建議修法。
只記還沒做的；已完成的項目見 notebook 各節的勾選清單與 `docs/limitations_observations.md`。

## 1. 我在 Part B（Extra data + Decider 標籤 + Decider 品質）的缺口

### 已齊的部分

| 規格要求 | 證據 |
| --- | --- |
| 額外相片 ≥ 50 張、多樣題材 | `data/extra/` 實測 250 張 |
| 記錄來源 | `data/extra/sources.csv`（272 列＝250 採用＋22 候選未用） |
| Drive／OneDrive 分享 | `extra.rar` 連結寫在 notebook 6.1 |
| 同一 CLIP 模型編碼 | `artifacts/index_300/`，與 50 張的 `artifacts/index/` 分離 |
| 至少兩次含新相片的搜尋 | notebook 6.2 輸出（前五名含 `wikimedia-*`） |
| 10 個標籤＋是非問題＋邊界例子 | notebook 6.3 定義表 ＋ `src/gallery/decider.py` `TAG_DEFINITIONS` |
| 機率轉標籤規則（0.70／0.30／uncertain） | notebook 6.3「回答轉換」表 |
| 按 Photo ID 儲存與重用 | `data/annotations/decider_results.json` ＋ `question_fingerprint()` 失效機制 |
| 多標籤／已檢查但無標籤的例子 | notebook 6.3.5 輸出各 10 張 |
| 50 張人工標註＋對比表＋分歧分析 | notebook 6.3.4／6.3.4b ＋ `data/annotations/*.csv` |
| 三級品質選項＋`Unrated` 規則 | notebook 6.3「品質尺度」表 |
| 按 Photo ID 儲存品質結果 | 同上快取 |
| 最高／最低評分展示 | notebook 6.3.5（表格＋四張圖） |

### 缺口 1：搜尋結果與預覽沒有顯示標籤（Tagging 1.5 分的後半）

- **現況**：`src/gallery/ui.py` 的 `format_results()` 只產生
  `f"{path.stem} — similarity: {score:.4f}"` 這種 caption；Text Search 分頁的
  `gr.Gallery` 也沒有 `.select()` 事件，所以「預覽」時看不到任何標籤或 uncertain 狀態。
- **規格**：`Tagging with a decision model` 的「儲存、重用與介面顯示（1.5 分）」
  要求在**一般搜尋結果與預覽**中顯示標籤。
- **修法**：
  1. `format_results()` 接上 `gallery.labels.tags()`／`uncertain_tags()`／`quality_label()`，
     caption 改成 `ID｜similarity｜標籤（uncertain 另列）`；快取沒有這張時顯示 `未評分`。
  2. Text Search 的 `gr.Gallery` 加 `.select()` → 下方 `gr.Markdown` 顯示該張完整標籤、
     uncertain 標籤、品質與品質描述。
  3. 兩者都要能在「無 Decider 快取」時降級（不可拋錯），因為講師的 Colab 不會有快取。
- **預估影響**：約 0.5–1.5 分。

### 缺口 2：搜尋結果與預覽沒有顯示品質（Quality 1.5 分的後半）

- **現況**：同缺口 1，`ui.py` 完全沒有引用品質欄位。
- **規格**：`Rating quality with a decision model` 的「儲存與介面顯示（1.5 分）」要求
  在一般搜尋結果與預覽中顯示評級或 `Unrated`。
- **修法**：與缺口 1 同一處實作，一併帶出 `quality_label`（`3：清晰` / `2：部分細節流失` /
  `1：難以辨認` / `Unrated`）。
- **預估影響**：約 1.5 分。

### 缺口 3：品質評分的「意外／我會給不同評級」討論還沒寫（Quality 2 分的後半）

- **現況**：notebook 6.3.5 只列出最高／最低評分並寫「請人工檢視是否合理」，
  沒有任何組員判斷的文字。`docs/` 底下的規劃文件有寫「要討論一個不同意的例子」，
  但正文沒有落地。
- **規格**：「高低分展示與討論（2 分）」要求展示最高與最低，並**討論令人意外或
  你會給出不同評級的案例**。
- **修法**：在 6.3.5 之後新增一格 markdown，寫 2 個案例，每則包含：
  1. Photo ID 與目前顯示的標籤／品質；
  2. 模型給的評級、我看了原圖之後的判斷；
  3. 為什麼不同（主體是否清楚、光線、背景複雜度、模型看的是哪個區域）；
  4. 是否影響後續使用（例如 Duplicates 的保留建議會因此翻轉）。
  **這一格必須由看過原圖的組員寫，AI 不代寫。**
- **預估影響**：約 1 分。

## 2. Step 5（Cardo 負責）— 已於 2026-12-04 22:4x 補齊

原本 main 上仍是「⚠️ 待補」的兩項，內容實際存在於 `cardo/gallery-allowed-paths`（PR #5）。
該分支基底是 `29a3cee`（29 格英文結構），不能直接合併，因此改用移植：

| 移植項目 | 處理方式 |
| --- | --- |
| 4 張截圖（查詢 1、3、5、8） | 以 notebook attachment 內嵌（原始 3.6 MB → 量化後約 1.1 MB），Colab 開檔不會破圖 |
| 非預期結果說明 | 貼回他的四段文字，Query 5／6 的 ID 對齊 QuickGELU 修正後的實際輸出 |
| A.3-5 揭露文字 | 換成他分支的新版，原文照搬（含原有拼字） |

另修正一個事實錯誤：Query 5 的預期清單把 `19261795` 列為狗，實際上那是一隻山羊，
已改為 `19225715`、`19225713`、`19332792` 三張真正的狗，可接受結果數由 1 修正為 3。

截圖是 2026-12-03 擷取，早於 QuickGELU 修正，因此相似度小數與現行索引差約 0.003、
個別名次有微調；已在 Step 5 的 markdown 如實註明，並以程式產生的表格為權威數字。

## 3. 建議執行順序

1. 缺口 1＋2（同一處程式，一次做完）→ 需要改 `ui.py`、notebook 6.6 與 Step 4 的說明，
   並重跑 notebook。
2. ~~Step 5 待補內容~~ → 已於 2026-12-04 22:4x 移植完成。
3. 缺口 3（需要組員看原圖後自己寫）。
4. 全份重跑 → `python tools/sync_submission.py` → 兩份 validate → commit → push。
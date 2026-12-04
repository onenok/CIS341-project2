# 缺口稽核（2026-12-04 22:2x）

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
| 按 Photo ID 儲存與重用 | `artifacts/decider_results.json` ＋ `question_fingerprint()` 失效機制 |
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

## 2. 附帶發現：Step 5（Cardo 負責）在 main 上仍是「待補」

- **現況**：`notebooks/gallery_dev.ipynb` 的 Step 5 章節 markdown 仍寫著
  `⚠️ 待補：查詢 1（單一匹配）` 等 4 張截圖，以及兩段「非預期結果說明」的待補提示；
  勾選清單裡「4 張截圖」「解釋每個非預期結果」兩項都還是未勾。
- **這些內容其實存在**：Cardo 的 `cardo/gallery-allowed-paths` 分支（PR #5）有
  - cell 18：4 張截圖（以 notebook attachment 內嵌，共約 5 MB base64）；
  - cell 19–21：直接呼叫 `search()` 的對照輸出，以及 Query 1–8 的逐條說明
    （單一匹配、多匹配、缺席主題三類）。
- **為什麼沒進 main**：該分支基底是 `29a3cee`（29 格英文結構），
  合併會把 main 現有的 6.1–6.6 與附錄 A 整段蓋掉；且該分支的 Step 4／5 是
  硬寫在 notebook 裡的 Gradio 程式（`allowed_paths=["C:\\"]`）與手打 Markdown 表格，
  比 main 現在的 `gallery.ui` ＋ 程式產生表格更舊。
- **修法（三選一，需組員同意）**：
  1. 由 Cardo 從**現行 main** 開新分支，只把上面三格的內容貼回 Step 5 對應位置；
  2. 由本 agent 把 cell 18–21（含 attachments）機械式移植到 main 的 Step 5，
     並在 commit message 與 Appendix A.3 註明內容來自 Cardo 的分支；
  3. 只移植文字說明與截圖檔，程式對照改用 main 現有的 5.1 表格輸出。
- **預估影響**：Step 5 5 分裡約 2–3 分。

## 3. 建議執行順序

1. 缺口 1＋2（同一處程式，一次做完）→ 需要改 `ui.py`、notebook 6.6 與 Step 4 的說明，
   並重跑 notebook。
2. `Step 5` 待補內容（先問 Cardo 選哪一種修法）。
3. 缺口 3（需要組員看原圖後自己寫）。
4. 全份重跑 → `python tools/sync_submission.py` → 兩份 validate → commit → push。
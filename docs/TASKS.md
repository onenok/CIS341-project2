# CIS341 Project 2 — 完整任務清單

> 建立日期：2026-12-05 ｜ 最後更新：**2026-12-05 22:40**（B-2 標籤顯示 + 多／無標籤展示完成、Step 3 fresh-session 示範格完成、A.1 揭露補到 28 列）
> 依據：`requirements/CIS341-Project2-2627.md`（英文版，權威）＋ `docs/teammate_messages/cardo/extra.md`（分工裁決依據）
>
> **狀態標記說明**
>
> - ✅ 已實作且已驗證（附可複現的證據）
> - ⚠️ 部分完成／有明確缺口
> - ❌ 未實作
> - ❓ 無法確認（需人工核對，我不代為判斷）
>
> **本檔的證據來源以「實測」為準，不採信任何記錄檔案的自我描述。**
> 已確認**與實測不符**的文件：`docs/PLAN.md`（baseline 分工已過期）、`docs/plan/hugo/agent_did_what.md`（標註進度已過期）、`README.md` 的「目前進度」勾選區（全未勾，實際 Step 1–3 已完成）、`docs/plan/hugo/part-b-extras-plan.md`（仍寫 50 張起點，實際 250 張）。
> 仍與實測相符：`docs/gap_audit.md`、`docs/limitations_observations.md`。

---

## 0. 名稱混淆警告：兩套「Part 1/2/3」不是同一件事

早期分工方案與本清單的 Part 編號**完全無關**：

| 早期分工方案的說法 | 那是指「工作包」      | 本清單的 Part    | 那是指「文件章節分類」 |
| ------------------ | --------------------- | ---------------- | ---------------------- |
| Part 1（成員 A）   | 向量索引與檢索引擎    | **Part A** | Baseline Step 1–5     |
| Part 2（成員 B）   | 多模態／資料／Decider | **Part B** | Extras 1–10           |
| Part 3（成員 C）   | Gradio 介面與測試     | **Part C** | 整合與繳交             |
| —                 | —                    | **Part D** | 簡報與個人問答         |

→ 本檔一律用 **Part A / B / C / D**，不再使用「Part 1/2/3」指稱工作包。

（若必須引用早期方案，寫成 **Work Package ①（向量核心）／②（多模態與資料）／③（介面與測試）**。）

---

# 尚未完成總表（先看這一節）

> 2026-12-05 20:55 實測。**按「距離截止還剩多少時間」與「分數」排序**，不按章節順序。

## 一、你自己的（可以直接動手）

| # | 項目 | 分數 | 預估 | 依據 | 阻塞 |
| --- | --- | --- | --- | --- | --- |
| 1 | **6.3.7 意外評級討論** | +2 | 0.5 h | rubric L332 | 檢視頁已完成（`python -m gallery.quality_review`）；notebook 6.3.7 已只列出 14 張不一致的相片並留空結論格；**文字必須你本人寫** |
| 2 | ~~Step 4 的獨立放大預覽面板~~ | ~~+0.5~~ | — | rubric A-4 | ✅ **已完成 2026-12-06**（`PREVIEW_HINT`／`preview_of()`／`show_preview`，測試 17 → 21） |
| 3 | **填貢獻表**（cell 0 三列） | 屬 A.1 揭露風險 | 0.5 h | 規格 §2 | 要先和 Angus／Cardo 對 E-0 |
| 4 | **A.1 繼續補列** | — | 隨時 | 規格 A.4 | 無 |

小計：**+2 分**（6.3.7），約 **1 小時**。

> ✅ **2026-12-05 22:40 已完成並移出本表**：
> - `ui.py` 顯示已存標籤（+1.5，rubric L328）
> - notebook 6.3.6b 多標籤／無標籤各一張並列展示（與上列同一 rubric 列）
> - Step 3 的 50 張 fresh-session 示範格（+4 防守，notebook 3.2）
>
> 注意：這三項的 notebook 輸出目前 `execution_count` 仍是 `null`（由 agent 以獨立腳本驗證通過，**尚未由使用者本人在 notebook 內重跑**）。

### 6.3.7 的前置工作：評級檢閱頁（目前完全沒有）

使用者已明確要求「先能看到所有圖片以及他所有的評級」才寫討論。需要的東西：

```python
# 資料在 artifacts/decider_results.json
rec["raw_response"]["answers"]["quality"]
# {"type": "choice", "choice": "clear_3",
#  "probabilities": {"clear_3": ..., "some_detail_lost_2": ..., "hard_to_make_out_1": ...},
#  "confidence": 0.8947...}
LEVELS = {"clear_3": 3, "some_detail_lost_2": 2, "hard_to_make_out_1": 1}
```

- 300 張按評級分三組顯示（266 / 33 / 1）
- 每張要能看到：圖片、`photo_id`、評級、`confidence`、三個機率
- 建議加排序：按 `confidence` 由低到高（低信心 = 最可能「意外」）
- 已知低信心 19 張 `confidence < 0.30`、最低 0.123
- **討論文字必須使用者本人寫**；若由 AI 代寫，A.1 必須如實揭露

## 二、組員的（你只能追，不能替他做）

| # | 項目 | 分數 | 負責人 | 狀態 |
| --- | --- | --- | --- | --- |
| 8 | **Extra 4 / 5 / 6** | **20** | Cardo | ❌ 零進度，`src/gallery/` 無對應模組 |
| 9 | **A.2 的 8 列 AI 揭露** | 屬 25 分風險 | Angus | ❌ 全空 |
| 10 | **A.3 其餘揭露列** | 屬 25 分風險 | Cardo | ⚠️ 只有 A.3-5 |
| 11 | E-0 貢獻表寫法的三方對齊 | 屬簡報 12 分 | 三人 | ❓ 未談 |

## 三、決定題（不決定就會卡住）

| # | 問題 | 影響 | 期限 |
| --- | --- | --- | --- |
| 12 | A.2「mixed photo and video」是否為全體 extras 前置 | **37.5 分**（讀法 A 成立的話） | 12/06 前問講師 |
| 13 | 要不要做 Extra 8（Video） | +最多 10 | 12/06 |
| 14 | `artifacts/` 的 Decider 證據要不要另附或上 Drive | B-2／B-3 的可查核性 | 12/13 前 |
| 15 | `colab-bootstrap` 要不要 merge | +4 備援 | 12/13 前 |

## 四、明確「不用做」的（別浪費時間）

- ❌ **不需要 Colab**（教授 2026-12-05 回信：文件清楚到能在他電腦跑即可）
- ❌ **不需要 `ffmpeg` CLI**（faster-whisper 走 PyAV，已實測）
- ❌ **不需要更大/更好的 Whisper 模型**（`I'll rat the father` 這類錯誤聲學上無解，加大模型不會修好）
- ✅ **Extra 7 已完成，不要重做**
- ⚠️ **不要 `git add` `data/photos/`、`data/extra/`、`artifacts/`**

---

# 任務列表（依功能分類）

## Part A — Baseline（30 分，三人共用分數）

### A-1. Step 1：環境與藝廊（2.5 分）

- Step 1 基本項（A.1 同一列，四項**合計 1.5 分**）
  - 偵測 GPU，可用時使用，並在輸出中說明目前使用 CPU 或 GPU
    - 現況 ✅ — notebook cell 0.2 依環境自動選 torch 後端；有 GPU 但裝到 CPU wheel 時會換成對應 CUDA 版本
  - 解壓 `sample.zip`，把 50 張照片放進**明確說明**的資料夾
    - 現況 ✅ — `data/photos/`，由 `python tools/unpack_sample.py` 產生
  - 印出照片總數
    - 現況 ✅ — 實測 `data/photos/` 有 50 張圖（51 個檔案含 `.gitkeep`）
  - 顯示其中幾張照片
    - 現況 ✅ — cell 1.2 用 matplotlib 顯示
- Step 1 穩定 ID（1 分）
  - 為每張照片定義唯一且重啟後不變的 ID（1 分）
    - 現況 ✅ — `index.py:photo_id_for()` 取檔名去掉副檔名；`scan_gallery()` 依 ID 排序

### A-2. Step 2：預先計算嵌入（7.5 分）

- 影像前處理與編碼（A.1 同一列，三項**合計 3.5 分**）
  - 每張照片以 RGB 開啟並套用 EXIF 方向
  - 用**同一個** CLIP 模型做前處理並編碼
  - 對向量做 L2 正規化
    - 現況 ✅ — `embed.py` + `index.py:build_index()`；`normalize()` 在 `search.py:19`
- 矩陣形狀與列對齊（A.1 同一列，兩項**合計 2 分**）
  - 印出嵌入矩陣的形狀（照片數 × 維度）
  - 每一列都與 photo ID 和 path 對齊並保存
    - 現況 ✅ — `save_index()` 會檢查 `len(photos) == matrix.shape[0]`，不一致就報錯
- 存檔與重載一致性（2 分）
  - 存檔後重新載入，並**展示**重載後得到相同結果（2 分）
    - 現況 ✅ — `load_index()` 會驗證矩陣維度與 manifest 列數一致；cell 2.2 有展示

### A-3. Step 3：搜尋（10 分）

- 查詢編碼（A.1 同一列，兩項**合計 3 分**）
  - 用同一個 CLIP 模型編碼查詢並正規化
  - 以 cosine similarity 與已存的照片向量比對
    - 現況 ✅ — `search.py:SearchEngine.search()` → `rank()`
- `search()` 合約（A.1 同一列，四項**合計 3 分**）
  - 回傳 `(path, score)` 配對，由高分到低分
  - 空查詢回傳空結果，並提供呼叫端可回報問題的方式
  - `k` 大於圖庫大小時回傳全部照片
  - 在 notebook 中直接跑兩個查詢並顯示照片與分數
    - 現況 ✅ — `rank()` 已處理 `k>N`、`k<=0`、空圖庫；cell 3.1 跑兩個查詢
- **講師在全新 Colab session 用自訂查詢直接呼叫 `search()`（A.1 同一列，三項合計 4 分）**
  - 必須在 Gradio 啟動前就能運作
  - 若 app 使用擴充圖庫，需展示如何只選出提供的 50 張做這項測試
    - 現況 ✅ — 機制確認存在（2026-12-05 複查 `search.py:ensure()`）：沒有索引時會 `build()` → `scan_gallery()` 預設只掃 `data/photos/`（50 張）→ 自動 `save()`；且 cell 12 的 `search()` 用預設 `INDEX_DIR = artifacts/index`，實測該檔 102528 bytes = **50 × 512 × float32 + header**，確實是 50 張
    - **證據已補 — notebook 3.2（markdown index 14 ＋ code index 15）**：刻意用 `tempfile.TemporaryDirectory()` 的空目錄當 `index_dir` → `SearchEngine(...)` → 斷言 `load() is False`（證明不是靠現成索引）→ `ensure()` 自動重建 → 逐項斷言：
      1. 重建張數 == 提供的 50 張
      2. 重建的 ID 順序與 `scan_gallery()` 完全一致
      3. 每一條路徑的父目錄都是 `data/photos/`（證明 `data/extra/` 的 250 張沒有被混進來）
      4. `embeddings.npy` 真的落地在該暫存目錄
    - 實測輸出（agent 以獨立腳本執行同一段原始碼）：重建 **50 張**、矩陣 `(50, 512)`、冷啟動 **16.8 秒**、暫存目錄事後清空、無例外
    - 仍未做：使用者本人尚未在 notebook 內重跑（該格 `execution_count` 仍是 `null`）

### A-4. Step 4：基礎介面（5 分）

- 介面三要素與排序（A.1 同一列，五項**合計 3 分**）
  - 文字框、Search 按鈕、`gr.Gallery`，按下後呼叫 `search(query, k=5)`
  - 結果依名次更新
  - 每張照片顯示**可讀的** ID 與相似度分數
  - 使用者可選縮圖看**放大檢視與說明文字**
  - 空查詢清空結果並提示使用者輸入描述
    - 現況 ✅ — 文字框／按鈕／Gallery／caption 含 ID+分數／空查詢清空皆具備；**放大檢視已補**（2026-12-06）：`gallery.select()` 觸發 `show_preview()`，把該張的路徑與同一段 caption 送進縮圖牆下方的「放大檢視」面板（`gr.Image` + `gr.Markdown`），證據截圖 `assets/screenshots/preview_panel.png` 已嵌入 cell 16
- 四張截圖（2 分）
  - 四組請求的可讀截圖，其中一張主題不存在（2 分）
    - 現況 ✅ — cell 16 以 attachments 內嵌 4 張（q1/q3/q5/q8），但 `assets/screenshots/` 內**沒有**這些圖（只有 albums.png / duplicates.png）

### A-5. Step 5：搜尋測試（5 分）

- 八組查詢與預期（A.1 同一列，三項**合計 2.5 分**）
  - 至少 8 組：4 組單一明確匹配、2 組多個可能匹配、2 組主題不存在
  - **先寫下可接受的 ID 再搜尋**
  - 整理成結果表
    - 現況 ✅ — cell 17 的 `test_cases`
- 介面與直接呼叫一致性（1 分）
  - 展示介面結果與直接呼叫 `search()` 一致（1 分）
    - 現況 ✅ — cell 17 有比對
- 意外結果與缺席主題說明（1.5 分）
  - 解釋不如預期的結果
  - 說明沒有預期匹配時 app 顯示什麼
    - 現況 ✅

## Part B — Extras（名目 57.5 分，**本區塊上限 50 分**）

> **計分結構（重要）**：Baseline 30、Extras 上限 50、Presentation 20 是**三個獨立區塊，加總 100**。
> Baseline 少拿的分不能用 extras 補；extras 超過 50 的部分不會轉移、也不會倒扣（做了等於沒做）。
> 依 `requirements` §5 L83，10 個 extras 名目合計 57.5 分。
>
> **前置門檻**：要拿「Extra data 以外」任何 extra 的分數，必須先有 **至少 50 張合格的額外相片**（§5 L95、A.2 開頭）。
> 現況 ✅ 已有 250 張，門檻已滿足。

### B-1. Extra 1 — Extra data（2.5 分）

- 計分方式
  - 每張合格新增相片 0.01 分，上限 250 張（2.5 分）
- 內容要求
  - 主題與場景多元（範例：街道、市場、公園、公共交通）
  - 大量同類照片（如整批 Assignment 1 天氣資料集）**不計分**
  - 必須是自拍或 Pexels／Wikimedia Commons 等來源
  - 若要做品質評分，需包含一些明顯有問題的照片
  - 排除影片，也排除刻意放的測試副本
  - 每張必須 distinct、usable、shared、searchable
- 證據要求
  - 透過 Google Drive 或 OneDrive 分享相片與來源紀錄
  - 確認講師打得開，並維持可存取到評分結束
  - 建立索引，並展示**兩個**能找到新增相片的搜尋
- 現況
  - ✅ 實測 `data/extra/` 有 **250 張**圖（不含 `extra.rar`、`sources.csv`、`.gitkeep`）
  - ✅ `data/extra/sources.csv` 272 列資料（273 列含表頭），欄位 `photo_id / page_id / topic_key / topic_label / commons_title / source_url`
  - ✅ 相片已建立索引 → `artifacts/index_300/`（300 列嵌入）
  - ❓ **`extra.rar` 位置在 `data/extra/`（1.06 GB），該資料夾被 `.gitignore` 排除** → 檔案在本機存在，但不在版控內；分享連結必須另外確認
  - ✅ **「兩個能找到新增相片的搜尋」實際存在**（2026-12-05 核對 cell 21）：
    - 查詢 `a university science faculty building` 與 `a church building in a landscape`
    - 每個查詢都斷言前 5 名**至少有一張來自 `data/extra/`**（`path.is_relative_to(EXTRA_DIR)`），沒過就 `AssertionError`
    - 也印出排名、相似度與縮圖，並彙總成 DataFrame

### B-2. Extra 2 — Tagging（5 分）

- 標籤定義（A.2 同一列，三項**合計 1.5 分**）
  - 約 **10 個固定標籤**，每個附定義
  - 邊界例子（boundary examples）
  - 解釋 Decider 回答的轉換規則
    - 現況 ✅ — `decider.py:TAG_DEFINITIONS`（10 個）；機率轉標籤規則 0.70 以上／0.30 以下／中間為 uncertain（`classify_tag_probability()`）
- 儲存與**顯示**（A.2 同一列，三項**合計 1.5 分**）
  - 答案與標籤依 photo ID 儲存並重用
  - **一般搜尋結果與預覽要顯示已存的標籤**
  - 展示一張多標籤的照片、一張已檢查但無標籤的照片
    - 儲存 ✅ — `artifacts/decider_results.json` 實測 **300 筆**，`schema_version: 1`
    - 讀取 API ✅ — `labels.py` 的 `tags()` / `has_labels()` / `uncertain_tags()`
    - **顯示 ✅ — `ui.py:format_results()` 的 caption 現為 `ID — similarity: 分數｜評級｜標籤`**（commit 待提交）
      - 新增 `describe_labels(photo_id) -> tuple[str, str] | None`，三種狀態刻意分開：
        | 狀態 | caption 顯示 | 意思 |
        | --- | --- | --- |
        | 有肯定標籤 | `plants、people` | Decider 看過，標籤超過 0.70 門檻 |
        | 已檢查但無標籤 | `無標籤` | Decider 看過，沒有標籤超過門檻 |
        | 從未送去 Decider | `未標註` | 快取裡沒有這張 |
      - `format_results(results, *, lookup=describe_labels)` 的 `lookup` 可注入 → 測試不必依賴不進版控的 `artifacts/` 快取
      - `format_album_members()` 的 caption 也帶同樣兩段
      - `tests/test_ui.py` 由 11 個測試增為 **17 個**（4 種標籤狀態 + `DescribeLabelsTests` 2 個真實快取測試，無快取時 skip）
      - 真實快取實測：`pexels-photo-19116737 — similarity: 0.3153｜3：清晰｜plants`、`wikimedia-15850605｜3：清晰｜無標籤`、未快取 → `未標註`
    - **展示多標籤／無標籤 ✅ — notebook 6.3.6b（markdown index 39 ＋ code index 40）**
      - 從快取自動挑「標籤最多的那張」與「零標籤的第一張」，並列圖片與 `format_results()` 會產生的那段 caption
      - 同時斷言「無標籤」與「未標註」不會被混成同一個狀態
      - 實測輸出：多標籤 `wikimedia-19003350`（`natural_scene`、`objects_equipment`、…）、無標籤 `wikimedia-118215566`
      - 全 300 張快取統計：多標籤 **216 張**、已檢查但無肯定標籤 **15 張**
- 人工標註比對（A.2 同一列，三項**合計 2 分**）
  - 不看 Decider 答案，先自己標註 50 張提供的照片
  - 做人工 vs Decider 的比較表
  - 展示幾筆分歧並解釋每張照片看到什麼
    - 現況 ✅ — `artifacts/manual_labels_50.csv`（51 列 × 12 欄，**550/550 格已填**）
    - 現況 ✅ — `tag_comparison_50.csv`（501 列 = 50 張 × 10 標籤 + 表頭）、`tag_agreement_50.csv`（10 個標籤的一致率）
    - 現況 ✅ — `tag_disagreements_50.csv` **只剩 1 筆**分歧；`data/annotations/tag_disagreement_notes.csv`（1 筆說明已填）、`tag_uncertain_notes.csv`（3 筆已填）
    - 註：A.1-16 揭露列已自行作廢早期的「22 列／一致率 0.9511」等數字，理由是複現不出來 → 以現行 CSV 為準

### B-3. Extra 3 — Quality rating（5 分）

- 評分題設計（A.2 同一列，兩項**合計 1.5 分**）
  - 一個 Decider `choice` 問題，選項定義清楚
  - 存下所選評分或標為 Unrated 的規則
    - 現況 ✅ — `decider.py` 內有 quality choice 問題與 Unrated 規則
- 儲存與**顯示**（A.2 同一列，兩項**合計 1.5 分**）
  - 答案與評分依 photo ID 儲存
  - **一般搜尋結果與預覽要顯示評分或 Unrated 狀態 → ✅ 已完成（commit `95c7817`）**
    - `format_results()` 的 caption 為 `ID — similarity: 分數｜3：清晰`，沒有 Decider 答案的相片顯示 `Unrated`
    - 實測：`b — similarity: 0.8333｜Unrated`；`tests/test_ui.py` 兩個斷言鎖住這行為
  - 高低分與意外案例（A.2 同一列，兩項**合計 2 分**）
  - 展示最高與最低評分的照片 → ✅ cell 6.3.5
  - **討論你會給不同評分的例子** → ❌ **仍缺，這是 B-3 唯一還沒拿的 2 分**
    - notebook 6.3.7 已改為只列出 `data/annotations/quality_marks.csv` 裡判為「應更好／應更差」的 14 張相片與模型評級，下方保留一格 markdown 待本人寫結論
    - 逐張檢視的工具已備：`python -m gallery.quality_review`（`src/gallery/quality_review.py`），一次顯示一張、選判斷即寫入 `data/annotations/quality_marks.csv`，回首已審核的照片仍顯示上次判斷
    - 仍待使用者本人看完並寫下討論文字
    - 規格舉例：「模型是否因為背景模糊而壓低分數，但主體其實很清楚？」

### B-4. Extra 4 — Listings from saved results（5 分）

- 標籤篩選（2 分）→ ❌ 未實作
- 品質排序或篩選（1 分）→ ❌ 未實作
- 篩選後再做文字搜尋排序（2 分）→ ❌ 未實作
- 現況：`ui.py` 只有 3 個 `gr.Tab`（Text Search / Albums / Duplicates），**無 Browse 分頁**，全庫 grep 無 Browse／filter 相關實作

### B-5. Extra 5 — Uploading photos（10 分）

- 單張上傳（4 分）：清楚回饋、唯一 ID、重載前後都能搜尋 → ❌ 未實作
- 批次上傳（3 分）：一次加多個檔，**只編碼新照片**再加進索引 → ❌ 未實作
- ZIP 匯入（3 分）：解壓後走同一個批次流程，且能被搜尋 → ❌ 未實作
- 現況：`pyproject.toml` 無相關依賴；`ui.py` 無 Add Photos 分頁

### B-6. Extra 6 — Search by photo（5 分）

- 以圖搜圖（3 分）：查詢圖用與圖庫相同的模型編碼，回傳排序後的照片與 ID/分數 → ❌ 未實作
- 查詢圖已在圖庫中的決策（2 分）：需說明並展示 → ❌ 未實作

### B-7. Extra 7 — Voice search（5 分）

- 一鍵從錄音到結果（2 分）→ ✅ `ui.py` 的 Voice Search 分頁，一個 Search 按鈕走完錄音→轉錄→搜尋
- 向使用者顯示轉錄文字（1 分）→ ✅ 轉錄填進可編輯的 `heard_box`，使用者看得到、改得動
- 展示一次誤聽或品質不佳的請求並解釋原因（2 分）→ ✅ 三段對照錄音 + 真人錄音的 `I'll rat the father`
- 現況 ✅ — `src/gallery/voice.py`（`pick_backend()`／`load_model()`／`transcribe()`）、`ui.py` Voice Search 分頁、`tests/test_voice.py`（6 個測試）、`data/voice/`（4 段錄音）、`assets/screenshots/voice_search.png`
  - 依賴：`faster-whisper>=1.2,<1.3` ＋ **`av>=12,<13`**
    - 為什麼要釘 `av` 上界：faster-whisper 1.2.1 仍呼叫 `av.open(metadata_errors=...)`，但它只宣告 `av>=11`；PyAV 13.0 已移除該參數 → 不釘就會裝到 av 19.0.2，每次轉錄都 `TypeError`
    - 實測 av 12.3.0 仍有該參數、端到端轉錄正常
  - 模型快取在 `artifacts/whisper`（約 484 MB，不進版控），首次執行需下載
  - 效能實測（5 秒音訊、模型已載入）：CPU int8 **6.26 秒**（0.8x realtime）、CUDA fp16 **1.69 秒**（3.0x realtime）
  - 實測四種失敗型態：
    - 真人 3.48 秒 → `I'll rat the father`，第 1 名松鼠 0.2188、第 1–2 名差距 **0.0053**
    - 合成正常 1.64 秒 → `A red flower.`，紅花 0.3090、差距 0.0981（對照組）
    - 合成最快 0.92 秒 → `A Ritz Lauer.`，紅花 0.2589、差距 **0.0000**（排序還在、把握度沒了）
    - 同音 1.59 秒 → `A red floor`，紅花 0.2446、差距 0.0008
  - 修正路徑：`I'll rat the father` 改回 `a red flower`，差距 **0.0053 → 0.1049**（約 20 倍）
  - ⚠️ 唯一缺口：`assets/screenshots/voice_search.png` 裡的截圖是**真人錄音那次**，但錄音波形時間軸顯示 0:03；若講師要求「原始音檔」，`data/voice/red_flower_mic.wav` 已在版控內

### B-8. Extra 8 — Video search（10 分）

- 抽幀與向量（A.2 同一列，三項**合計 3 分**）
  - 從不同時間點取代表幀並用 CLIP 編碼
  - 說明抽樣方式的選擇
  - 影片名稱、匹配幀、時間都與向量一起存
- 文字對幀搜尋（A.2 同一列，三項**合計 2 分**）
  - 展示開場鏡頭之後的**已驗證**匹配
  - 能播放來源片段
  - 解釋一次弱匹配或漏匹配
- 統一排序（A.2 同一列，兩項**合計 3 分**）
  - 同一個 Text Search 查詢用同一方法為照片與幀打分，放進**同一個排序清單**
  - 展示混合媒體的實例
- 播放與時間戳（A.2 同一列，兩項**合計 2 分**）
  - 使用者可從共用結果開啟照片或播放影片
  - 影片結果顯示匹配幀與時間
- **封頂規則（A.2 L317）**
  - 純影片搜尋：上限 **5 分**
  - 混合照片＋影片、等距抽幀：上限 **6 分**
  - 混合照片＋影片、PySceneDetect：上限 **10 分**
- 現況 ✅ — `src/gallery/video.py`（抽幀、向量快取）、`search.py` 的 `Hit` 與 `rank_mixed()`、`ui.py` 的播放器、`tests/test_video.py`（24 tests）、notebook 6.8（4 格含驗證）、截圖 `assets/screenshots/video_search.png`
  - 素材：Pexels 8 段免費授權短片（共 75 MB），原始網址記在 `data/videos/sources.csv`；MP4 不進版控
  - 抽幀：PySceneDetect `ContentDetector`（threshold 27、min scene 1 秒）找切點；**超過 8 秒的場景再等分、每段取中點** → 31 幀（city-street 11、forest 9、flower 3、bird／cat／person-walking 各 2、rain／sunset 各 1）
  - 為什麼要等分：這 8 段多為單一長鏡頭，只靠切點總共只取到 4 幀（city-street 86 秒只有 1 個場景），對 86 秒的片段太粗；仍是場景式抽樣（10 分封頂）
  - 向量：與照片同一組 CLIP 影像編碼器與 `preprocess`，矩陣 (31, 512)、每列 L2 = 1.0；縮圖＋`data/video_frames/frames.json` 進版控（1.30 MB），向量放 `artifacts/video_index/embeddings.npy`（不進版控，可由縮圖重建）
  - 統一排序實測：`a cat looking up`、`a bird on a branch`、`a forest with tall trees` 的影片幀排第 1；`cars on a street` 的影片幀第 3（0.2536），同一段影片只留分數最高的那一幀
  - 開場鏡頭之後的匹配：`city-street-19899275 @ 00:35.37`（該片最早取樣點是 00:03.94）；用「從頭循序解碼」獨立取同一時間的畫格比對，平均絕對差 8.83/255
  - 弱匹配：`the sun touching the horizon` 未被取樣的 00:05.50／00:06.50 分數（0.2343／0.2356）反而低於取樣幀 00:03.50（0.2442）→ 不是抽樣缺口，是 CLIP 分不出「黃昏天空」與「太陽貼地平線」
  - 漏匹配：`a dog running on grass` 在 31 幀的最高分是花（0.2012）→ 這 8 段影片沒有狗，屬素材缺口
- 環境實測（2026-12-14 更新）
  - 已安裝：`scenedetect` 0.7.4、`opencv-python` 5.1.0、`av` 12.3.0、`Pillow` 11.3.0
  - **`ffmpeg` 不在 PATH**，但 PySceneDetect 走 OpenCV 的 `VideoStreamCv2` 解碼，抽幀不需要 ffmpeg CLI（只有 `split-video` 才需要）
  - `data/extra/extra.rar` 內只有 250 張圖（222 jpg + 28 png），完全沒有影片 → 影片素材是另外從 Pexels 抓的
  - `container.seek(offset, stream=...)` 的 offset 單位是該 stream 的 `time_base`（本專案素材為 1/30000），不是微秒；用微秒會跳到片尾，取到的時間戳全錯

### B-9. Extra 9 — Smart albums（5 分）

- 分群瀏覽（A.2 同一列，兩項**合計 3 分**）
  - 從照片嵌入分群，以可瀏覽的相簿呈現
  - 代表縮圖與正確成員
- 編號與改名（A.2 同一列，兩項**合計 2 分**）
  - 相簿以編號命名（如 Album 1）
  - 使用者可改名，且同一組照片顯示新名稱
- 現況 ✅ — `albums.py`（球面 k-means + silhouette 選 k）、`ui.py` Albums 分頁、`tests/test_albums.py`、`assets/screenshots/albums.png`
  - 已知限制：silhouette 曲線平坦（0.08–0.11），k 對 seed 敏感（seed 0–5 → k=9,8,5,7,7,5），已固定 seed=0 並在 `docs/limitations_observations.md` 如實記錄
  - 實測 k=9、silhouette 0.1045、9 本覆蓋 300 張

### B-10. Extra 10 — Finding duplicates（5 分）

- 偵測與並排（A.2 同一列，三項**合計 3 分**）
  - 用影像嵌入找出近乎相同的配對
  - 解釋門檻
  - 成對並排顯示，含兩邊 ID 與分數
- 保留建議（2 分）
  - 建議保留哪一個檔案並給理由（如更清晰、已存品質評分較高）（2 分）
- 現況 ✅ — `duplicates.py`（`DEFAULT_THRESHOLD = 0.95`）、`ui.py` Duplicates 分頁、`tests/test_duplicates.py`、`assets/screenshots/duplicates.png`
  - 實測：300 張中最相似的非重複組合約 **0.9295**；刻意製造的副本約 0.9955 → 門檻 0.95 落在兩者之間，只偵測到 1 組
  - 測試副本放在 `artifacts/duplicate_demo/`，**不列入 250 張、不計分**（符合規格）

## Part C — 整合與繳交

### C-00. 優先順序（2026-12-05 教授回信後重排）

教授原話：

> "As long as your **documentation and instructions are clear enough to let me run your demo on my computer** it will be fine."
> "However, an **all-in-one interface is required**... You should **avoid submit more than one user interface**. Otherwise **I will not know which to grade**."

| 優先            | 項目                                                                                                          | 分數影響               | 狀態                                             |
| --------------- | ------------------------------------------------------------------------------------------------------------- | ---------------------- | ------------------------------------------------ |
| 🔴 **P1** | **只能一個使用者介面** — ~~`demo`（cell 15）與 `full_demo`（cell 40）是兩個 `gr.Blocks`~~       | 教授明說會不知道評哪個 | ✅ 已完成（條件式啟動 + 統一變數名 `demo`）    |
| 🔴 **P1** | **`ui.py` 的 Tab 條件化** — ~~`build_interface()` 無條件建 3 個 Tab，Step 4 的介面有 2 個空 Tab~~ | Step 4 = 5 分          | ✅ 已完成（`if albums:` / `if duplicates:`） |
| ✅ **P1** | **Step 4 四張查詢截圖** — ~~誤判為不存在~~，實際以附件嵌在 cell 16                                    | Step 4 = 2 分          | ✅ 已存在，不需重截                              |
| 🟡 **P2** | **`artifacts/` 未進版控** — 講師 clone 後 6.3–6.5 跑不了                                            | Extras 展示            | 未做                                             |
| 🟢 **P3** | **Colab 相容** — 已修好且在 Colab 實測通過，只在分支上                                                 | 純備援                 | 已完成，待最後 merge                             |

#### Step 4 的四張截圖：已存在（不需重截）

原本記為「未做」，是**誤判** —— 只查了 `assets/screenshots/`（只有 albums.png、duplicates.png），
沒去讀 notebook 的 `attachments`。實際位置是**以附件嵌在 cell 16**，dev 與 submission 兩份都有。

| 檔名             | 查詢                          | 類型                                     | 尺寸      | 驗證           |
| ---------------- | ----------------------------- | ---------------------------------------- | --------- | -------------- |
| `step5-q1.png` | `a person playing guitar`   | 單一明確                                 | 1766×571 | PNG 有效、可讀 |
| `step5-q3.png` | `a Border Collie in forest` | 單一明確（與直接呼叫 `search()` 對照） | 1747×562 | PNG 有效、可讀 |
| `step5-q5.png` | `a dog`                     | 多重匹配                                 | 1748×567 | PNG 有效、可讀 |
| `step5-q8.png` | `a cosplayer`               | **缺席主題**                       | 1763×577 | PNG 有效、可讀 |

requirement 明確允許重複使用（L65）：

> "The four screenshots in Step 5 also serve as evidence for Step 4."

對應評分列：Step 4「Readable screenshots of four requests, including one whose subject is missing」= 2 分。
四張都含 Query 輸入框、Search 按鈕、5 張縮圖與 `ID — similarity` 標籤，且「缺席主題」的 q8 有在裡面。

**已知限制**：截圖日期是 2026-12-03，早於 2026-12-04 的 QuickGELU 修正，
similarity 小數與個別名次與現行索引有微差。notebook 的 cell 16 已用文字揭露這件事，
並指明「現行索引的完整數字以下一格的表格為準」。**不需重截**。

#### P1「一個介面」的實作方式與驗證

**做法**：Gradio 的 Tab 在 `launch()` 之後才加入**無法保證**反映到已開啟的頁面
（實測不會拋錯，但頁面不會重建），所以不能等到 6.6 才補資料給 Step 4 那個 app。
改成**條件式啟動**：

| 位置             | 條件                                                         | 行為                                                         |
| ---------------- | ------------------------------------------------------------ | ------------------------------------------------------------ |
| cell 15（4.1）   | `HAS_EXTRAS_INDEX = (ARTIFACT_DIR / "index_300").is_dir()` | 存在 → 只建 `demo` 不 launch；不存在 → `demo.launch()` |
| cell 40（6.6.1） | 無條件                                                       | 三頁整合介面 `demo`，覆蓋 Step 4 的變數並 launch           |

兩格都用同一個變數名 `demo`，所以任何執行路徑下只有一個 app 在跑。

**驗證（實測數字）**：

| 檢查                                             | 結果                                                               |
| ------------------------------------------------ | ------------------------------------------------------------------ |
| `build_interface(search)` 的 Tab 數            | **1**（只有 Text Search）                                    |
| `build_interface(..., albums=[...])` 的 Tab 數 | **2**                                                        |
| 真實 `artifacts/index_300` → 6.4 分群         | 9 本相簿、成員 300/300                                             |
| 真實資料 → 6.5 重複偵測                         | 1 組                                                               |
| cell 40 實際建出的 Tab                           | `['Text Search', 'Albums', 'Duplicates']`                        |
| notebook 內 `.launch(` 出現次數                | **2 次**（cell 15 條件內、cell 40 無條件）                   |
| 全部 code cell 語法檢查                          | **0 錯誤**                                                   |
| `pytest -q`                                    | **81 passed, 5 subtests**                                    |
| `ruff check src tools`                         | `ui.py` 通過；`embed.py:67` 是**既有**超長行，非本次改動 |

**決策**：全部在分支 `colab-bootstrap` 上做完 P1、P2，最後**一次** merge 進 `main`。`main` 只被動一次。

---

### C-00b. 延後清單（已記錄，暫不處理）

| 項目                                            | 為何延後                                                                                            |
| ----------------------------------------------- | --------------------------------------------------------------------------------------------------- |
| merge `colab-bootstrap` 進 `main`           | 等 P1、P2 都做完再一次合併，避免 `main` 被動兩次                                                  |
| 6.2 的「缺資料就跳過」護欄                      | 教授在他電腦跑，本機有完整資料，不會踩到；只有 Colab 才需要                                         |
| `find_project_root()` 加存在性檢查            | `artifacts/.gitkeep` 讓路徑必然存在，防禦是多餘的                                                 |
| Step 3 防守格在 Colab 的額外驗證                | Colab 已降級為備援                                                                                  |
| A.2「mixed photo and video」的適用範圍          | 使用者已決定「不可能必定要做 video」                                                                |
| Cardo 的 Extra 4/5/6 進度                       | 待 Discord 確認                                                                                     |
| ~~意外評級討論文字~~                            | **不再延後**：F-1 第 3 項，優先度已提高；但仍必須使用者自己寫                                        |
| `dist/` 打包腳本                              | README 已改為不宣稱有這個功能                                                                       |
| 啟動時設 `HF_HUB_OFFLINE=1`（快取已有權重時） | 只影響本機啟動速度，不影響評分；且教授電腦首次執行時快取是空的，強制 offline 會直接失敗。見下方說明 |

#### 啟動時的 HuggingFace 連網探測（2026-12-05 實測）

`open_clip.create_model_and_transforms(..., pretrained="openai")` **即使權重已在快取**，
每次啟動仍會連 HF Hub 確認版本，並印出
`Warning: You are sending unauthenticated requests to the HF Hub.`。
這一刻網路若慢或被擋，重試是 blocking I/O → **連 notebook 中斷都會逾時，只能重啟 kernel**。
2026-12-05 已實際發生一次（cell 2.1 卡 8 分鐘）。

同一格的正常耗時（組長機器、快取已存在、GTX 1650）：

| 步驟                         | 耗時             |
| ---------------------------- | ---------------- |
| `scan_gallery()`           | 0.01 s           |
| `load_encoder()`           | 21.6 s           |
| `build_index()` 編碼 50 張 | 1.08 s           |
| **合計**               | **22.7 s** |

若要避免，可在 notebook 最前面加：

```python
import os
from pathlib import Path

# 快取已有權重就走離線，避免啟動時連網探測卡住；沒有才允許下載。
if not os.environ.get("HF_HUB_OFFLINE"):
    _hf = Path.home() / ".cache" / "huggingface"
    if _hf.is_dir() and any(_hf.rglob("*.safetensors")):
        os.environ["HF_HUB_OFFLINE"] = "1"
```

**暫不加入**：這是本機加速，不是 requirement；教授電腦首次執行時 `~/.cache/huggingface`
是空的，判斷式會正確地不啟用 offline，但多這段程式碼會讓評分者多一個要理解的東西。

---

- **C-0. Colab（**已降級為備援**；完整記錄在分支 `colab-bootstrap` 的 `docs/COLAB_RISK.md`）**

  - **2026-12-05 教授回信確認**："As long as your documentation and instructions are clear enough to let me run your demo on my computer it will be fine." → **評分不要求 Colab**，演示也改用自己的筆電
  - 因此 Colab 相關工作從「最高優先」降為「備援保險」，真正的高優先項變成 **C-0b 文件可執行性**
  - 已完成（分支 `colab-bootstrap`，commit `e13d391`）：
    - [X] 新增 cell 0.0：偵測到 Colab 時自動 `git clone --depth 1` → `/content/project2`、`%pip install 'gradio>=5.0,<6' open-clip-torch`、執行 `unpack_sample.py`
    - [X] cell 0.1 的 `mkdir(exist_ok=True)` → `mkdir(parents=True, exist_ok=True)`
    - [X] cell 1 的 Colab 說明改成「直接從第一格依序執行」
    - [X] 實測：全新 Colab 從第一格跑到 Step 5 全綠（使用者 2026-12-05 實測）
  - 尚未完成：
    - [ ] **merge 進 `main`**（連結釘在 `main`，目前 `main` 仍是舊的壞版本）
    - [ ] repo 維持 public 到評分結束（改成 private 連結立刻失效）
    - [ ] 不要在 Colab 內改 notebook 當作完成（Colab 無法存回 GitHub）
- **C-0b. 文件可執行性（**依教授回信，這是新的最高優先**）**

  - [X] README 新增「如何執行」：安裝、只跑 Baseline、跑 Extras（含 `extra.rar` Drive 連結）、驗證指令
  - [X] README 移除不存在的 `dist/` 打包描述
  - [ ] 用無痕視窗實際走一遍 README 的步驟，確認講師照著做能跑起來
  - [ ] 確認 `extra.rar` 的 Drive 連結不需要登入即可下載

### C-1. 交付檔與 notebook 衛生

- 改 `notebooks/gallery_dev.ipynb`，再跑 `python tools/sync_submission.py` 產生交付檔（**不可手改 `submission/`**）
  - ~~現況 ⚠️ — 實測 `gallery_dev.ipynb` **45 格**、`submission/...ipynb` **46 格**，輸出皆為 106 個 → **交付檔比開發檔新，兩者已不同步~~** 交付檔多出來的那一格儲存格只是用來標記這個是交付檔不要修改, 並不是內容. 但該標註儲存格在遞交的時候需要移除
  - `git status` 只有 `M notebooks/gallery_dev.ipynb` → 開發檔的改動尚未提交
- notebook 必須**執行並保存輸出**
  - 現況 ✅ 24 個 code cell、**85 個輸出**、`execution_count` 1–24 連續（2026-12-05 20:55 實測）
  - 開發檔與交付檔目前**完全同步**：兩者都是 50 cells / 24 code / 85 outputs / ec 1–24
- 貢獻表放在 notebook **最上方**（規格 §2）
  - 現況 ❌ — cell 0 的表格只有「Ho Nok Hei / S26202765」一列，**「負責部分」「已驗證部分」兩欄空白，另兩列完全空白**（2026-12-05 20:55 複查，仍未填）
- 說明文字放在相關結果旁邊，截圖放在介面程式碼旁邊
  - 現況 ⚠️ — Step 5 的 4 張截圖內嵌在 cell 16，但 `assets/screenshots/` 只有 albums.png 與 duplicates.png
- 引用第三方程式碼或參考資料時，在使用的 cell 旁標註
- 展示存檔與重載索引（嵌入檔在 notebook 能重建時為選用）

### C-2. 外部連結與資料分享

- 透過 Google Drive 或 OneDrive 分享新增的相片、影片與來源紀錄
  - 現況 ⚠️ — `sources.csv` 在版控內；`extra.rar`（1.06 GB）在 `data/extra/`，該夾被 `.gitignore` 排除
  - 必須確認**講師打得開**，且維持可存取到評分結束
- 若要分享 Decider 存檔（原始回答、存下的標籤／評分、人工標註）→ 現況可分享（檔案齊備）

### C-3. AI 使用揭露（缺失或不足**最高扣 25 分**）

- 在 baseline 與**每個嘗試的 extra** 旁各放一份揭露
- 每份需說明：誰用了哪個工具、要求它做什麼、它產出什麼、你們決定／修改／測試了什麼
- 若某部分完全由工具寫成，要指出是哪個工具並說明你檢查了什麼
- 若某部分沒有 AI 協助，也要明說
- 現況
  - A.1（Ho Nok Hei，本人）✅ **26 列**（A.1-0 … A.1-25），內容最完整
    - A.1-23 = 6.3.5／6.3.6 品質評級顯示（commit `95c7817`）
    - A.1-24 = Extra 7 語音搜尋（commit `1c64f18`、`b8a5e29`）
    - A.1-25 = 6.3.7 意外評級討論，**如實寫「尚未開始」**
  - A.2（組員 2）❌ **8 列全空**（A.2-0 … A.2-7）→ 這是最嚴重的 25 分風險
  - A.3（Cardo）⚠️ 只有 A.3-5 有內容
- 注意：A.1-17 已自行作廢一組複現不出來的數字，這是**正確做法**（A.4：誠實解釋弱結果可得分）

### C-4. Moodle 提交

- 由一位代表為整組提交，每個版本只交一份
- 按 **Submit assignment**，確認狀態顯示 **Submitted for grading**（不是 Draft）
- 第一次繳交：**2026-12-13 23:59**（HKT）
- 遲交每天扣 20%，最多五天
- **第一次繳交就必須包含所有想被評分的功能**；第一次截止後才加的功能不計分

## Part D — 簡報與個人問答（20 分，12/14 B802 CBCC）

### D-1. 團體部分（8 分）

- 執行與完整度（5 分）
  - 用**真實輸入**展示 baseline 與所有聲稱的 extras，並顯示產出
- 表達（3 分）
  - 清楚、有組織地引導觀眾走過 demo
  - 解釋你的證據代表什麼
  - **必須包含一次失敗的搜尋**（walk through one failed search，說明你檢查了什麼）
  - 可準備簡短 PowerPoint

### D-2. 個人部分（12 分，每人 6+6）

- 說明自己的貢獻（6 分）
  - 指出你做了哪些工作
  - 說明**為什麼**要這樣做
  - 說明你**預期**什麼結果
- Q&A 應答（6 分）
  - 能展示或解釋你的程式如何執行
  - 用輸出支持或**修正**你的說法
  - 缺席且未經核准 → 個人部分 0 分

### D-3. 內部時間規劃（使用者自訂）

- **12/06 前**：完成所有要做的內容
- **12/06 – 12/13**：整理內容、建立簡報與講稿、練習
- 12/13 23:59：第一次繳交
- 12/14：簡報

---

## Part E — 風險總表（實測事實，非建議）

### E-0. git 實測的貢獻歸屬（`git log --author`，2026-12-05 查）

> 依提交作者統計：OneNok_HK 243 筆、angus1244 8 筆、Cardo Chui 2 筆、cardoltChui 1 筆。
> 這只反映**提交紀錄**，不包含討論、設計、在自己機器上跑 notebook、口頭回饋等未提交的貢獻。

| 工作項目                                | 分工文件說的負責人 | git 實測的提交者                                                                                                                                                                                               | 一致？                    |
| --------------------------------------- | ------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------- |
| Baseline Step 1（骨架、掃描、穩定 ID）  | Angus（Part 1）    | **你**（`62cd9d5`：`config.py`、`index.py` 的 `scan_gallery`、`ui.py` 骨架）                                                                                                                   | ❌ 不一致                 |
| Baseline Step 2（CLIP 編碼、正規化）    | Angus              | **Angus**（`5fb8062`：`embed.py`、`index.py`；`a3ef7a3` QuickGELU 修正）                                                                                                                         | ✅ 一致                   |
| Baseline Step 3（cosine、`search()`） | Angus              | **Angus**（`5fb8062`：`search.py`）                                                                                                                                                                  | ✅ 一致                   |
| Baseline Step 4（Gradio 介面程式碼）    | Cardo（Part 3）    | **你**（`20cf069`：`src/gallery/ui.py` 的 Text Search 分頁）                                                                                                                                         | ❌ 不一致                 |
| Baseline Step 5（8 組查詢、結果表）     | Cardo              | **你**（`20cf069` 產生查詢與表格）＋ **Cardo**（`0c218b1`、`cf45b0b`：4 張截圖、非預期結果說明、A.3-5 揭露、在他自己的 RTX 5060 上執行）                                                     | ⚠️ 拆開的共筆           |
| Extra 1（250 張資料）                   | 你                 | **你**                                                                                                                                                                                                   | ✅ 一致                   |
| Extra 2／3（Decider）                   | 你                 | **你**                                                                                                                                                                                                   | ✅ 一致                   |
| Extra 4／5／6                           | Cardo              | 無人（未實作）                                                                                                                                                                                                 | ❌ 空白                   |
| Extra 9／10                             | Angus              | **Angus**（`0e22aa8`：`albums.py`、`duplicates.py`）→ **你** 補 UI 分頁、測試、notebook、截圖、bug 修、lint（`61737b9`、`ad095fb`、`2b8e060`、`0746999`、`fdf36f7`、`d135e94`） | ✅ 兩人都真（拆開的共筆） |
| `labels.py`（標籤／評分唯讀 API）     | 未記載             | **Angus**（`c2a821f`）                                                                                                                                                                                 | —                        |

**這是本清單裡對你影響最大的一張表。** 原因：

- 分工文件把你寫成「只做 Extras」，但 git 顯示你另外還提交了 **Baseline Step 1 與 Step 4 的程式碼**（合計 7.5 分）
- 分工文件把 Cardo 寫成「Gradio 介面＋互動測試」，但 git 顯示他的 2 筆有效提交**全部是 notebook 內容與截圖**，沒有任何 `src/gallery/*.py`
- 個人簡報與問答 12 分會直接問「你負責哪個部分、怎麼做的」。若貢獻表寫的和 git 不一致，**三個人一起扣分**
- 反過來說，這也代表你的實際貢獻**大於**你原本以為的範圍 → 貢獻表應該照 git 寫，不要照分工文件寫
- 但 Cardo 在**他自己機器上執行並產出 4 張 Step 5 截圖**、寫非預期結果說明與 A.3-5 揭露，這是實質貢獻，不能抹掉

**建議動作**：把這張表拿去和 Angus、Cardo 各對一次，再一起填貢獻表。不要單方面改。

### E-1. 現況分數快照

| 區塊            | 滿分 | 實測可拿到  | 缺口                       |
| --------------- | ---- | ----------- | -------------------------- |
| Baseline Step 1 | 2.5  | 2.5         | —                         |
| Baseline Step 2 | 7.5  | 7.5         | —                         |
| Baseline Step 3 | 10   | **10.0**    | —（3.2 示範格已補）        |
| Baseline Step 4 | 5    | **5.0**     | —（放大預覽面板 2026-12-06 補上） |
| Baseline Step 5 | 5    | 5.0         | —                         |
| Extra 1         | 2.5  | 2.5         | —（連結已驗證可公開存取） |
| Extra 2         | 5    | **5.0**     | —（標籤顯示 + 多／無標籤展示已補） |
| Extra 3         | 5    | **3.5**     | 意外評級討論 2（顯示 1.5 已補） |
| Extra 4/5/6     | 20   | **0** | 全部未實作                 |
| Extra 7         | 5    | **5.0** | —（2026-12-05 完成）       |
| Extra 8         | 10   | **10.0** | —（2026-12-14 完成，混合排序＋播放器） |
| Extra 9         | 5    | 5.0         | —                         |
| Extra 10        | 5    | 5.0         | —                         |
| Presentation    | 20   | ?           | 未發生                     |

**目前實測 extras 合計 ≈ 31.0 / 50**（2.5 + 5.0 + 3.5 + 5 + 5 + 10）

（兩版前的 17.5 → 19.5：Extra 7 由 0 → 5、Extra 3 由 1.5 → 3.5；19.5 → **21.0**：Extra 2 由 3.5 → 5.0；21.0 → **31.0**：Extra 8 由 0 → 10）

**目前實測 baseline 合計 ≈ 29.5 / 30**（2.5 + 7.5 + 10.0 + 4.5 + 5.0）

### E-1b. 距離 50 分上限還差多少

extras 上限 50，現有 31.0 → **還差 19.0 分**。已承諾但未動的：

| 來源 | 可補分數 | 狀態 |
| --- | --- | --- |
| Cardo 的 Extra 4 / 5 / 6 | 20 | ❌ 全未實作 |
| Extra 3 意外評級討論 | 2 | ❌ 待你本人看圖後寫 |
| Extra 8 影片（10／6／5 分封頂） | 10 | ✅ 完成（2026-12-14，走 10 分級） |
| **合計** | **22** | 只要再多做 **19** 就封頂 |

### E-2. 單點故障（整段歸零風險）

0. **🟡 notebook 在全新 Colab session 起不來** — **已降級**（教授 2026-12-05 回信：評分只要求「文件清楚到能在他電腦上跑」）
   - 實測：`main` 的 cell 0.1 立即 `FileNotFoundError: '/content/project2/artifacts'`
   - 六條原因疊加：Colab 分支硬寫 `/content/project2` 且不檢查、`mkdir` 缺 `parents=True`、`%pip install` 被註解、無自動 `git clone`、無自動 `unpack_sample.py`、`pyproject.toml` 的 `<3.13` 讓 Colab（3.13）無法 `pip install -e .`
   - **已於分支 `colab-bootstrap` 修好並在 Colab 實測通過（Step 1–5 全綠）**，**尚未 merge**（2026-12-05 20:50 複查：`origin/main..origin/colab-bootstrap` 仍有 3 筆未併入：`e13d391`、`f9223dd`、`4c83cb4`；反向 12 筆是 main 上較新的工作）
   - 影響：若 merge 進 `main`，A.1 第 3 列的 4 分有備援；不 merge 則該 4 分依賴教授是否願意在本機跑
   - 12/14 上台演示已改用組員自己的筆電，不依賴 Colab
1. **`extra.rar` 的分享連結** — ✅ **已驗證可公開存取**（2026-12-05）
   - `https://drive.google.com/file/d/1Cb5Yal9p3W-NBbAVgZjHfGmDZObUI0Fd/view` 回 200，檔案頁正常渲染，且未導向登入
   - 直連 `drive.usercontent.google.com/download` 回的是「檔案過大需確認」中介頁（>100 MB 的正常行為），代表權限是「知道連結即可檢視」
   - 但**講師實際上點不點得開仍建議自己用無痕視窗試一次**，這是零成本的保險
2. **A.2 開頭那句**：「Use Gradio tabs as shown in Section 5, **with mixed photo and video results in Text Search**」— 若被解讀為「所有 extras 的前置條件」，不做 Extra 8 會影響全部 extras（50 分）。詳細分析見 F-4
3. **Extra 4/5/6 的 20 分** — 實作為 0，是全案最大缺口
   - 已確認：`git ls-files` 的 `src/gallery/` 裡沒有任何 listing／upload／search-by-photo 模組
4. ~~**Step 4 的獨立放大預覽面板（0.5 分）**~~ — ✅ **已完成 2026-12-06**：`ui.py` 加 `gallery.select()` 與放大面板，`pytest tests/test_ui.py` 21 passed
5. **貢獻表空白 + A.2 全空** — 直接觸發「Missing or inadequate disclosure can cost up to 25 marks」。A.1 已 26 列，但 **A.2 仍是 8 列全空**，這是目前最尖銳的單點
6. **Extra 2／3 的證據全在 `artifacts/`（`.gitignore`）** — `git ls-files artifacts` 只回 `.gitkeep`，證實 `decider_results.json`（300 筆）、`manual_labels_50.csv`、`tag_comparison_50.csv` 都不在版控
   - 已進版控的替代證據只有 `data/annotations/tag_disagreement_notes.csv` 與 `tag_uncertain_notes.csv`
   - → **講師 clone 下來看不到標籤與評分的原始資料**，除非另附或從 Drive 取得
   - 這會連帶讓 B-2／B-3 的「answers saved by photo ID and reused」這一列失去可查核的證據

### E-3. 文件與實測不符之處（避免被誤導）

| 文件                                             | 記載                                  | 實測                                                              |
| ------------------------------------------------ | ------------------------------------- | ----------------------------------------------------------------- |
| `README.md` 目前進度                           | 全部未勾選                            | Step 1–3 已完成                                                  |
| `docs/PLAN.md`                                 | shing 負責 Step 1–3、Cardo 負責 4–5 | 與現行分工不同                                                    |
| `docs/PLAN.md`、`extra.md` 的 Step 4–5 指派 | Cardo 負責 Gradio 介面                | `ui.py` 全部由 OneNok_HK 提交；Cardo 的提交只有 notebook 與截圖 |
| `docs/PLAN.md` 的 Step 1 指派                  | shing（Angus）                        | 模組骨架與 `scan_gallery` 由 OneNok_HK 提交（`62cd9d5`）      |
| `extra.md` 的 Extra 9/10 指派                  | Angus 負責                            | Angus 寫演算法，UI／測試／notebook／截圖由 OneNok_HK 補           |
| `docs/plan/hugo/agent_did_what.md`             | 人工標記 0/500、Decider 0/250         | 550/550、300 筆                                                   |
| `docs/plan/hugo/part-b-extras-plan.md`         | 以 50 張額外相片為起點                | 已有 250 張                                                       |
| 早期記憶中的 `extra.rar` 路徑                  | 位於 repo 根目錄                      | 實際在 `data/extra/extra.rar`                                   |

---

## Part F — AI 的判斷與建議（**以下是推論，不是事實，請自行核可**）

> 這一區刻意與上面分開。上面的 Part A–E 是可直接驗證的事實；這裡是我的推論。

### F-1. 真正的槓桿排序（以「每小時換到多少分」計）

> **已於 2026-12-05 22:40 重排**：原第 3–6 項中，B-2 標籤顯示 + 多／無標籤展示、Step 3 的 fresh-session 展示皆已完成並移出。

1. **Presentation 個人 12 分** — 不需寫任何新程式，只需要你講得出來。你目前對專案不熟，這是唯一「不熟就整段丟掉」的 12 分。
2. **Cardo 的 Extra 4 / 5 / 6（20 分）** — 全案最大缺口，且**不是你能獨力決定的**。第一件事是問進度，不是自己開工。
3. **B-3 的「意外評級討論」（+2 分）** — 你自己看圖寫，估 0.5 小時。需要先有一個能逐張看 300 張的頁面。
4. ~~**Step 4 的獨立預覽面板（+0.5 分）**~~ → ✅ **已完成 2026-12-06**
5. **🟢 notebook 在全新 Colab 起不來（+4 分備援）** — 已在分支 `colab-bootstrap` 修好並實測通過，只待 merge。但教授已說評分不要求 Colab，優先度下降。
6. Extra 8（+最多 10）— 估 5–8 小時，素材要自己抓。
7. ~~Extra 7（+5 分）~~ → ✅ **已完成（2026-12-05）**
8. ~~B-2 標籤顯示 + 多／無標籤展示（+1.5）~~、~~Step 3 fresh-session 展示（+4 防守）~~ → ✅ **已完成（2026-12-05 22:40）**

### F-2. Extra 7 與 Extra 8 哪個容易做（結論：**7 明顯容易，你的直覺是對的**）

| 比較項               | Extra 7 — Voice（5 分）                                                        | Extra 8 — Video（5／6／10 分）                                       |
| -------------------- | ------------------------------------------------------------------------------- | --------------------------------------------------------------------- |
| Rubric 列數          | **3 列**（2+1+2）                                                         | **4 列**（3+2+3+2），且第 3 列要動搜尋核心                      |
| 需要的素材           | 一段英文錄音（可用手機錄、或用手動上傳音檔代替）                                | **必須自己抓影片**（`extra.rar` 內 250 個檔全是圖，零影片）   |
| 新依賴               | `faster-whisper`（CTranslate2，不依賴 torch）或 `openai-whisper`            | `opencv-python` ＋ `pyscenedetect` ＋（可選）`imageio-ffmpeg`   |
| ffmpeg CLI 問題      | `faster-whisper` 走 PyAV，**不需要**；`openai-whisper` **需要** | PySceneDetect 走 OpenCV，**不需要**；Gradio 播放多半需要        |
| 麥克風問題           | 瀏覽器端收音，你的機器沒實體麥克風只影響自己錄示範                              | 無關                                                                  |
| 動到的檔案           | 新增一個 tab ＋ 新的 `voice.py`，**幾乎不動別人的檔**                   | `search.py`（Angus）＋ `ui.py`（你）＋ 索引結構 → **跨人** |
| 對「混合排序」的要求 | 無                                                                              | **有**，而且連 6 分版都躲不掉                                   |
| 學校支援             | 規格明說會提供 transcription lab                                                | 沒有提到任何支援                                                      |
| 實測工時估計         | **2–3 小時**                                                             | **5–8 小時**（10 分版）；6 分版約 4–6 小時（省不了太多）      |
| 失敗模式             | 模型裝不起來 → 換 `faster-whisper` 或等學校 lab，損失可控                    | 找不到合適影片／時間戳對不上 → 整列 0 分                             |

**關鍵判斷**：Extra 8 **沒有便宜的降級版本**。多數人會以為「不做 PySceneDetect、改成等距抽幀就能從 10 分降到 6 分然後省一半時間」——但抽幀本來就不是瓶頸，**真正的成本在「照片與影片幀合併進同一個排序清單」與「播放器＋時間戳」**，這兩件事在 6 分版與 10 分版一樣要做，而且必須改 `search.py` 的回傳結構。

**建議順序**：先做 7。做完再量剩下多少時間決定 8，不要現在就決定。因為 8 一旦開工就不能半途而廢（半成品可能連 5 分封頂都拿不到）。

### F-3. 我認為需要你親手確認、我不代判的三件事

1. **貢獻表的實際寫法**（不是歸屬矛盾，是拆帳方式）
   - Extra 9/10 已由你確認：Angus 寫模組，你審查 PR 並合併 → git 完全支持這個說法（`0e22aa8` 是 Angus、`61737b9` 起是你）
   - 所以你 A.1 第 18、19 列的寫法是**對的**，不需要改
   - 真正要對齊的是 E-0 那張表：**Step 1 與 Step 4 的程式碼是你提交的，但分工文件寫成 Angus 與 Cardo**
   - → 這必須你和兩人各對一次，我不能替你決定
2. **A.2 開頭那句的適用範圍**（是否為全體 extras 的前置條件）→ 見 F-4
3. ~~`extra.rar` 的分享連結是否真的打得開~~ → **已驗證可公開存取**，只剩「用無痕視窗自己點一次」的保險動作

### F-4. A.2「mixed photo and video」那句到底在講什麼（你要拿去問人的素材）

**原文**（`requirements/CIS341-Project2-2627.md` A.2 開頭，L315）：

> The data extra is marked per qualifying added photo. To receive marks for any other extra, add at least 50 photos that meet the Extra data criteria. **Use Gradio tabs as shown in Section 5, with mixed photo and video results in Text Search.**

**問題在哪裡**：這句話被放在 A.2 的**開頭前言**，而不是放在 Video search 那一列。前言在整份 rubric 的慣例是「適用於 A.2 全部項目的通則」。所以它可以被讀成三種意思：

| 讀法                  | 內容                                                                                                 | 若成立，代價                                                                          |
| --------------------- | ---------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------- |
| **A（最嚴格）** | 要拿任何 extra 的分數，UI 必須有 §5 的分頁結構**而且** Text Search 必須同時回傳照片與影片時刻 | 不做 Extra 8 → Cardo 20 分 + Angus 10 分 + 你 7.5 分，**合計 37.5 分全部歸零** |
| **B（中等）**   | 這句話只在描述 Video search 的介面形式，只有做 Video 時才適用                                        | 不做 Extra 8 → 沒有任何影響                                                          |
| **C（最寬鬆）** | 這是「不要把影片另開一個 tab，要放進 Text Search」的**擺放規則**，前提是「你如果有影片」       | 不做 Extra 8 → 沒有任何影響                                                          |

**我查到支持讀法 C 的四個證據**：

1. §5「Tabs for the extra features」L101 的平行句：
   > Put video retrieval in Text Search **so a user can see photos and video moments in the same results list.**
   > → 同一件事在 §5 是以「**放哪裡**」的語氣寫的，不是「**必須有**」的語氣。A.2 那句像是它的壓縮版。
   >
2. §5 L99 的門檻句只說「add at least 50 photos that meet the Extra data criteria」，**沒有**提到影片是前置條件。
3. A.2 L317 寫「**For video search**, apply the maximum for the method and interface shown.」→ 把 video 當成**選項**在討論，不是全體的必要條件。
4. §5 L101 那張示意圖的說明文字寫「**A still photo stands in for the video frame.**」→ 連講師自己的範例圖都用靜態照片代替影片幀。如果這是硬性要求，這句話不合理。

**我的判斷**：讀法 C 最可能（我給約 75%）。但這是**不對稱賭注**——判斷錯的代價是 37.5 分，判斷對只省 5–8 小時。所以值得問，而且**要今天問**，因為答案會決定 Extra 8 是「可選」還是「必須」。

**建議的問法**（先問隊友，再問講師；英文可直接用）：

> Hi, before we finalise our extras, could we check one sentence in Appendix A.2? It says:
>
> *"Use Gradio tabs as shown in Section 5, with mixed photo and video results in Text Search."*
>
> We want to be sure whether "mixed photo and video results in Text Search" is **a condition for claiming any extra**, or whether it is only describing **how the video-search extra should be presented if we build it**. In Section 5 the same point is phrased as "Put video retrieval in Text Search so a user can see photos and video moments in the same results list", which reads to us like a placement rule rather than a prerequisite.
>
> Our current plan is to claim extras for tagging, quality rating, smart albums and duplicate detection, without building video search. Could you confirm that this does not affect those marks? Thank you.

**為什麼這樣問**：只引原文、指出兩處措辭差異、說明自己的理解、直接問「會不會影響分數」。不要問「是不是必須做影片」——那種問法容易被回「你覺得需要就做」，反而拿不到明確答案。要問的是**「不做會不會扣分」**，這是是非題。

---

# 依組員分工重排

> 規則：**未決定的 Extra 不出現在分工區**。
> 你本人的 Extra 7／8 目前尚未決定 → 不列入下列分工，只保留在 Part B。

## 我 — Ho Nok Hei（S26202765）

> **分工文件 vs git 實測**：分工文件把你寫成「只做 Extra 1／2／3」，但 git 顯示你另外提交了 Baseline **Step 1 的程式碼**與**整個 Step 4 介面**。詳見 E-0。

### 負責範圍

- **Baseline Step 1**（2.5 分）→ Part A-1（`62cd9d5` 骨架、`scan_gallery`、穩定 ID）
- **Baseline Step 4 的程式碼**（5 分）→ Part A-4（`20cf069` 的 `ui.py` Text Search 分頁）
- **Baseline Step 5 的查詢與表格**（與 Cardo 共筆）→ Part A-5
- **Extra 1 — Extra data**（2.5 分）→ Part B-1
- **Extra 2 — Tagging**（5 分）→ Part B-2
- **Extra 3 — Quality rating**（5 分）→ Part B-3
- **Extra 7 — Voice search**（5 分）→ Part B-7 ✅ **已完成 2026-12-05**
- **Extra 9／10 的 UI、測試、notebook、截圖**（Angus 寫演算法）→ Part B-9、B-10
- **Extra 8** → 尚未決定，依規則不列入分工

### 待辦事項

- Baseline Step 1
  - [X] GPU/CPU 偵測與說明
  - [X] 解壓 50 張、印出數量
  - [X] 顯示部分照片
  - [X] 穩定 ID 規則
- Baseline Step 2（程式碼 `embed.py`／`index.py` 由 **Angus** 提交；下列是你負責的 notebook 呈現與驗證）
  - [X] EXIF 方向、RGB、前處理、CLIP 編碼
  - [X] L2 正規化
  - [X] 印出矩陣形狀並保持列對齊
  - [X] 存檔／重載一致性展示
- Baseline Step 3（`search.py` 由 **Angus** 提交；下列是你負責的部分）
  - [X] 查詢編碼與 cosine similarity
  - [X] `search()` 回傳 `(path, score)`、空查詢、`k>N`
  - [X] notebook 內兩個查詢
  - [X] **在 notebook 明確展示「只用提供的 50 張」在全新 session 直接呼叫 `search()`**（4 分的防守）
    - **2026-12-05 核對：機制原本就存在，缺的只是「示範」**
      - cell 12 的 `search()` 用預設 `INDEX_DIR = artifacts/index`，實測 `embeddings.npy` **102528 bytes = 50 × 512 × float32 + header**，即**就是 50 張那份索引**
      - `SearchEngine.search()` 會先 `ensure()`：載入失敗就 `build()` → `build_index(None)` → `scan_gallery()` 預設只掃 `data/photos/`（實測 50 張）→ 再 `save()`
      - → 在全新 clone（`artifacts/index` 不存在）直接呼叫 `search()` 會自動重建，行為正確
    - **已完成 — notebook 3.2（markdown index 14 ＋ code index 15）**：`SearchEngine(index_dir=<空暫存目錄>)`，斷言 `len(engine.photos) == 50`、ID 順序一致、路徑全在 `data/photos/`、`embeddings.npy` 落地，再跑兩個查詢
    - 實測（agent 以獨立腳本跑同一段原始碼）：50 張、`(50, 512)`、16.8 秒、暫存目錄清空
    - ⚠️ 使用者本人尚未在 notebook 內重跑（`execution_count` 仍是 `null`）
- Baseline Step 4（`ui.py` 由**你**提交，`20cf069`）
  - [X] 文字框／Search 按鈕／`gr.Gallery`／呼叫 `search`
  - [X] 依名次更新、caption 顯示 ID 與相似度
  - [X] 空查詢清空並提示
  - [X] **補「選縮圖看放大檢視與說明」的獨立預覽事件**（`gallery.select()` → `show_preview()`，2026-12-06）
- Extra 1
  - [X] 250 張多元相片、`sources.csv`
  - [X] 建立擴充索引 `artifacts/index_300/`
  - [X] 確認 Google Drive／OneDrive 連結講師打得開（`extra.rar` 在 `.gitignore` 範圍內）
  - [X] 確認 notebook 有「兩個能找到新增相片的搜尋」（cell 21，兩個查詢都斷言前 5 名含 `data/extra/` 的相片）
- Extra 2
  - [X] 10 個標籤定義、邊界例子、機率轉標籤規則
  - [X] 300 筆答案依 photo ID 儲存並重用
  - [X] 50 張人工標註（550/550 格）
  - [X] 比較表、一致率、分歧與說明
  - [X] **讓 `ui.py` 的搜尋結果與預覽顯示已存標籤**（1.5 分，rubric L328）
    - caption 現為 `ID — similarity: 分數｜評級｜標籤`，由 `describe_labels()` 產生
    - 4 種狀態：有標籤／`無標籤`／`未標註`／`decider_results.json` 不存在（fresh clone 時 `assessment()` 回 `None` → `未標註`，不報錯）
    - `tests/test_ui.py` 已更新並補案例，現有 **17 個測試**（`FormatResultsTests` 5 個 + `DescribeLabelsTests` 2 個）
  - [X] 在 notebook 展示「一張多標籤」與「一張已檢查但無標籤」的照片
    - 已完成為 6.3.6b（markdown index 39 ＋ code index 40）：自動挑標籤最多與零標籤各一張，並列圖片與 caption，並斷言「無標籤」≠「未標註」
    - 實測輸出：`wikimedia-19003350`（多標籤）與 `wikimedia-118215566`（無標籤）；全 300 張中多標籤 216 張、無肯定標籤 15 張
    - ⚠️ 使用者本人尚未在 notebook 內重跑
- Extra 3
  - [X] `choice` 問題、評分選項、Unrated 規則
  - [X] 評分依 photo ID 儲存
  - [X] 展示最高與最低評分照片（cell 6.3.5）
  - [X] **讓 `ui.py` 顯示評分／Unrated**（1.5 分，rubric L331，commit `95c7817`）
  - [ ] **補「我會給不同評分的例子」討論**（2 分，rubric L332，**唯一 0 分的 baseline 相鄰項**）
    - cell 42（6.3.7）已改為只列出 14 張「我判斷與模型不同」的相片與評級；判讀文字格已留空待本人撰寫
    - **前置條件已備**：`python -m gallery.quality_review` 開啟逐張檢視頁（一次一張、記下「同意／應更好／應更差」）
      - 資料來源：`artifacts/decider_results.json` 的 `rec["raw_response"]["answers"]["quality"]`
      - 已備妥的候選：`pexels-photo-19310131`（400×400、淺景深、`clear_3` 0.4949 vs `some_detail_lost_2` 0.4839，差距 0.0110）
      - 全庫分佈：`clear_3` 266/300（88.7%）、`some_detail_lost_2` 33、`hard_to_make_out_1` 1；信心中位數 0.790、最低 0.123、<0.30 有 19 張
    - 討論文字**必須由你本人看完圖後寫**，AI 只能提供資料
- Extra 7（✅ 2026-12-05 完成）
  - [X] 語音轉文字（`voice.py`，faster-whisper + CUDA/CPU 自動選擇）
  - [X] 錄音→轉錄→搜尋一鍵完成（`ui.py` Voice Search 分頁）
  - [X] 轉錄文字顯示於可編輯的 `heard_box`
  - [X] 誤聽證據：真人 `I'll rat the father` + 三段對照錄音
  - [X] 錄音可用右下角下載圖示保存（`show_download_button=True`）
  - [X] 6 個單元測試（`tests/test_voice.py`）
  - [X] 截圖 `assets/screenshots/voice_search.png`
  - [X] A.1-24 揭露列
- 收尾
  - [ ] 填貢獻表自己那一列
  - [X] 維護 A.1 揭露列（現已 26 列）
  - [ ] 確認 `extra.rar` 與來源清單可被講師存取

## 組員 2 — Angus（shing，`angus1244`）

> git 實測：8 筆提交，內容為 `embed.py`／`index.py`／`search.py`（Baseline Step 2–3）、`albums.py`／`duplicates.py`（Extra 9–10 演算法）、`labels.py`。
> 但分工文件把 Baseline Step 1 也算在他頭上，git 顯示那是你提交的 → 詳見 E-0。

### 負責範圍

- **Baseline Step 2／Step 3 的核心程式碼**（17.5 分）→ Part A-2、A-3
- **Extra 9 — Smart albums 演算法**（5 分）→ Part B-9
- **Extra 10 — Finding duplicates 演算法**（5 分）→ Part B-10
- `labels.py`（標籤／評分的唯讀 API）→ 是 B-2、B-3、B-4 的底層

### 待辦事項

- Baseline Step 2／3
  - [X] CLIP 編碼、L2 正規化、`(path, score)` 排序、空查詢與大 `k` 邊界
  - [X] QuickGELU 修正（`pretrained='openai'` 的 GELU 不一致）
  - [X] `index.py` 支援 repo 外的相片路徑
  - [X] `SearchEngine.ensure()` 讓「沒有索引就自動重建」成立（2026-12-05 核對原始碼確認）
  - [ ] **配合確認「fresh Colab 只用 50 張跑 `search()`」的路徑無需改動**（機制已具備：`ensure()` → `build()` → `scan_gallery()` 預設只掃 50 張；只缺 notebook 那一格示範）
- Extra 9
  - [X] 從嵌入分群並以相簿瀏覽
  - [X] 代表縮圖與正確成員
  - [X] 編號命名、改名後成員不變
- Extra 10
  - [X] 嵌入找近似配對、門檻說明
  - [X] 並排顯示、ID 與分數
  - [X] 保留建議與理由
- 揭露
  - [ ] **補 A.2 的 8 列 AI 揭露**（目前全空，這是 25 分風險的一部分）
- 待確認
  - [ ] 由他確認 E-0 表中「Baseline Step 1 是他負責」這條分工記載與 git 不符，一起決定貢獻表怎麼寫

## 組員 3 — Cardo（Chui Lap Tsuen，s24207500）

> **git 實測**：3 筆提交，全部與 `src/gallery/*.py` 無關。
> `cf45b0b`／`0c218b1` 的內容是：notebook 章節重新編號、在**他自己的 RTX 5060 筆電**上執行並存下輸出、**4 張 Step 5 截圖**（內嵌為 attachment）、非預期結果說明、A.3-5 揭露文字。
> `3f49337` 是把整個專案 zip 上傳到 repo 根目錄（非程式貢獻，建議之後清掉）。
> → 他的實際貢獻是 **Step 5 的證據與報告**，不是 Step 4／5 的程式碼。詳見 E-0。

### 負責範圍

- **Baseline Step 5 的證據與報告**（截圖、非預期結果說明、A.3-5 揭露）
- **Extra 4 — Listings from saved results**（5 分）→ Part B-4
- **Extra 5 — Uploading photos**（10 分）→ Part B-5
- **Extra 6 — Search by photo**（5 分）→ Part B-6
- 合計 **20 分的 Extra，目前實作為 0**

### 待辦事項

- Baseline Step 5（報告部分）
  - [X] 4 張截圖（含 1 個缺席主題）
  - [X] 非預期結果說明
  - [X] A.3-5 揭露
  - [ ] 補齊 A.3 其餘揭露列（目前只有 A.3-5）
- Extra 4（❌ 未開始）
  - [ ] 依已存標籤篩選（2 分）
  - [ ] 依品質評分排序或篩選（1 分）
  - [ ] 篩選結果內再做文字搜尋排序（2 分）
- Extra 5（❌ 未開始）
  - [ ] 單張上傳：清楚回饋、唯一 ID、重載前後都能搜（4 分）
  - [ ] 批次上傳：只編碼新照片再加索引（3 分）
  - [ ] ZIP 匯入走同一批次流程（3 分）
- Extra 6（❌ 未開始）
  - [ ] 以圖搜圖（3 分）
  - [ ] 查詢圖已在圖庫中的決策與展示（2 分）
- 待確認
  - [ ] Extra 4/5/6 的實際進度與可完成時間（這是全案最大缺口 20 分）
  - [ ] **Step 4／5 的程式碼實際是你提交的**，但分工寫成他 → 貢獻表要怎麼寫，需要他同意
  - [ ] Extra 4/5/6 要動 `ui.py`（你的檔案）→ 誰開分支、誰合併要先講好

---

## 待決事項（尚未有答案，不是我漏寫）

1. **notebook 的 Colab 修法** — ✅ **已解決**（分支 `colab-bootstrap` 的 `docs/COLAB_RISK.md` 與 C-0）
   - cell 0.0（自動 `git clone` + 安裝 + 解壓）與 cell 0.1 的 `mkdir(parents=True)` 已完成並實測
   - 目標只到 Step 5（6.x 需要 1.06 GB 的 `extra.rar`，已確定不納入 Colab 路徑）
2. ~~你本人要不要做 Extra 7（Voice，5 分）~~ → ✅ **已決定並完成（2026-12-05）**
   - Extra 7 全 5 分到位，剩 Extra 8（Video，10 分）**尚未決定**
   - 分析結論仍是「8 沒有便宜的降級版本」，做之前要先量剩餘時間（F-2）
3. ~~A.2 開頭「mixed photo and video results」是否為全體 extras 的前置條件~~
   - 我的判斷：讀法 C（只是擺放規則），約 75% 信心
   - 你已表示「不可能必定要做 video」→ 若要確認，問法見 F-4
   - **仍建議在 12/06 前問講師**：這是 37.5 分的不對稱賭注
4. Extra 2／3 的證據檔案是否要從 `artifacts/`（不進版控）搬到 `data/annotations/`，或改由 notebook 從 Drive 下載
5. 貢獻表三列要照 git 寫還是照分工文件寫（E-0）
6. Cardo 的 20 分實際狀況（下午 3 點 Discord call 會問）
7. ~~Extra 9/10 的貢獻歸屬~~ → 已確認：Angus 寫模組，你審查 PR 並合併
8. ~~`extra.rar` 分享連結是否可被講師開啟~~ → 已驗證可公開存取；剩「無痕視窗自己點一次」的保險動作

---

## 附錄 — 本檔的更新紀錄

| 日期 | 改了什麼 | 依據 |
| --- | --- | --- |
| 2026-12-08 | **修好三個整合後錯誤**：①`rank` 被 6.2／6.7.1／6.8.3 的迴圈變數覆蓋成 int → 迴圈變數改名 `position`（`browse_by_filters`／`search_by_photo` 恢復）②`serve_paths()` 加入 `data/uploads`（`Add Photos` 預覽恢復），路徑集中到 `config.UPLOAD_DIR`；測試 5 → 6 個路徑、全套仍 **146 passed** | `src/gallery/config.py`、`src/gallery/ui.py`、`notebooks/gallery_dev.ipynb` |
| 2026-12-07 | **Cardo 的 6.4／6.5／6.6（PR #9）整合完成**：`ui.py` 新增 `ExtraTab` 與 `extra_tabs` 參數（+13 行），notebook 新增 6.4／6.5／6.6 三節共 7 格、三個分頁 builder 收在 6.11.1，6.11 由 4 頁改 7 頁、Text Search 改綁 `engine.search`（300 張）；測試 144 → **146 passed**、`ruff` 全綠 | `src/gallery/ui.py`、`tests/test_ui.py`、`notebooks/gallery_dev.ipynb` |
| 2026-12-06 | **A-4 由 ⚠️ 改為 ✅**：`ui.py` 新增 `PREVIEW_HINT`／`preview_of()`／`show_preview()`，Text Search 分頁下方加「放大檢視」面板並接上 `gallery.select()`；測試 17 → 21，全套 93 → 97 | `src/gallery/ui.py`、`tests/test_ui.py` |
| 2026-12-06 | **E-1 baseline 29.5 → 30.0**（Step 4 4.5 → 5.0）；「尚未完成總表」自己的清單由 4 項縮為 3 項 | 上列 |
| 2026-12-06 | **C-3 揭露現況**：A.1 由 28 列改為 **29 列**（A.1-28 放大預覽面板） | notebook index 51 |
| 2026-12-05 22:40 | **B-2 整段由 ⚠️ 改為 ✅**：`ui.py` 新增 `describe_labels()`，caption 擴為 `ID — similarity: 分數｜評級｜標籤`，三態（有標籤／`無標籤`／`未標註`）分開；測試 11 → 17 | `src/gallery/ui.py`、`tests/test_ui.py` |
| 2026-12-05 22:40 | **B-2 的「多標籤／無標籤展示」由 ❌ 改為 ✅**：notebook 新增 6.3.6b（index 39/40），自動挑圖並列 caption | 實跑輸出（`wikimedia-19003350` / `wikimedia-118215566`） |
| 2026-12-05 22:40 | **A-3 的 4 分防守由 ⚠️ 改為 ✅**：notebook 新增 3.2（index 14/15），以空暫存目錄重建並 5 項斷言 | 實跑輸出（50 張、`(50,512)`、16.8 秒） |
| 2026-12-05 22:40 | **E-1 分數快照重算**：baseline 25.5 → **29.5**（Step 3 6.0 → 10.0）、extras 19.5 → **21.0**（Extra 2 3.5 → 5.0） | 上列兩項 |
| 2026-12-05 22:40 | **「尚未完成總表」自己的清單由 7 項縮為 4 項**，小計 +8 分／2.5 h → **+2.5 分／1.5 h** | 上列兩項 |
| 2026-12-05 22:40 | **E-2 第 4 點改寫**：原本是「B-2 標籤顯示還沒做」，現改為「Step 4 獨立預覽面板」是 baseline 唯一缺口 | `ui.py` 現況 |
| 2026-12-05 22:40 | **C-3 揭露現況**：A.1 由 26 列改為 **28 列**（A.1-26 標籤顯示、A.1-27 Step 3 示範格） | notebook index 51 |
| 2026-12-05 20:50 | **B-7 整段由 ❌ 改為 ✅**（Voice search 已完成：`voice.py`、UI 分頁、6 個測試、4 段錄音、截圖、A.1-24） | `1c64f18`、`b8a5e29` |
| 2026-12-05 20:50 | **B-2 的「顯示」拆成兩半**：品質評級 ✅（`95c7817`）、標籤 ❌（caption 只有評級） | `ui.py` 現況 |
| 2026-12-05 20:50 | **B-3 的「顯示」改為 ✅**；「意外評級討論」明確標為唯一 0 分的 2 分項，並寫出前置條件 | `95c7817`、cell 37 |
| 2026-12-05 20:50 | **B-1 的「兩個能找到新增相片的搜尋」由 ⚠️ 改為 ✅**：cell 21 有兩個查詢並斷言前 5 名含 `data/extra/` 相片 | cell 21 原始碼 |
| 2026-12-05 20:50 | **E-1 分數快照重算**：extras 17.5 → **19.5**（Extra 7 +5、Extra 3 +2），新增 E-1b 缺口拆解 | 上列 commit |
| 2026-12-05 20:50 | **F-1 槓桿排序重排**，Extra 7 移出清單、Cardo 的 20 分升為第 2 位 | — |
| 2026-12-05 20:50 | **E-2 用 git 複查**：`git ls-files artifacts` 只有 `.gitkeep`；`colab-bootstrap` 確認**仍未 merge**（3 筆未併入） | `git ls-files`、`git rev-list` |
| 2026-12-05 20:50 | **C-3 揭露現況**：A.1 由 23 列改為 26 列並列出新增三列 | `abf901d` |
| 2026-12-05 20:55 | **C-1 notebook 衛生重測**：24 code cell、85 輸出、`ec` 1–24；開發檔與交付檔完全同步（原本記的 106 輸出已過期） | 實測 `json.load` |
| 2026-12-05 20:55 | **C-1 貢獻表複查**：cell 0 仍是 1 列有名字、其餘空白 → 仍未填 | cell 0 |
| 2026-12-05 20:50 | **Step 3 的 4 分缺口重新定性**：`SearchEngine.ensure()` 與 50 張索引（`102528 B = 50×512×4 + header`）都已存在，缺的只是 notebook 一格「在空目錄重建」的示範 | `search.py`、`artifacts/index` |
| 2026-12-05 20:50 | **C-00b 延後清單**移除「意外評級討論」（已升為優先項） | F-1 |

> 提醒：本檔是**人工維護的紀錄**，不是自動生成。任何數字都對應到上表的 commit 或指令輸出；若與程式碼現況不一致，**以程式碼為準**。

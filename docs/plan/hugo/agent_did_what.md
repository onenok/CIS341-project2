# Agent 工作紀錄：Decider 與 Extra

> 範圍：本紀錄涵蓋本次 autopilot 期間檢查及新增的工作；不把工作區原有變更歸因於本次。所有「需人工」事項先記錄並跳過，不代替使用者填寫、解讀模型結果或決定共享 API 額度。

## 工作進度

### 2026-12-03 18:51 — 啟動 autopilot

- 使用者要求只在當前 session 自動完成不需人工的部分；中途更新本紀錄，結束時產生說明 HTML。
- Bridge 回報 `NO_SIGNAL`，未收到新的隊友協作訊息。
- 複查 `AGENTS.md`、Notebook 與 Git 偏好、Part B Extras 實作順序及課程 Decider 規格。
- 複查既有 Decider 進度：後端模組與 10 項單元測試已完成；Notebook 6.3 已加入規則、人工標記範本和預設關閉的單張額外相片試跑格；開發／交付本已同步。
- 上一階段建立的 `artifacts/manual_labels_50.csv` 為 50 列、10 個標籤欄，500 格皆空白；不得由 agent 代填。
- 既有單張試跑格預設關閉；API key 與試跑結果未驗證，本階段不會輸出金鑰或自行消耗共用 API 額度。
- 使用者選擇本次保留開發本既有輸出；現有交付本由同步工具產生，沒有手動編輯。

## 待人工處理／決策

| 項目 | 為什麼需要使用者 | agent 目前處理 |
|---|---|---|
| 原始 50 張照片的 10 個人工標籤 | 課程要求須先由組員標記，才能查看這 50 張的 Decider 答案 | 已生成空白 CSV 範本；不代填 |
| 安全設定 OpenRouter 課程金鑰並檢查單張額外照片結果 | 金鑰目前尚未驗證；一次試跑會消耗共用額度，且結果是否合理要由人判斷 | API 試跑格預設關閉；不呼叫 API |
| 批次 Decider 執行 | 會使用共用 API 額度，需在單張試跑及標籤確認後決定 | 暫不執行；僅準備可安全重用快取的流程 |
| 對模型與人工標記的分歧作實質解釋 | 需查看原圖並作出人工判斷 | 只準備可由實際結果生成的比較表，不填結論 |
| 確認 Google Drive 分享權限可供講師存取 | 需要使用者帳戶／擁有者權限確認，agent 不代替分享設定 | 待確認 |

## 自動化工作清單

- [x] 檢查 API key 是否已在本機安全設定；只記錄有／無，不讀取或輸出值。
- [x] 檢查團隊分工與現有 UI 契約，避免覆寫隊友負責的介面。
- [x] 完成可在人工閘門未滿足時安全停下的 Decider 批次／比較流程。
- [x] 完成最後一次 submission 同步、結構驗證與工作樹盤點。
- [x] 更新本紀錄並產生逐檔說明 HTML。

### 2026-12-03 18:52 — 確認人工閘門與共用介面責任

- 只檢查環境變數是否存在，結果為 `OPENROUTER_API_KEY` 未設定；未讀取／輸出任何金鑰值，也未連線 OpenRouter。
- 重讀 `artifacts/manual_labels_50.csv`：50 張相片、10 個標籤欄，目前已填 0/500。
- `docs/PLAN.md` 指明 Step 4–5 由 Cardo 負責；`src/gallery/ui.py` 是該共用 Gradio 介面。本次不改 UI，避免侵入隊友負責範圍。
- 工作樹有 `.gitignore`、`README.md`、notebook、`docs/plan/` 等既有未提交變更；本次只會改本紀錄、必要 Notebook 流程與最終 HTML，不清理或覆蓋其他變更。
- 將已驗證的規則／API 模組標為完成；50 張人工標記、單張 API 試跑與全庫執行標為等待人工／額度閘門。

### 2026-12-03 18:59 — 批次、比較及品質摘要準備完成

- 開發 Notebook 新增三組說明／程式格：預設關閉的額外 250 張／原始 50 張批次旗標、50 張人工標記比較、有效快取的多標籤／無肯定標籤／品質極值摘要。
- 原始 50 張批次必須同時通過樣本已審核、50 個 Photo ID 相符、500 格皆已填且只含固定代碼 `y`／`n`／`u`；比較格在人工標記無效或未完成時不讀基準快取。額外相片摘要在人工標記未完成前只掃描 `data/extra/`。
- 原始 50 張比較產物設計為 `artifacts/tag_comparison_50.csv`、`artifacts/tag_agreement_50.csv`、`artifacts/tag_disagreements_50.csv`；目前未生成，因人工標記及模型結果尚不存在。
- 驗證：單元測試 10/10；新增 3 格 Ruff 與 Pylance 語法檢查通過；Notebook nbformat 有效，36 格／17 個 code cells 語法通過；批次預設關閉、未審核／無效標籤會被攔截、比較不讀取未解鎖的基準快取；API 呼叫 0 次。
- 以符合 repo 路徑前提的暫存目錄執行範本格，產生 50 列範本；正式檔仍為 0/500。額外資料掃描 250 張，Decider 有效快取 0/250。
- `tools/sync_submission.py` 曾執行並驗證 36／37 格一致；之後更新 A.1-8 揭露文字，最後同步尚待重跑。
- 全本 Ruff 回報 15 項既有舊格診斷（文件字串、行長、匯入）；三個新增格單獨 lint 通過，未為了本任務改動舊格。
- 本次 Notebook 編輯／暫存路徑測試錯誤及一次同步命令路徑打字錯誤，均已記錄在 workspace 與全局 mistake-log；均已修復，沒有 API 或正式資料副作用。

### 2026-12-03 19:01 — 最終同步與工作樹盤點

- 最後執行 `.\.venv\Scripts\python.exe tools\sync_submission.py`；開發本 36 格、交付本 37 格，17 個 code cells 全部通過 `compile()`。
- 驗證交付本除同步用繳交標題格外，所有 cell ID、source、metadata、code outputs 與 execution_count 均與開發本一致；兩本均通過 nbformat。
- `git diff --check` 通過；只有 `.gitignore`／`README.md` 行尾設定提示，沒有 whitespace error。
- 工作樹仍有本次以外的既有未提交項目：`.gitignore`、`README.md`、`docs/ai_reply/`、其他 `docs/plan/` 內容及 `tools/fetch_wikimedia.py`；未清理、覆寫或將它們歸因於本次。
- 待人工事項仍是：完成 50 張標籤、設定／檢視單張 API 試跑、確認共用額度、解釋模型分歧，以及確認 Drive 權限；未呼叫 OpenRouter。

### 2026-12-03 19:03:06 — HTML 報告完成

- 已建立 `docs/plan/hugo/agent_did_what.html`，逐項解釋本次 autopilot 改動、原先已存在的 Decider 基礎、驗證結果、既有工作樹變更的歸屬界線及待人工事項。
- 以 HTML parser 驗證文件可解析、14 個本機連結均可開啟；報告約 12.9 KB。
- 本次可自動完成的項目均已完成並有紀錄；仍需使用者標記或決策的工作維持 blocked，沒有假稱全庫評估已完成。

### 2026-12-03 19:50:44 — 採用固定 CSV 輸入代碼

- 使用者指定人工 CSV 使用 `y`／`n`／`u` 表示 yes／no／不確定；已通知 Bridge 協作頻道 `cis341_project2`（`nok.pc#8` → all），避免隊友沿用不同值。
- `src/gallery/decider.py` 新增 `normalize_manual_label()`：忽略大小寫與前後空白，統一轉成中文顯示值；自然語言、中文輸入及空字串不接受作為已完成標籤。
- 更新 Notebook 6.3 範本驗證、批次閘門、比較格及摘要格；未修改人工 CSV 的欄位或值，空白表仍為 0/500。比較結果呈現「是／否／不確定」。
- 更新 HTML 報告中的輸入說明。測試 12/12、4 個受影響 Notebook 格的 Ruff 與 Pylance 語法檢查通過；模擬混合大小寫／空格代碼、50 張快取比較、拒絕自然語言及摘要資料範圍，API 呼叫 0 次。
- 重跑 `tools/sync_submission.py` 並驗收：開發本 36 格、交付本 37 格，17 個 code cells 通過 `compile()`；交付本除同步標題格外與開發本相同。人工 CSV 仍為 50 列、10 個標籤欄、0/500 已填。
- 首次 CSV 計數驗證誤把 `relative_path` 算作標籤欄，修正 schema 後確認 0/500；CSV 未被改寫。此驗證錯誤已記入專案與全局 mistake-log。

### 2026-12-03 20:40 — 人工標記完成，轉入 Decider 執行階段

- 使用者自行完成原始 50 張 × 10 標籤，`artifacts/manual_labels_50.csv` 為 500/500 已填；此檔 gitignored，未由 agent 代填或修改。
- 依使用者選擇的 A 方案實作金鑰載入：新增 Notebook cell 6.3.2a，本機走 `getpass` 寫入 `os.environ`，Colab 先試 `userdata.get` 再退回手動輸入；只印是否已設定與長度，不印金鑰、不落檔。
- `.gitignore` 補上 `.env`、`.env.*`、`!.env.example`；6.3.2 說明改寫為兩條載入路徑，並註明不要使用 `.env`。
- 驗證：nbformat 有效、18 個 code cell 可編譯、交付本除生成標題格外逐格一致、以假金鑰模擬兩條分支輸出均不含金鑰、18/18 測試通過。

### 2026-12-03 21:10 — 單張試跑結果審核（wikimedia-40796484）

- 使用者貼上單張額外相片的原始回應：結構 0.9994、植物 0.9935、自然景觀 0.5996（落在不確定區間）、其餘接近 0；品質 `clear_3` 0.915。
- agent 檢視原圖後判定 10 個標籤零錯誤，唯一分歧是自然景觀落在不確定區間，屬可接受；確定標籤為植物、建築／構造物，不確定為自然景觀。
- 成本：input 2348 tokens、output 11、單張 $0.000047 USD。確認 `artifacts/decider_results.json` 已寫入 1 筆，含 `image_sha256` 與 `question_fingerprint`。
- 觀察：回應 `model` 帶日期後綴 `-20261016`，但快取指紋只用 `MODEL_ID`（無日期）；未改動設計，僅記錄。

### 2026-12-03 21:45 — 批次改為併發版本

- 使用者問「決策模型可否一次輸入多個內容（像 Jev）」。查證 OpenRouter 文件與模型目錄後確認：`state` 可為陣列且可混多個 `image_url`，但 `answers` 以問題為鍵，不是以圖片為鍵，因此批次送出會使答案無法對應回相片；Jev 的差異是圖片可放在任意位置做跨圖比較。
- 因此改為併發：`src/gallery/decider.py` 新增 `assess_photos()`、`BatchProgress`、`BatchOutcome`、`_request_with_retries()`；固定執行緒池、每張獨立請求、429／5xx 指數退避、單張失敗隔離、已快取相片跳過；`DeciderCache.put()` 加寫入鎖。
- Notebook 6.3.3 改呼叫 `assess_photos()`，新增 `MAX_WORKERS=4`、`MAX_ATTEMPTS=3`、進度顯示與失敗清單；批次說明格補述併發與重試；三個開關還原為 `False`。
- 驗證：新增 7 個批次測試，Decider 19/19 通過；Ruff 通過；以 250 張真實資料模擬 6.3.3，84 張命中快取、缺金鑰時 0 次網路請求。

### 2026-12-03 22:15 — 實跑後修正 HTTP 413 與 WinError 5

- 使用者實跑 6.3.3（300 張）：84 張快取、211 次新請求、5 張失敗，估算花費約 $0.0099 USD。
- 失敗 A（2 張，`wikimedia-39176664`、`wikimedia-46672761`）：`HTTP 413: request body exceeds the maximum allowed size of 33554432 bytes`。原因是原尺寸圖直接 base64，兩張原始檔 22.0 MiB 與 38.1 MiB。
- 失敗 B（3 張）：`PermissionError: [WinError 5]` 於 `os.replace` 暫存檔改名，原因是其他程序短暫佔用快取檔。經查證這 3 張並未丟資料：`put()` 先更新記憶體字典再寫檔，後續成功寫入已一併保存；實測快取為 248/250。
- 修正：`_image_data_url()` 送出前縮到長邊 1568 像素、JPEG 品質 85，並用 `Image.draft()` 降低大圖解碼成本；新增 `_replace_with_retries()`，遇 `PermissionError` 以 0.05 秒起指數退避重試 5 次；批次說明格補述兩者。
- 量測：5 張失敗相片的新酬載為 0.20–0.61 MiB（原檔最大 38.1 MiB）。
- 驗證：新增 2 個測試（9000×7000 縮圖後長邊 ≤ 1568 且酬載 < 4 MiB；連續兩次 `PermissionError` 後仍寫入成功），Decider 21/21、全庫 37/37 通過；Ruff 只剩 3 個既有 E501。
- 清理使用者實跑殘留：清空全部輸出與 `execution_count`，並把 `RUN_DECIDER_EXTRA`、`RUN_DECIDER_BASELINE`、`DECIDER_SAMPLE_REVIEWED`、`RUN_DECIDER_SAMPLE` 還原為 `False`，再重跑 `tools/sync_submission.py`（37 → 38 格）。

### 2026-12-03 22:30 — HTML 報告更新為第二版

- 重寫 `docs/plan/hugo/agent_did_what.html`：加入三階段改動（金鑰載入、批次併發、實跑修正）、實跑診斷表、最新驗證數字（37/37 測試、248/250 快取、212 次 API 呼叫）與更新後的待辦。
- 以 HTML parser 檢查：8 個 section、4 個表格、25 列 tr 開閉數量相符，標籤無不平衡；14 個本機連結全部存在；在瀏覽器實際開啟並截圖確認版面正常。
- 尚未完成：使用者需重啟 kernel 後重跑 6.3.3 補完 2 張 413 相片（約 2 個請求、$0.0001 美元），之後跑 6.3.5 摘要並自行判斷多標籤與品質極值是否合理。

# Wikimedia Commons 圖片收集工具 — 計劃草案

> 狀態：自動收集已完成（250 張）；Hugo 逐張目視審核與分享資料仍待處理  
> 負責：Hugo 與 Copilot  
> 參考：[Part B Extras 計劃](./part-b-extras-plan.md)、[Wikimedia API:Search](https://www.mediawiki.org/wiki/API:Search)、[Wikimedia API:Etiquette](https://www.mediawiki.org/wiki/API:Etiquette)

## 問題陳述

Part B 需要多樣、可追溯來源且不過度相似的額外相片。Hugo 已決定本次直接以 250 張為全域目標，不再替每個主題分配收集張數。工具必須把合格圖片放在圖庫會掃描的位置，保存授權與來源資訊，避免重複、覆寫或把待複查圖誤當成合格資料。

現有程式只掃描指定資料夾的第一層圖片，並依檔名（不含副檔名）作 Photo ID；支援 `.jpg`、`.jpeg`、`.png`、`.webp`。因此正式圖片須平放在 `data/extra/`，待複查圖片應放在子目錄。`data/extra/` 已被 Git 忽略，圖片不應提交。

## 設計演進紀錄

| 版本 | 方案 | 結果 |
|---|---|---|
| v1 | 從 Wikimedia Commons 直接批量搜尋並下載 | 不採用：主題可能失衡，也未處理來源記錄及重複 |
| v2 | 依固定主題平均配額搜尋；精確重複自動略過；感知上相近者隔離待人工確認 | 暫定採用：符合 Hugo 已選的「curated_even」及「1 + 2」去重選項；主題清單與複查方式在本草案列明 |
| v3 | 以 Hugo 指定的 Commons 主題分類樹作為來源，每個子主題均衡配額；遞迴讀取分類下的子分類與圖片 | 採用；改用分類 API，避免把全文搜尋誤作 Commons 的主題分類 |
| v4 | 依 Hugo 附圖及確認，工程類將「電氣」與「過程」分成兩項；使用 `Category:Electricity` 與 `Category:Processes` | 採用；Commons 沒有 `Category:Electrical processes`，而 `Category:Electrical` 無內容；兩個指定的實際分類均可查詢 |
| v5 | 以本機 HTML 縮圖審核候選、匯出排除 Page ID 清單供重跑替補，並彙總 metadata 跳過原因 | 採用；首輪實際預覽出現不相關候選與大量逐檔略過訊息，metadata 合格不等於主題合格；不自動下載或宣稱視覺語意已驗證 |
| v6 | 以 Commons Search API 依主題詞取候選，合併為單一候選池；全域收滿 250 張合格圖片，不設每主題目標 | 採用；Hugo 明確要求圖片不要過度相似、主題不設配額，並要求本次直接以 250 張為目標 |

## 目標行為

### 收集範圍

- 本次全域目標為 250 張合格圖片；CLI 的 `--count` 可設定 1–250。
- 使用 Wikimedia Commons Search API，以主題詞搜尋檔案命名空間候選；不按主題分配目標或設每主題收集上限。
- 主題搜尋詞（供 API 查詢）：

| 主題群組 | 子主題／Commons 分類 |
|---|---|
| 自然 | Animals、Landscapes、Marine life、Fossils、Weather、Plants |
| 社會與文化 | Places、History、Flags、People、Food、Events、Sports、Literature、Objects、Religion、Art、Music、Entertainment、Languages、Politics |
| 科學 | Earth sciences、Chemistry、Technology、Biology、Mathematics、Astronomy、Physics、Medicine |
| 工程 | Geophysics、Electricity（電氣）、Processes（過程）、Chemical processes（化學）、Environment、Mechanical engineering、Architecture、Civil engineering |

- 上列共 37 個搜尋詞。每個搜尋詞最多讀取兩頁、每頁最多 50 個搜尋結果；這只是候選探索範圍，不是每主題的下載目標或配額。若全域合格候選不足，清楚報告缺額，不可把少於 250 張宣稱為完成。
- Commons 搜尋結果聚合後，以 Page ID 與 Commons SHA-1 去除跨主題重複，再混合成單一候選池；各主題最終數量依實際搜尋結果與相似度篩選而定。
- 僅接受可解碼且格式受專案支援的靜態點陣圖片；排除影片、SVG、動畫及不支援格式。單張原始檔超過 50 MiB 時略過並報告，避免批次耗盡磁碟空間。
- 每張圖片都須有 Commons 檔案頁來源。保存可取得的作者／署名、授權名稱與授權網址；必要授權欄位缺失的候選不列為合格圖片。
- 預覽可選擇輸出本機 HTML 審核頁，縮圖由 Commons 遠端提供；顯示全域預設候選與替補候選、檔案頁、作者及授權。報告允許人工勾選不合適項目並匯出 Page ID 排除清單，重跑時從全域候選池補位。
- 分類可能包含離題圖片；不以 API 分類成員或 metadata 通過冒充視覺語意驗證。控制台只彙總支援格式與授權欄位的略過原因，減少逐檔雜訊。
- 圖片使用穩定且不衝突的本機檔名；原始 Commons 標題與頁面資訊保留在來源清單，不直接依賴可能含特殊字元的檔名。

### 去重與複查

- 下載至暫存位置後計算 SHA-256，並與 `data/photos/`、`data/extra/` 及本次已選候選的 SHA-256 比對；完全相同者自動略過，不進正式目錄。Wikimedia 回傳的 SHA-1 可作為候選預篩，但 SHA-256 是本機精確重複判定依據。
- 使用感知雜湊比對 `data/photos/`、`data/extra/` 及本次已選候選，找出可能經過縮放、裁切或重新壓縮的近似圖片；近似判定只作為人工複查提示，不自動刪除或算入合格目標數。
- 近似候選存入 `data/extra/review/`，並在來源清單標示待複查；它們不會被目前只掃描第一層的 `scan_gallery()` 索引。
- 人工確認為可用且不重複後，再將圖片由 `review/` 移至 `data/extra/`；確認重複或不合適則保留複查記錄並移除該候選。完成後重新檢查正式資料夾的合格數量。
- 感知雜湊演算法與距離門檻會採可解釋、可測試的固定預設值；在小樣本驗證後才用於完整批次。門檻不代表自動判定重複。

### 使用與輸出

- 新增 `tools/fetch_wikimedia.py`，沿用工具從自身路徑計算 repo root 的方式。
- 提供預覽模式：查詢候選與來源資料、顯示全域目標與預設候選；主題只作分類參考，不設配額。可另輸出本機 HTML 縮圖審核頁，且僅下載遠端縮圖至瀏覽器，不將原圖寫入專案。人工排除的 Page ID 可匯出為文字檔供重跑補位。預覽不下載原圖，因此不能保證已識別所有 SHA-256 或感知雜湊重複；完整核對於明確下載時，在暫存位置完成。
- 只有使用者明確提供下載旗標時才寫檔。下載採暫存檔、驗證圖片後再移至目標位置；遇到同名檔案不覆寫。
- 下載結果平放於 `data/extra/`；複查候選放於 `data/extra/review/`；來源清單（CSV）記錄 Photo ID、主題、Commons 標題、檔案頁 URL、作者、授權、SHA-256、Wikimedia SHA-1、感知雜湊及複查狀態。
- 可安全重跑：已存在或已記錄的候選不重複下載；若有效圖片不足全域目標，報告實際數量與全域缺額，不以低於目標的結果宣稱成功。
- 使用序列 API 請求、識別工具用途的 User-Agent、逾時及有限次數的退避重試。網路或 API 錯誤須明確報告，不能靜默略過後回報成功。
- 更新 README 的工具用途與執行方式；不提交下載圖片或資料清單，符合 `.gitignore` 對 `data/extra/` 的規則。

## 架構決策

| 決策 | 採用 | 不採用及原因 |
|---|---|---|
| 搜尋來源 | Wikimedia Commons MediaWiki Action API 的 `generator=search`，以 37 個主題詞探索候選 | 不抓取網頁 HTML；搜尋詞只作候選來源，不代表內容已通過視覺審核 |
| 抽樣方式 | 將不同主題詞搜尋結果合併、去重並混合成單一全域候選池，直到全域 250 張合格 | 不設每主題目標，避免因單一主題候選不足而留下全域缺額 |
| 精確重複 | 暫存下載內容後以 SHA-256 比對；API SHA-1 僅作預篩 | 不以檔名判斷，因為同一檔案可有不同名稱；不只靠預覽 metadata 宣稱完成去重 |
| 近似圖片 | 感知雜湊提示，隔離至 `review/` | 不自動刪除或放入正式圖庫，避免誤判導致資料損失／污染 |
| 依賴 | 優先使用專案既有 Pillow 與 NumPy | 暫不新增相似度套件，避免額外依賴；若既有依賴無法可靠實作，再修訂計劃 |
| 下載確認 | 預覽預設不落盤，下載需明確旗標 | 不讓第一次執行就直接批量寫入資料夾 |

## 實作步驟

1. 在 `tools/fetch_wikimedia.py` 建立 CLI、固定主題搜尋詞、Commons Search continuation 與跨主題候選聚合。
2. 解析 Wikimedia 圖片資訊，檢查 MIME、格式、授權欄位與 Commons 檔案頁；明確處理 API 錯誤、逾時、重試及缺欄位。
3. 建立全域 250 張候選池與預覽選取邏輯；預覽不可建立或修改圖片輸出，並說明 image-level 去重需在明確下載時才能核實。
4. 加入暫存下載、SHA-256 精確比對、圖片解碼驗證、感知雜湊比對與複查隔離流程。
5. 加入安全下載與可續跑的來源清單更新；保護既有檔案，禁止覆寫。
6. 在現有測試慣例或新增測試檔中，以 mock API 和暫存目錄驗證搜尋 continuation、全域去重、全域目標、錯誤及不覆寫行為。
7. 更新 README，執行全域 250 張預覽並確認候選池數量與去重機制。
8. 驗證下載檔案、來源清單、複查目錄與圖庫掃描相容，直至正式收錄 250 張或候選確實用盡。

## 驗證

- 單元測試：Search continuation 與搜尋詞、跨主題 Page ID／SHA-1 去重、metadata 略過彙總、縮圖報告與 HTML escaping、排除清單補位、全域目標、跨主題與既有資料的 SHA-256 精確重複、近似圖隔離、壞圖與缺少授權欄位、同名檔不覆寫、API 失敗可見。
- 預覽驗證：執行預覽後 `data/extra/` 沒有新增或修改檔案。
- 完整批次驗證：確認圖片可由 Pillow 開啟、Photo ID 唯一、來源與授權欄位可追溯、正式圖片位於 `data/extra/` 第一層。
- 圖庫相容性：`scan_gallery(EXTRA_DIR)` 能找到正式圖片，不會找到 `review/` 內的候選。
- 最終報告分開列出正式圖片總數、待複查數、精確重複略過數、失敗數及各主題實際數；主題數只作描述，不代表配額，待複查候選不得算入 250 張。

## 實際驗證結果（2026-12-03）

- 使用 repo `.venv` 的 Python 3.12.10；單元測試 10/10 通過，Ruff 通過。
- Commons 預覽找到 2,875 個授權與格式合格的候選；沒有設定各主題的下載目標。
- 正式執行新增 250 張，22 個下載候選因格式或影像解碼問題拒收，0 張進入 `review/`；`sources.csv` 記錄 250 筆 accepted 與 22 筆 download_error。
- 250/250 張通過 Pillow 解碼；本機 SHA-1 與 Commons SHA-1、SHA-256 與來源清單相符；Page ID 與 SHA-256 均唯一。
- 250 張正式圖片之間 pHash 距離不大於 6 的配對為 0；`scan_gallery(data/extra)` 找到 250 張。
- `data/extra/` 被 Git 忽略，圖片與 `sources.csv` 必須另行分享；Hugo 尚未逐張目視確認主題相關性。

## 風險與注意事項

| 風險 | 說明 | 緩解 |
|---|---|---|
| 搜尋內容主題不準 | Commons 搜尋結果可能與搜尋詞不完全相關；metadata 不代表圖片主題相關 | 用 HTML 縮圖審核；匯出排除 ID 後重跑；未完成目視審核前不宣稱語意通過 |
| 感知雜湊誤報／漏報 | 外觀相近不必然重複，裁切差異也可能漏掉 | 只提示人工複查；驗證樣本後調整門檻 |
| 授權與署名不完整 | API 欄位可能缺漏或格式不一 | 不完整候選不列入合格數；逐圖保存檔案頁與授權資訊 |
| API 限流或連線中斷 | 批次可能未完成 | 序列請求、User-Agent、有限退避重試、可續跑並回報缺額 |
| 搜尋結果偏斜或不相關 | Commons 搜尋排序可能令部分主題較常出現，也可能有離題候選 | 合併多個主題詞、顯示實際主題分布；HTML 縮圖審核與感知雜湊檢查 |
| 待複查圖片被誤用 | 圖庫掃描器只掃第一層，目錄位置影響是否被索引 | 複查圖固定放 `review/` 子目錄，通過後才手動移入正式目錄 |
| 大批次不可逆或占用空間 | 一次下載大量檔案可能耗時、耗空間 | 預覽預設不落盤；下載需明確旗標；單檔大小上限、暫存驗證與來源清單可續跑 |

## 檔案清單

| 檔案 | 動作 |
|---|---|
| `tools/fetch_wikimedia.py` | 新增下載工具與 HTML 審核／排除流程 |
| `tests/test_fetch_wikimedia.py` | 新增 mock API 與暫存目錄測試 |
| `README.md` | 補充工具用途、縮圖審核及命令列用法 |
| `artifacts/wikimedia-preview.html` | 使用者執行時產生的本機報告，不納入版控 |
| `data/extra/` | 執行時產生圖片與來源清單；被 Git 忽略，不提交 |
| `data/extra/review/` | 執行時存放待人工複查的近似候選；不納入正式圖庫 |

## 實作順序

已完成 API 與預覽 → 全域候選池及精確去重測試 → 受控下載與圖片驗證 → 近似圖複查 → 圖庫相容性驗證；下一步為 Hugo 目視審核並分享資料集。

## 已確認決策

- 本次收集目標為全域 250 張；不對各主題設定目標或配額。
- 近似圖片置於 `data/extra/review/`，由 Hugo 人工確認。
- 工程主題中的「電氣」與「過程」是兩個獨立搜尋詞：`Electricity` 與 `Processes`；不查詢 Commons 分類樹。

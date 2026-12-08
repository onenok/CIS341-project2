# CIS341 Project 2 — Searchable Photo Gallery

以小組形式建立的 CLIP 相片藝廊：用一段文字描述搜尋相片，從 Moodle 提供的 50 張起步，
再加上 250 張自選相片與 8 段短片，全部編碼成同一組向量後用同一個 `search()` 排序。

- 課程規格：[requirements/CIS341-Project2-2627.zh-hant.md](requirements/CIS341-Project2-2627.zh-hant.md)（英文版同目錄）
- 評分：Baseline 30 + Extras 50 + Presentation 20 = 100

## 如何執行

全部在本機執行，**不需要 Google Colab**（教授 2026-12-05 回信：文件清楚到能在他電腦跑即可）。
整份 notebook 只會啟動**一個** Gradio 介面（規格明確要求不能提交多於一個使用者介面）：

| 執行到哪裡 | 啟動的是 | 分頁 |
| --- | --- | --- |
| 只跑到 Step 1–5（沒有 `artifacts/index_300`） | Step 4 的 `demo`（4.1） | Text Search |
| 跑完 6.x（有 `artifacts/index_300`） | 6.11.2 的整合 `demo` | 七個（見下表） |

Step 4 那一格會先看 `artifacts/index_300` 在不在：在就**不啟動**，把介面留給 6.11；
不在才啟動自己的最小版本。兩條路徑互斥，任何時候都只有一個 URL。

### 1. 安裝（一次性，約 5 分鐘）

需要 **Python 3.12**（`>=3.12,<3.13`）與 Git。

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
python tools/unpack_sample.py                 # data/sample.zip -> data/photos/（50 張）
```

`pip install -e .` 會以可編輯模式安裝 `gallery`，所以**不必設 `PYTHONPATH`**。

### 2. 只跑 Baseline（Step 1–5，30 分）

```powershell
python -c "from gallery.index import scan_gallery; print(len(scan_gallery()))"   # 應印 50
```

然後開啟 `submission/CIS341_Group06_Project_Gallery.ipynb`，**從第一格依序執行到 5.x**。
Step 4 會啟動 Gradio 並印出一個本機網址（預設 `http://127.0.0.1:7860`），點開即可操作介面。

### 3. 跑 Extras（6.x，需要另外一份資料）

6.x 需要 250 張額外相片；Decider 答案與人工標註**已在版控內**，不需要另外下載：

| 資料 | 大小 | 取得方式 | 放到 |
| --- | --- | --- | --- |
| `extra.rar`（250 張相片） | 1.06 GB | [Google Drive](https://drive.google.com/file/d/1Cb5Yal9p3W-NBbAVgZjHfGmDZObUI0Fd/view) | 解壓到 `data/extra/` |
| Decider 答案＋人工標籤 | 0.96 MB | **已在 repo 內**（`data/annotations/`） | — |
| `artifacts/index_300`（300 張索引） | 0.62 MB | 重跑 6.2 自動建立，或向組員索取 | 整個放到 `artifacts/` |

放好後從 6.1 繼續執行。**不需要 OpenRouter 金鑰**：6.3 會優先讀
`data/annotations/decider_results.json` 快取，只有快取不存在的相片才會真的呼叫 API
（那一格預設 `RUN_DECIDER_SAMPLE = False`，不會外連）。

### 4. 驗證

```powershell
python -m pytest -q                            # 應印 146 passed
python -m pip check                            # 應無衝突
python -c "from gallery.index import scan_gallery; print(len(scan_gallery()))"   # 應印 50
```

### 5. 介面的七個分頁

| 分頁 | 功能 | 對應評分 |
| --- | --- | --- |
| Text Search | 文字查詢、附分數的縮圖牆、放大檢視；有 6.8 的幀向量時照片與影片幀排在同一份清單 | Baseline Step 3–5 ＋ Extra 8 |
| Voice Search | 錄音或上傳音檔 → 顯示轉錄文字 → 同一套搜尋 | Extra 7（5） |
| Albums | 每本相簿一張代表縮圖、可改名且成員不變 | Extra 9（5） |
| Duplicates | 最相似的一對並排、標相似度與保留建議 | Extra 10（5） |
| Browse by tag | 依已存標籤與評級篩選，再在交集內以文字查詢排序 | Extra 4（5） |
| Add Photos | 單張／多張／ZIP 上傳，只編碼新圖並附加到索引 | Extra 5（10） |
| Search by Photo | 拿一張圖當查詢，找索引中最像的相片 | Extra 6（5） |

七個分頁共用同一份 `SearchEngine`，`build_interface(..., extra_tabs=[...])` 由 notebook 傳入
最後三個分頁的 builder（`# 6.11.1`），`src/gallery/ui.py` 只負責把它們掛進同一個 `gr.Blocks()`。

## 目錄結構

```text
project2/
├── notebooks/gallery_dev.ipynb            開發用 notebook（輸出清空）
├── submission/                            繳交用 notebook（保留輸出，由開發檔重新產生）
├── src/gallery/                           可重用的 Python 模組
│   ├── config.py                          路徑與常數（含 UPLOAD_DIR）
│   ├── index.py                           相片掃描 / 穩定 ID / 索引存取
│   ├── embed.py                           CLIP 影像與文字編碼、L2 正規化
│   ├── search.py                          餘弦相似度排序、`rank()` / `rank_mixed()`
│   ├── labels.py                          已存標籤與評級的唯讀 API
│   ├── Decider（6.3）
│   │   ├── decider.py                     Perplexity Decider V1.2 呼叫、快取、機率轉標籤
│   │   ├── manual_label_review.py         本機 Gradio 人工標記審核工具
│   │   ├── disagreement_review.py         本機 Gradio 6.3.4 分歧說明工具
│   │   └── quality_review.py              本機 Gradio 逐張品質評級審核工具
│   ├── 介面（6.4–6.11）
│   │   ├── ui.py                          `build_interface()`、七個分頁、`serve_paths()`
│   │   ├── albums.py                      球面 k-means + silhouette（Extra 9）
│   │   ├── duplicates.py                  近似配對與保留建議（Extra 10）
│   │   ├── voice.py                       faster-whisper 轉錄（Extra 7）
│   │   └── video.py                       PySceneDetect 抽幀與幀向量（Extra 8）
├── tools/                                 一次性腳本（解壓、同步、Wikimedia 收集）
├── docs/                                  TASKS.md、限制與觀察、實作計劃
├── data/
│   ├── sample.zip                         Moodle 提供的 50 張相片
│   ├── photos/                            解壓後的相片（不進版控，可重建）
│   ├── extra/                             自選新增相片（不進版控，走 Drive 分享）
│   ├── videos/                            8 段 Pexels 短片（MP4 不進版控）
│   ├── video_frames/                      31 張代表幀＋frames.json（進版控，1.30 MB）
│   ├── voice/                             4 段語音對照錄音（進版控）
│   ├── annotations/                       人工標記、品質判斷、Decider 答案快取（進版控，6.3 的證據）
│   └── uploads/                           Add Photos 的上傳落地處（不進版控）
├── artifacts/                             嵌入矩陣、模型權重、可重建的圖表（不進版控）
├── assets/screenshots/                    notebook 與簡報用的截圖
└── requirements/                          課程規格（md / pdf / 示意圖）
```

> 上面把 `src/gallery/` 分成三組只是為了閱讀；實際上是同一個扁平目錄。

### 關於 `.gitkeep`

Git **只追蹤檔案，不追蹤資料夾**，所以空資料夾無法 commit、clone 下來也不會出現。
本專案有幾個「資料夾要存在、但內容不進版控」的情況，用一個空的 `.gitkeep` 佔位：

| 佔位檔 | 原因 |
| --- | --- |
| `data/photos/.gitkeep` | 相片可由 `data/sample.zip` 重建，1.29 MB 不值得進版控 |
| `data/extra/.gitkeep` | 自選加分相片同樣不進版控，依規格改用 Drive 分享 |
| `artifacts/.gitkeep` | 嵌入矩陣、模型權重、可重建的圖表屬產出物，重跑 notebook 即可再生 |
| `assets/screenshots/.gitkeep` | 只為先建好資料夾給 Step 5 的截圖放，內容之後才補 |

配合 `.gitignore` 的寫法（以相片為例）：

```gitignore
data/photos/*              # 資料夾裡的一切都忽略
!data/photos/.gitkeep      # 但佔位檔例外，要進版控
```

少了 `.gitkeep`，`data/photos/*` 這條規則會讓資料夾整個消失，
隊友 clone 後 `python tools/unpack_sample.py` 就沒有目標目錄可寫入。
`.gitkeep` 本身是**空檔案**（0 bytes），名字只是社群慣例，Git 不認得它 —— 它就是個普通檔案。

## 環境

**本專案使用 Python 3.12**（`>=3.12,<3.13`）。`.venv` 已用 3.12.10 建立，請不要改用其他版本，
以免 CLIP / torch 的 wheel 對不上。本專案**不使用 uv**，只用標準 `venv` + `pip`：

```powershell
python -m venv .venv                       # 建立 .venv（需 Python 3.12）
.\.venv\Scripts\Activate.ps1               # 啟用
pip install -e .                           # 安裝依賴（torch 較大，第一次會久一點）
python tools/unpack_sample.py              # data/sample.zip -> data/photos/（50 張）
python -c "from gallery.index import scan_gallery; print(len(scan_gallery()))"
```

`pip install -e .` 會同時把 `gallery` 以可編輯模式安裝，所以**不需要設 `PYTHONPATH`**。
改了 `pyproject.toml` 的依賴後重跑一次 `pip install -e .` 即可。

Colab 只是備援：notebook 的第 0.0 格會在偵測到 Colab 時自動 clone repo、安裝套件並解壓相片，
本機執行時該格自動跳過。**但本專案不依賴 Colab**：`pyproject.toml` 的 `requires-python`
是 `>=3.12,<3.13`，Colab 的 Python 版本更新，`pip install -e .` 會被拒；評分只要求
「文件清楚到能在講師自己的電腦跑」，所以三人都以本機 `.venv` 為準。

### 三台電腦配置不同時怎麼辦

三個人（以及講師的電腦）的機器不一樣，但**這個專案不需要一致的 GPU**，理由如下：

| 項目 | 會不會因機器不同而改變結果 | 說明 |
| --- | --- | --- |
| `torch` 是 CPU 版還是 CUDA 版 | **不影響結果**，只影響速度 | CPU 版與 CUDA 版算出的向量差異約 1e-6，不改變 Top-5 排序 |
| 有沒有 NVIDIA GPU | 只影響速度 | 50 張相片在 CPU 上 4.3 秒、GTX 1650 上 0.7 秒（實測 6.2 倍） |
| 同一模型、同一前處理 | 結果一致 | 三人必須都用 `ViT-B/32` + `pretrained='openai'`，否則向量不可比 |
| 嵌入向量檔（`artifacts/`） | **不進版控** | 每人各自重建，因此不存在「你算的檔案我用不了」的問題 |

**`pyproject.toml` 只管 CPU 版**，這樣沒 GPU 的機器不會被拖累。
有 NVIDIA GPU 的人在自己機器額外換成 CUDA 版即可，**不要改 `pyproject.toml`**：

```powershell
# 有 NVIDIA GPU 才需要；版本要成對換，否則 import 會失敗
pip install --index-url https://download.pytorch.org/whl/cu126 "torch==2.14.1+cu126" "torchvision==0.29.1+cu126"
python -c "import torch; print(torch.cuda.is_available(), torch.cuda.get_device_name(0))"
# 應印出 True 與你的 GPU 名稱
```

### notebook 會自動判斷該用哪個 torch

不用自己記得上面的指令 —— notebook 的 **cell 0.2「依本機環境自動選擇 torch 後端」**
會在每次執行時偵測並印出結論：

| 偵測結果 | 訊息 |
| --- | --- |
| 有 GPU，且 torch 是 CUDA 版 | `狀態 : GPU 可用 → <你的 GPU>` |
| 有 GPU，但 torch 是 CPU 版 | 印出該裝哪一組 wheel 的完整 `pip install` 指令 |
| 裝了 CUDA 版但看不到 GPU | 印出驅動可能太舊的提示與替代指令 |
| 沒有 GPU | `狀態 : 使用 CPU` |

那一格裡的常數就是「該載入哪個版本」的答案，隊友換機器時只要看輸出照抄即可：

```python
CUDA_WHEEL_INDEX = "https://download.pytorch.org/whl/cu126"
CUDA_TORCH = "torch==2.14.1+cu126"
CUDA_TORCHVISION = "torchvision==0.29.1+cu126"
AUTO_INSTALL_CUDA = False   # 改成 True 就會自動執行上面的 pip 指令
```

注意 CUDA 索引上沒有 `2.15.0`，所以 CPU 版的 `2.15.0` 要降到 `2.14.1+cu126` ——
`torch` 與 `torchvision` 必須成對，只換一個會出現 `operator torchvision::nms does not exist`。

已驗證可用的版本（本機，GTX 1650 / 驅動 591.44）：

```text
Python          3.12.10
torch           2.14.1+cu126
torchvision     0.29.1+cu126
open-clip-torch 4.2.2
gradio          5.50.0      # pyproject 釘在 >=5.0,<6
matplotlib      3.11.2
pillow          11.3.0
numpy           2.5.5
```

`gradio` 刻意釘在 `<6`：網路上多數範例與 API 說明是 5.x，升到 6 會有 breaking change。

實測（50 張樣本相片、`ViT-B/32`、batch 16、已正規化）：

| 裝置 | 編碼耗時 | 與 CPU 的最大向量差 |
| --- | --- | --- |
| CPU（i7 等級） | 4.32 s | — |
| CUDA（GTX 1650） | 0.70 s | 2.3e-06 |

三個跨機器要注意的細節：

1. **第一次執行 Step 2 會下載 CLIP 權重**（`ViT-B/32` 約 350 MB，存到 `~/.cache/huggingface`）。
   需要網路；三人各自下載一次。Windows 會出現 symlink 警告，可以忽略，或設
   `HF_HUB_DISABLE_SYMLINKS_WARNING=1`。
2. **`open_clip.create_model_and_transforms` 回傳 3 個值**，第 3 個是 `preprocess_val`，不是 tokenizer。
   分詞器要另外用 `open_clip.get_tokenizer('ViT-B/32')` 取得。

   ```python
   import open_clip
   model, preprocess_train, preprocess_val = open_clip.create_model_and_transforms(
       "ViT-B/32", pretrained="openai"
   )
   tokenizer = open_clip.get_tokenizer("ViT-B/32")
   ```

3. **`pretrained='openai'` 會出現 QuickGELU mismatch 警告**，這是 open_clip 的已知提示，
   不影響結果，不要因此改成別的 tag（換 tag 會得到不同的向量空間）。

## 資料

- `data/sample.zip` 來自 Moodle 的 Project 2 Submission Box，解壓到 `data/photos/`（50 張）。
- 新增相片放 `data/extra/`，依規格用 Google Drive 分享給講師，同時記錄來源：
  - 相片本體：[`extra.rar`](https://drive.google.com/file/d/1Cb5Yal9p3W-NBbAVgZjHfGmDZObUI0Fd/view)（1.06 GB，解壓後 250 張）
  - 來源清單：`data/extra/sources.csv`（**在版控內**，可直接檢視）
- 交付檔就是 `submission/CIS341_Group06_Project_Gallery.ipynb`；相片與 `artifacts/` 依上面的 Drive 連結取得，不另外打包 ZIP。
- 影片素材（Extra 8）放 `data/videos/`，MP4 不進版控；`data/videos/sources.csv` 記錄 8 段的主題、Pexels 檔名、原始網址與檔案大小，在版控內。抽出來的代表幀與 `data/video_frames/frames.json` 進版控（31 張 JPEG＋manifest，1.30 MB），因此**沒有 MP4 的機器也能重建幀向量、跑 6.8.1～6.8.3**；`artifacts/video_index/embeddings.npy` 刪掉會自動重建。
- 需要原始片段時（6.8.4 的時間碼驗證、6.11 的播放器）**跑 notebook 的 6.8.0**：它讀 `sources.csv`，只下載本機缺的那幾段到 `data/videos/`，失敗的會印出網址與應放檔名，不會中斷筆記本。
- Wikimedia 候選工具預設只預覽；正式圖片會平放在 `data/extra/`，可能近似的圖片先放在 `data/extra/review/`，並記錄在 `data/extra/sources.csv`。

### 人工標記審核

在專案根目錄執行以下命令，會在本機開啟 Gradio 審核頁面：

```powershell
.\.venv\Scripts\python.exe -m gallery.manual_label_review
```

介面一次顯示一張圖片與 10 個標籤；每次選取會立即寫回 `data/annotations/manual_labels_50.csv`，儲存值為 `y`／`n`／`u`。按「下一張未完成」會依 CSV 順序尋找未完成圖片並循環；「未標記」可清除誤選。此工具只綁定本機，不會呼叫 OpenRouter。

### 6.3.4 分歧說明填寫

```powershell
.\.venv\Scripts\python.exe -m gallery.disagreement_review
```

介面一次顯示一列「人工 vs 模型」分歧（圖片置中，下方是標籤題目、判定標準與兩個判定結果，再下面是說明輸入框）。說明以 `(photo_id, tag)` 為鍵，立即寫回 `data/annotations/tag_disagreement_notes.csv`，同一張相片的多個標籤互不覆蓋。說明留空的列視為未完成，「儲存並下一張」會循環到下一列未填的列。

若重新看圖後承認原本標錯，在頁面下方展開「✏️ 修正這張的人工標籤」，即可當場改該相片的 10 個標籤並立即寫回 `data/annotations/manual_labels_50.csv`；面板會即時顯示「目前人工與模型是否一致」。改完重跑 notebook 的 6.3.4，變成一致的列會自動從分歧清單消失；按「🔄 重新載入 CSV」可不必重啟工具就重新讀取。標籤是人工判定的依據，重跑 6.3.4／6.3.5 不會呼叫 OpenRouter，也不會使 Decider 快取失效。此工具只讀取 6.3.4 產生的 `tag_disagreements_50.csv`，不會呼叫 OpenRouter；重跑 6.3.4 只會覆寫分歧清單，不會動到已填的說明。

### 6.3.7 品質評級逐張審核

```powershell
.\.venv\Scripts\python.exe -m gallery.quality_review
```

介面一次只顯示一張相片與它的模型評級、標籤。選「同意／應更好／應更差」即寫回 `data/annotations/quality_marks.csv`（欄位 `photo_id, model_score, verdict, marked_at`，與模型答案分開保存），選「未審核」會清除該張的判斷。「← 上一張／下一張／下一張未審核 →」可跳頁；回到已審核的相片時，單選鈕與「我的判斷」會顯示上次的結果。這份判斷是 6.3.7 討論意外評級時的依據，因此放在版控內而非 `artifacts/`。此工具只讀取本機快取，不會呼叫 OpenRouter。

### Wikimedia Commons 圖片收集

工具以 37 個主題詞搜尋 Wikimedia Commons，檢查授權後合併為單一候選池。`--count` 是全域合格圖片目標，不會替每個主題設定張數上限；各主題數量只受搜尋結果與去重結果影響。先產生本機 HTML 縮圖審核頁，縮圖從 Wikimedia Commons 遠端載入，不會將原圖下載到專案：

```powershell
python tools/fetch_wikimedia.py --count 250 --html-report .\artifacts\wikimedia-preview.html
```

報告顯示預設候選與替補候選。若某張圖不符合主題或與其他候選過於相似，勾選「排除此候選」並匯出 Page ID 清單；把匯出的檔案放到 `artifacts\wikimedia-excluded-page-ids.txt`，再重跑預覽，工具會略過這些圖並從全域候選池補位：

```powershell
python tools/fetch_wikimedia.py --count 250 --exclude-file .\artifacts\wikimedia-excluded-page-ids.txt --html-report .\artifacts\wikimedia-preview.html
```

明確加上 `--download` 後，工具會持續找候選，直到 `data/extra/` 中全域共有 250 張合格圖片，或候選用盡。精確重複會略過，感知雜湊判定為近似的圖片會放進 `review/`，不計入 250 張。若有排除清單，下載時也要傳入同一份清單：

```powershell
python tools/fetch_wikimedia.py --count 250 --exclude-file .\artifacts\wikimedia-excluded-page-ids.txt --download
```

預覽會以原因統計未納入的檔案（例如不支援格式或授權欄位不足），不逐檔輸出大量訊息。搜尋結果仍可能與主題不符，HTML 縮圖頁可供人工審核；工具不會自動判斷視覺語意。測試單一主題詞時，可指定主題 key（例如 `nature:animals`）。候選圖片若與既有圖片疑似相似，會隔離至 `review/`，人工確認後將接受的圖片移到 `data/extra/` 第一層。`data/extra/` 與其清單不進 Git，需另行分享給組員及講師。

## 協作規則

1. **`main` 只由 repo 擁有者（OneNok_HK）推送。** 組員不要直接 push `main`。
2. 組員一律從最新 `main` 開分支，命名 `<名字>/<模組>`，例如 `shing/search`、`cardo/format`：

   ```powershell
   git fetch origin
   git checkout -b shing/search origin/main
   git push -u origin shing/search
   ```

3. 完成一個可命名的範圍就開 PR 回 `main`，並在 PR 描述貼上「改了什麼 / 怎麼驗」。
4. 不要用 fork。請 repo 擁有者把你們加為 collaborator 後直接在此 repo 開分支。
5. **`.ipynb` 衝突幾乎無法手解**（base64 輸出、`execution_count`、cell id 都會對不上），所以：
   - 一次只有一個人在改同一份 notebook；
   - 大改動前先 `git pull --rebase`；
   - 開 PR 前先 `git fetch origin && git rebase origin/main`，確認沒有落後；
   - 若真的衝突，以「重建該 cell」為準，不要硬解 JSON。
6. `submission/CIS341_Group06_Project_Gallery.ipynb` **不要手改**：改
   `notebooks/gallery_dev.ipynb`，再跑 `python tools/sync_submission.py` 重新產生。
7. 不要 commit 進 `data/photos/`、`data/extra/`、`data/uploads/`、`artifacts/`（已在 `.gitignore`）。
   也不要 commit `data/sample/sample/` —— 那是 `data/sample.zip` 的解壓結果，與 `data/photos/` 重複。
8. **用 AI agent 協助時，請先讓它讀 [AGENTS.md](AGENTS.md)。** 裡面寫了 torch 版本、
   notebook 雙檔、AI 揭露等必守規則。`.github/copilot-instructions.md` 是給 VS Code
   內建 Copilot 的自動入口，內容指向同一份。

## 目前進度

| 區塊 | 狀態 | 證據 |
| --- | --- | --- |
| Baseline Step 1 環境與藝廊 | ✅ | notebook 第 1 節 |
| Baseline Step 2 預先計算嵌入 | ✅ | notebook 第 2 節 |
| Baseline Step 3 `search()` | ✅ | notebook 第 3 節，含 3.2 全新工作階段示範 |
| Baseline Step 4 Gradio 介面 | ✅ | notebook 4.1，含放大檢視面板 |
| Baseline Step 5 搜尋測試表 | ✅ | notebook 第 5 節，8 組查詢＋4 張截圖 |
| Extra 1 額外資料（2.5） | ✅ | `data/extra/` 250 張＋`sources.csv` |
| Extra 2 Tagging（5） | ✅ | notebook 6.3，550/550 人工標註 |
| Extra 3 Quality rating（5） | ✅ | notebook 6.3.5／6.3.7 |
| Extra 4 Listings（5） | ✅ | 6.11「Browse by tag」分頁 |
| Extra 5 Uploading photos（10） | ✅ | 6.11「Add Photos」分頁（單張／多張／ZIP） |
| Extra 6 Search by photo（5） | ✅ | 6.11「Search by Photo」分頁 |
| Extra 7 Voice search（5） | ✅ | 6.11「Voice Search」分頁 |
| Extra 8 Video search（10） | ✅ | notebook 6.8，31 幀＋混合排序 |
| Extra 9 Smart albums（5） | ✅ | 6.11「Albums」分頁 |
| Extra 10 Finding duplicates（5） | ✅ | 6.11「Duplicates」分頁 |
| 交付檔與 AI 揭露 | ⏳ | A.1 37 列、A.2 10 列已填；A.3 8 列待 Cardo 補齊。繳交前要 restart kernel → Run All → `sync_submission.py` |
| 簡報（12/14，20 分） | ❌ 未開始 | — |

Extras 名目 57.5 分，本區塊**上限 50 分**，因此已封頂。逐項的實測依據見
[docs/TASKS.md](docs/TASKS.md)。最終分數由講師依 rubric 判定，上表是自評。

## AI 使用揭露

規格要求每個 baseline 步驟與每個加分項旁都要寫揭露，缺漏或不足最多扣 25 分。
填寫位置是 notebook 最底部**附錄 A**，每位組員一張表：

| 表 | 對象 | 欄位 |
| --- | --- | --- |
| A.1 | Ho Nok Hei（S26202765） | 項次 / 工作部分 / 我使用的工具 / 我給 AI 的輸入 / AI 的輸出 / 我驗證了什麼 / 我的最終決定 |
| A.2 | Li Chi Shing（S26206590） | 同上 |
| A.3 | Chui Lap Tsuen（s24207500） | 同上 |

規則：「我給 AI 的輸入」以原句填入、「AI 的輸出」寫 agent 實際執行的內容、
尚未開始的部分明確標註「尚未開始」、由 agent 執行的驗證必須標明是 agent 執行。
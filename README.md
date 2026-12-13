# CIS341 Project 2 — 以文字搜尋的相片藝廊（Group 06）

用一句英文描述搜尋相片：CLIP 把 50 張課程提供的相片、250 張自選相片，以及 8 段短片的
31 個代表幀，編碼成同一組 512 維單位向量，再以同一個 `search()` 依餘弦相似度排序。
所有功能收在**一個** Gradio 介面裡（七個分頁），符合規格「不要提交多於一個使用者介面」。

> ⚠️ **本專案不支援在 Google Colab 上執行。** 原因是資料與產出物都放在 repo 週邊的
> 檔案系統上：`data/sample.zip` 解壓出的 50 張相片、`data/extra/` 的 250 張自選相片、
> `data/videos/` 的短片、`artifacts/` 的索引與 CLIP 權重，以及 `data/annotations/` 的
> Decider 快取與人工標註。Colab 只能看到你上傳或掛載的那幾個檔案，其餘路徑一律不存在，
> notebook 會在掃描相片與建立索引那幾步就失敗。
> 請在本機依第 1 節建立 `.venv` 後執行；有 NVIDIA GPU 會自動使用，沒有 GPU 也能在 CPU 上跑完整份 notebook。

> ⚠️ **所有指令都必須在 Windows 的 PowerShell 執行。** 本專案的開發與測試環境是
> Windows 11 + PowerShell 7，未在其他作業系統測試過。`py -3.12` 與 `\` 路徑分隔都是
> PowerShell／Windows 專用語法，在 cmd 或 bash 會直接失敗。
> 若你在 macOS、Linux 或其他 shell 遇到問題，請改用 Windows + PowerShell 執行。

| 項目     | 內容                                                                                                                         |
| -------- | ---------------------------------------------------------------------------------------------------------------------------- |
| 課程     | CIS341（2026/27）                                                                                                            |
| 課程規格 | [`internal/requirements/CIS341-Project2-2627.md`](internal/requirements/CIS341-Project2-2627.md)（同目錄另有 PDF 與中文版） |
| 評分     | Baseline 30 ＋ Extras 50 ＋ Presentation 20 ＝ 100                                                                           |
| Python   | 3.12（`>=3.12,<3.13`）                                                                                                     |
| 作業系統 | Windows（PowerShell）。**未在 macOS／Linux 測試過**                                                                    |
| 硬體     | 有 NVIDIA GPU 會自動使用；沒有 GPU 也能在 CPU 上跑完整份 notebook                                                            |

> **如果你是評分者，只需要看第 1 到第 6 節。** 第 7 節之後是給組員的開發筆記。

---

## 1. 從零開始跑起來

> 以下指令**必須在 Windows 的 PowerShell 執行**（見上方說明）。

### 1.1 取得專案並安裝

```powershell
git clone https://github.com/onenok/CIS341-project2.git
cd CIS341-project2
.\setup.bat
```

`setup.bat` 會依序做完，**任何一步失敗就停下並說明原因與解法**：

1. 找 Python 3.12 —— 先試 `py -3.12`，沒有 `py` launcher 就改用 PATH 上的 `python` 並驗證版本
2. 建 `.venv`（已存在且版本正確就跳過，不重新下載 300 MB）
3. `pip install -e .`
4. 解壓 50 張相片
5. 自我驗證：Python 版本、相片數是否 50、`pip check`

失敗時不會讓下一行去撞一個從沒被建立的 `.venv\Scripts\python.exe`，你看到的是真正的原因
（例如「找不到 Python 3.12」），而不是後面那句 `無法辨識 .venv\Scripts\python.exe`。

也可以直接**雙擊 `setup.bat`**：`.bat` 不受 PowerShell 執行原則限制。若 `.venv` 已存在但版本
不是 3.12，腳本會**問你**要不要刪掉重建（Enter＝不刪，只印出要你自己執行的指令），
不會自行刪除資料夾。

<details>
<summary>手動逐步執行（只在 <code>setup.bat</code> 失敗時才需要看）</summary>

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -e .
.venv\Scripts\python.exe tools/unpack_sample.py   # data/sample.zip -> data/photos/（50 張）
.venv\Scripts\python.exe tools/unpack_videos.py   # data/videos/videos.zip -> data/videos/（8 段）
```

⚠️ **PowerShell 貼多行時，前一行失敗不會讓它停下。** 以沒有 Python 3.12 的機器為例：
`py -3.12` 會印出 `No suitable Python runtime found` 並回傳結束碼 103，但後面三行照樣執行，
最後你看到的錯誤是「無法辨識 `.venv\Scripts\python.exe`」，真正的原因被埋掉了。
所以逐步執行時要**每行確認輸出再往下**。（`&&` 只在 PowerShell 7 有效，Windows 內建的
5.1 會直接 ParserError，不能靠它。）

**`py -3.12` 不能省略。** 直接打 `python -m venv .venv` 會用 PATH 上第一個 `python`，
在很多機器上那是 Microsoft Store 的 Python（本機實測是 3.10.11）。建出來的 venv 版本不符，
下一步 `pip install -e .` 就會被 `requires-python = ">=3.12,<3.13"` 擋掉。

**不需要啟用虛擬環境。** 直接呼叫 `.venv\Scripts\python.exe` 就等於指定了 venv 的直譯器，
不必跑 `Activate.ps1`，也就不會遇到 `Activate.ps1 因為執行原則而無法載入` 這個錯誤。
（`Activate.ps1` 只是把 `.venv\Scripts` 插到 `PATH` 前面，省下打完整路徑而已。）

</details>

`pip install -e .` 會把 `gallery` 以可編輯模式安裝，因此**不需要設定 `PYTHONPATH`**。

第一次安裝需要網路，下載量約 300 MB（PyTorch 佔 127 MB）。
第一次執行 notebook 時還會下載 CLIP 權重約 350 MB，存到 `~/.cache/huggingface`。

### 1.2 開啟 notebook

本專案的依賴清單（`pyproject.toml`）只包含執行 notebook 所需的套件，**不含 Jupyter**。兩種做法：

- **VS Code（建議）**：開啟 `submission/CIS341_Group06_Project_Gallery.ipynb`，然後

  1. 點右上角的 **Select Kernel**
  2. 選 **Python Environments**
  3. 選清單裡的 `Python 3.12.x ('.venv': venv)`

  **label 裡一定要有 `.venv`。** kernel 選擇器裡同時會出現一個系統的 `Python 3.12.x`
  項目，名稱幾乎一樣，但那個直譯器裡沒有裝任何本專案的套件，選錯之後每一個 import 都會失敗。
- **終端機**（PowerShell）：`.venv\Scripts\python.exe -m pip install jupyterlab` 後在專案根目錄執行
  `.venv\Scripts\python.exe -m jupyterlab submission/CIS341_Group06_Project_Gallery.ipynb`，
  再於 **Kernel ▸ Change Kernel** 選 `Python 3 (.venv)`。

**選 kernel 是 UI 動作，notebook 的儲存格無法代勞**：kernel 進程在第一格執行前就已經啟動、
直譯器也已經綁死，所以任何「在 notebook 裡 pip install」的寫法都裝不到正在執行的 kernel。
notebook 的 **0.0** 只負責檢查（Python 3.12、kernel 在 `.venv` 內、`.venv` 的
`include-system-site-packages = false`、`data/photos` 已解壓、9 個依賴可 import），
不符合就列出所有問題並停下，不會替你安裝任何東西；**符合時它會印出自己正在哪個直譯器上執行**，
所以「kernel 選對了」是看得見的，不必靠猜。

### 1.3 先跑 Baseline（Step 1–5，30 分）

從第一格依序執行到 **5.1** 為止。這一段不需要任何額外資料。

Step 4（`4.1`）會啟動 Gradio 並印出 `http://127.0.0.1:7860`，點開即可操作文字搜尋介面。
只跑到 5.1 時，整份 notebook 只會有這一個介面在跑。

### 1.4 要跑 Extras（6.x）才需要另外準備資料

| 資料                                  |      大小 | 取得方式                                                                                     | 放到                               |
| ------------------------------------- | --------: | -------------------------------------------------------------------------------------------- | ---------------------------------- |
| `extra.rar`（250 張自選相片）       |   1.06 GB | [Google Drive](https://drive.google.com/file/d/1Cb5Yal9p3W-NBbAVgZjHfGmDZObUI0Fd/view)        | 解壓到 `data/extra/`             |
| Decider 答案、人工標籤、品質覆核      |   0.97 MB | **已在 repo 內**                                                                       | `data/annotations/`（無需動作）  |
| 8 段短片（MP4）                       |     77 MB | `data/videos/videos.zip`（70 MB）已在 repo 內，`setup.bat` 會解壓；缺檔時 6.8.0 自動下載 | `data/videos/`                   |
| 影片代表幀                            |   1.30 MB | **已在 repo 內**                                                                       | `data/video_frames/`（無需動作） |
| `artifacts/index_300`（300 張索引） |    0.6 MB | 重跑 notebook 6.2 自動建立                                                                   | `artifacts/`                     |
| Whisper 語音模型                      | 約 460 MB | 第一次執行 6.7 時自動下載                                                                    | `artifacts/whisper/`             |

放好 `data/extra/` 之後從 **6.1** 繼續執行到最後。

**`extra.rar` 的連結會先跳出警告頁。** 檔案 1.06 GB，超過 Google 的病毒掃描上限，所以點連結會看到
「Google Drive can't scan this file for viruses」加一個 **Download anyway** 按鈕——按下去才是真的下載，
那個畫面不是連結壞了。`.rar` 還需要解壓工具：WinRAR、7-Zip，或 Windows 11 24H2 之後的檔案總管
（該版本原生支援 RAR）。

**不需要 OpenRouter 金鑰。** Decider 的 300 張答案已存在 `data/annotations/decider_results.json`，
notebook 的 6.3.1 預設 `RUN_API = False`，只讀快取、不連網。

### 1.5 測試（選用）

**安裝驗證已經在 `setup.bat` 裡做完了。** `[4/4]` 會檢查 Python 版本、`scan_gallery()`
是否正好 50 張、`pip check` 有沒有衝突，全部通過才印出結尾的 `Setup finished.`。

這裡只是額外把整個測試套件跑一次，確認你手上的複本沒有壞掉：

```powershell
.venv\Scripts\python.exe -m pytest -q   # 應印 159 passed, 5 subtests passed
```

實測在乾淨 clone 上：

| 狀態                                              | `pytest` 結果                          |
| ------------------------------------------------- | -------------------------------------- |
| 略過 `setup.bat` 的 `[3/4]`（`data/photos/` 是空的） | 10 failed, 149 passed, 5 subtests passed |
| 跑完 `setup.bat`（50 張都在）                       | **159 passed, 5 subtests passed**       |

`data/extra/` 的 250 張相片**不是** `pytest` 的必要條件。

那 10 個失敗全部來自 `src/gallery/quality_review.py`：`QualityStore()` 在沒有指定相片清單時
會掃描 `data/photos/` 與 `data/extra/`，兩個目錄都空就拋出
`ValueError: 找不到任何相片；請先執行 tools/unpack_sample.py。`
需要的動作只有一個——**跑 `.\setup.bat`**，不是改程式。

---

## 2. 該開哪一份 notebook

**只有一份 notebook**：

| 路徑                                                | 用途                               |
| --------------------------------------------------- | ---------------------------------- |
| `submission/CIS341_Group06_Project_Gallery.ipynb` | **唯一一份。評分請開這一份** |

這一份同時是組員的編輯對象。改完直接 commit 即可，沒有同步步驟。
內部開發紀錄已移到 `internal/AI_EDIT_LOG.md`。

**版控中的這一份不保存執行輸出**（`outputs` 已清空、`execution_count` 為 `null`）。
理由：輸出會把執行者機器的絕對路徑（`C:\Users\<名字>\...`）寫進版控，也會讓每次 diff 變成數十 MB。
要留下證據的輸出（查詢結果表、截圖）另存成 `docs/` 下的圖片或表格，不靠 notebook 的 cell 輸出。

---

## 3. 功能與評分對照

### Baseline（30 分）

| 步驟   | 內容                                           | 分數 | notebook      |
| ------ | ---------------------------------------------- | ---: | ------------- |
| Step 1 | 環境、GPU 偵測、50 張相片、穩定唯一 ID         |  2.5 | 0.x、1.1–1.2 |
| Step 2 | CLIP 編碼、L2 正規化、矩陣形狀、存檔與重載一致 |  7.5 | 2.1–2.2      |
| Step 3 | `search(query, k=5)`、空查詢與無索引的情況   |   10 | 3.1–3.2      |
| Step 4 | Gradio 文字搜尋介面、放大檢視                  |    5 | 4.1           |
| Step 5 | 8 組查詢測試表（預期 ID 先寫再跑）、4 張截圖   |    5 | 5.1           |

### Extras（名目 57.5 分，上限 50 分）

| Extra | 內容                                                        | 名目 | notebook     |
| ----- | ----------------------------------------------------------- | ---: | ------------ |
| 1     | 額外資料：250 張自選相片＋來源紀錄                          |  2.5 | 6.1          |
| 2     | Tagging：10 個固定標籤、50 張人工 vs Decider 比較、分歧說明 |    5 | 6.3.1–6.3.3 |
| 3     | Quality rating：三級評分、最高／最低分展示、意外評級討論    |    5 | 6.3.4–6.3.5 |
| 4     | Listings：依已存標籤與評級篩選，再以文字排序                |    5 | 6.4          |
| 5     | Uploading：單張／多張／ZIP，只編碼新圖並附加索引            |   10 | 6.5          |
| 6     | Searching by photo：以圖找圖                                |    5 | 6.6          |
| 7     | Voice search：錄音 → 轉錄 → 同一套搜尋                    |    5 | 6.7          |
| 8     | 相片與影片一起搜尋：31 幀與照片同一份排序                   |   10 | 6.8.0–6.8.4 |
| 9     | Smart albums：嵌入向量分群、代表縮圖、改名後成員不變        |    5 | 6.9          |
| 10    | Finding duplicates：近似配對、相似度、保留建議              |    5 | 6.10         |

名目合計 57.5 分超過上限，因此 Extras 一項已封頂在 50 分。
最終分數由講師依規格 Appendix A 的 rubric 判定。

### 介面的七個分頁

全部由同一個 `gr.Blocks()` 提供（notebook 6.11.2），共用同一份 `SearchEngine`：

| 分頁            | 功能                                                                 | 對應               |
| --------------- | -------------------------------------------------------------------- | ------------------ |
| Text Search     | 文字查詢、附分數的縮圖牆、放大檢視；有影片幀時照片與幀排在同一份清單 | Step 3–5、Extra 8 |
| Voice Search    | 錄音或上傳音檔 → 顯示轉錄文字 → 同一套搜尋                         | Extra 7            |
| Albums          | 每本相簿一張代表縮圖、可改名且成員不變                               | Extra 9            |
| Duplicates      | 最相似的一對並排、標相似度與保留建議                                 | Extra 10           |
| Browse by tag   | 依已存標籤與評級篩選，再在交集內以文字查詢排序                       | Extra 4            |
| Add Photos      | 單張／多張／ZIP 上傳，只編碼新圖並附加到索引                         | Extra 5            |
| Search by Photo | 拿一張圖當查詢，找索引中最像的相片                                   | Extra 6            |

`src/gallery/ui.py` 的 `build_interface(search, k, *, albums, duplicates, threshold, voice_search, mixed_search, extra_tabs)` 只負責把各分頁掛進同一個 `gr.Blocks()`；
最後三個分頁的建構函式由 notebook 6.11.1 提供並傳入 `extra_tabs`。

---

## 4. 已知限制

| 限制             | 說明                                                                                                                        |
| ---------------- | --------------------------------------------------------------------------------------------------------------------------- |
| CPU 較慢         | 50 張相片編碼：CPU 4.32 秒、GTX 1650 0.70 秒。250 張約為 5 倍                                                               |
| 第一次要下載     | CLIP 權重約 350 MB、Whisper 模型約 460 MB。之後從快取載入                                                                   |
| 沒有 GPU 的機器  | 可以完整執行，只是較慢。`pyproject.toml` 只宣告 CPU 版 torch                                                              |
| 語音搜尋的準確度 | `faster-whisper` 對非母語口音會有辨識錯誤，6.7 有一組刻意保留錯誤轉錄的對照                                               |
| 影片片段         | `videos.zip`（70 MB）進版控，解壓後 77 MB 的 MP4 不進版控。`setup.bat` 與 6.8.0 都會先解壓，只有 archive 缺檔才連網下載 |
| 重複偵測門檻     | 最相似的「不同」配對達 0.9295，因此門檻無法只靠分數決定，6.10 有討論                                                        |
| 分群不穩定       | 6.9 在 seed 0–5 得到 9/8/5/7/7/5 個群、silhouette 0.1045，因此相簿是展示用而非固定結果                                     |

---

## 5. 目錄結構

```text
project2/
├── README.md                          本文件
├── pyproject.toml                     依賴與 Python 版本約束（3.12）
├── submission/                        **唯一的 notebook**（交付檔，也是組員編輯對象）
├── src/gallery/                       可重用的 Python 模組（15 個）
│   ├── config.py                      路徑與共用常數
│   ├── index.py                       相片掃描、穩定 ID、索引存取
│   ├── embed.py                       CLIP 影像與文字編碼、L2 正規化
│   ├── search.py                      餘弦相似度排序、rank() / rank_mixed()
│   ├── labels.py                      已存標籤與評級的唯讀 API
│   ├── decider.py                     Perplexity Decider V1.2 呼叫與快取
│   ├── manual_label_review.py         人工標籤審核工具（本機 Gradio）
│   ├── disagreement_review.py         分歧說明填寫工具（本機 Gradio）
│   ├── quality_review.py              品質評級逐張審核工具（本機 Gradio）
│   ├── ui.py                          build_interface()、七個分頁
│   ├── albums.py                      球面 k-means ＋ silhouette（Extra 9）
│   ├── duplicates.py                  近似配對與保留建議（Extra 10）
│   ├── voice.py                       faster-whisper 轉錄（Extra 7）
│   └── video.py                       PySceneDetect 抽幀與幀向量（Extra 8）
├── tools/
│   ├── unpack_sample.py               data/sample.zip -> data/photos/
│   ├── unpack_videos.py               data/videos/videos.zip -> data/videos/
│   └── fetch_wikimedia.py             Wikimedia Commons 圖片收集（一次性）
├── tests/                             153 個測試（pytest）
├── data/
│   ├── sample.zip                     Moodle 提供的 50 張相片（1.3 MB）
│   ├── photos/                        解壓後的相片（不進版控，可重建）
│   ├── extra/                         250 張自選相片（不進版控，走 Drive 分享）
│   ├── extra/sources.csv              來源紀錄（進版控）
│   ├── videos/                        8 段 Pexels 短片（MP4 不進版控，可從 videos.zip 解壓）
│   ├── videos/videos.zip              8 段短片的壓縮檔（進版控，70 MB）
│   ├── videos/sources.csv             影片來源紀錄（進版控）
│   ├── video_frames/                  31 張代表幀＋frames.json（進版控，1.30 MB）
│   ├── voice/                         4 段語音對照錄音（進版控）
│   ├── annotations/                   人工標籤、品質覆核、Decider 答案快取（進版控）
│   └── uploads/                       Add Photos 的上傳落地處（不進版控）
├── artifacts/                         索引與模型權重（不進版控，可重建）
├── assets/screenshots/                notebook 與簡報用的截圖
├── internal/                          **內部資料，評分不需要看**
│   ├── AI_EDIT_LOG.md                 開發紀錄
│   ├── docs/                          任務清單、限制觀察、實作計劃、給組員的訊息
│   └── requirements/                  課程規格（md / pdf / 示意圖）
├── AGENTS.md                          給 AI coding agent 的守則（必須留在根目錄）
└── .github/                           Copilot 入口與 skills（必須留在根目錄）
```

### 為什麼有些資料不在版控內

Git 只追蹤檔案、不追蹤資料夾，而本專案有「資料夾要存在、內容不進版控」的情況，
因此用空的 `.gitkeep` 佔位：

| 佔位檔                          | 原因                                       |
| ------------------------------- | ------------------------------------------ |
| `data/photos/.gitkeep`        | 可由 `data/sample.zip` 重建              |
| `data/extra/.gitkeep`         | 1.06 GB，依規格改用 Drive 分享             |
| `artifacts/.gitkeep`          | 索引與權重屬產出物，重跑 notebook 即可再生 |
| `assets/screenshots/.gitkeep` | 只為先建好資料夾                           |

以相片為例，`.gitignore` 的寫法是：

```gitignore
data/photos/*              # 資料夾裡的一切都忽略
!data/photos/.gitkeep      # 但佔位檔例外，要進版控
```

少了 `.gitkeep`，`data/photos/*` 會讓資料夾整個消失，`tools/unpack_sample.py`
就沒有目標目錄可寫入。

---

## 6. 環境細節

### 6.1 Python 與套件

本專案固定 **Python 3.12**（`pyproject.toml` 的 `requires-python = ">=3.12,<3.13"`），
不使用 uv，只用標準 `venv` + `pip`。實測可用的版本：

```text
Python          3.12.10
torch           2.15.0+cpu      或  2.14.1+cu126
torchvision     0.29.2+cpu      或  0.29.1+cu126
open-clip-torch 4.2.2
gradio          5.50.0          # pyproject 釘在 >=5.0,<6
matplotlib      3.11.2
pillow          11.3.0
numpy           2.5.5
```

`gradio` 刻意釘在 `<6`：多數範例與 API 說明是 5.x，升到 6 會有 breaking change。

### 6.2 不同機器上 GPU 與 CPU 混用

三台電腦的顯示卡不同，但**不影響結果**：

| 項目                      | 是否影響結果       | 說明                                                           |
| ------------------------- | ------------------ | -------------------------------------------------------------- |
| torch 是 CPU 版或 CUDA 版 | 不影響，只影響速度 | 兩者算出的向量差異約 1e-6，不改變 Top-5 排序                   |
| 有沒有 NVIDIA GPU         | 只影響速度         | 50 張：CPU 4.32 秒、GTX 1650 0.70 秒                           |
| 同一個模型與前處理        | 必須一致           | 一律用 `ViT-B/32` ＋ `pretrained='openai'`，否則向量不可比 |
| `artifacts/` 的向量檔   | 不進版控           | 每人各自重建，不存在「你的檔案我用不了」                       |

`pyproject.toml` 只宣告 CPU 版 torch，這樣沒有 GPU 的機器不會被迫下載 2.6 GB。
有 NVIDIA GPU 的人**在自己機器**額外換成 CUDA 版即可，**不要改 `pyproject.toml`**：

```powershell
.venv\Scripts\python.exe -m pip install --index-url https://download.pytorch.org/whl/cu126 "torch==2.14.1+cu126" "torchvision==0.29.1+cu126"
.venv\Scripts\python.exe -c "import torch; print(torch.cuda.is_available(), torch.cuda.get_device_name(0))"
```

`torch` 與 `torchvision` **必須成對更換**，只換一個會出現
`operator torchvision::nms does not exist`。CUDA 索引上沒有 `2.15.x`，所以兩邊版本號不同。

notebook 的 **cell 0.2「依本機環境自動選擇 torch 後端」** 每次執行都會印出偵測結果；
若偵測到「有 GPU 但裝的是 CPU wheel」，它會直接印出該執行的完整指令：

```text
torch     : 2.15.0+cpu
CUDA 建置 : 無（CPU wheel）
實體 GPU  : NVIDIA GeForce GTX 1650（驅動 591.44）

⚠️ 本機有 NVIDIA GPU，但目前裝的是 CPU 版 torch。
   要改用 GPU，請在終端機（不是在 notebook 內）執行：
   .venv\Scripts\python.exe -m pip install --index-url https://download.pytorch.org/whl/cu126 "torch==2.14.1+cu126" "torchvision==0.29.1+cu126"
```

### 6.3 兩個容易踩到的細節

1. **`open_clip.create_model_and_transforms` 回傳 3 個值**，第 3 個是 `preprocess_val`，不是 tokenizer。
   分詞器要另外取得：

   ```python
   import open_clip
   model, preprocess_train, preprocess_val = open_clip.create_model_and_transforms(
       "ViT-B/32", pretrained="openai"
   )
   tokenizer = open_clip.get_tokenizer("ViT-B/32")
   ```
2. **`pretrained='openai'` 會出現 QuickGELU mismatch 警告**，這是 open_clip 的已知提示。
   不要因此換成別的 tag —— 換 tag 會得到不同的向量空間。
   本專案在 `src/gallery/embed.py` 明確傳入 `force_quick_gelu=True`。

---

## 7. 開發筆記（組員用）

### 7.1 編輯流程

1. 直接改 `submission/CIS341_Group06_Project_Gallery.ipynb`
2. 執行 `git status` 確認只列出預期的檔案

全專案只有這一份 notebook，沒有「來源檔 → 交付檔」的同步步驟。

### 7.2 Git 規則

`main` 已設分支保護：所有變更都要走 PR，且禁止 force push 與刪除分支。
repo 擁有者的權限技術上仍可繞過（GitHub 的 `enforce_admins` 未開），但依團隊約定不繞過。

```powershell
git fetch origin
git checkout -b <名字>/<模組> origin/main
# ...修改...
git add -- <明確路徑>          # 不要用 git add -A
git commit -m "feat(scope): 為什麼要改，附可量測數字"
git push -u origin <名字>/<模組>
gh pr create --fill
```

- commit message 用 Conventional Commits，body 寫「為什麼」與可量測的數字
- 開 PR 前先 `git rebase origin/main`，確認沒有落後
- `.ipynb` 衝突幾乎無法手解（base64 輸出、`execution_count`、cell id 都會對不上）：
  **同一時間只有一個人改同一份 notebook**

### 7.3 用 AI agent 協助時

先讓它讀 [AGENTS.md](AGENTS.md)，裡面寫了 torch 版本約束、notebook 單檔規則與
AI 揭露的填寫方式。`.github/copilot-instructions.md` 是給 VS Code 內建 Copilot
的自動入口，內容指向同一份。

AI 使用揭露集中在 notebook 最底部的附錄 A，每位組員一張表。規格要求每個 baseline
步驟與每個加分項旁都要有揭露，**缺漏或不足最多扣 25 分**。

### 7.4 工具

```powershell
# 人工標籤審核（一次一張圖，10 個標籤）
.venv\Scripts\python.exe -m gallery.manual_label_review

# 6.3 分歧說明填寫
.venv\Scripts\python.exe -m gallery.disagreement_review

# 品質評級逐張審核
.venv\Scripts\python.exe -m gallery.quality_review

# Wikimedia Commons 圖片收集（一次性；預設只產生 HTML 預覽，不下載）
.venv\Scripts\python.exe tools/fetch_wikimedia.py --count 250 --html-report .\artifacts\wikimedia-preview.html
```

三個審核工具都只綁定本機、不呼叫 OpenRouter。標籤存 `data/annotations/manual_labels_50.csv`
（`y`／`n`／`u`），分歧說明存 `tag_disagreement_notes.csv`，品質覆核存 `quality_marks.csv`。

---

## 8. 目前進度

| 區塊                                            | 狀態      | 證據                                                                           |
| ----------------------------------------------- | --------- | ------------------------------------------------------------------------------ |
| Baseline Step 1–5                              | ✅        | notebook 第 1–5 節，8 組查詢＋4 張截圖                                        |
| Extra 1 額外資料                                | ✅        | 250 張＋`data/extra/sources.csv`                                             |
| Extra 2 Tagging                                 | ✅        | 6.3.1–6.3.3，500／500 人工標註（50 張 × 10 標籤）                            |
| Extra 3 Quality rating                          | ✅        | 6.3.4–6.3.5，300 張評級＋14 張覆核差異討論                                    |
| Extra 4–6 Listings／Uploading／Search by photo | ✅        | 6.4、6.5、6.6 與 6.11 對應分頁                                                 |
| Extra 7 Voice search                            | ✅        | 6.7，4 段錄音                                                                  |
| Extra 8 相片與影片一起搜尋                      | ✅        | 6.8.0–6.8.4，31 幀＋混合排序                                                  |
| Extra 9 Smart albums                            | ✅        | 6.9，k=9、silhouette 0.1045                                                    |
| Extra 10 Finding duplicates                     | ✅        | 6.10，最相似不同配對 0.9295                                                    |
| 測試                                            | ✅        | `pytest -q` → 153 passed, 5 subtests passed                                 |
| 交付檔                                          | ✅        | `submission/CIS341_Group06_Project_Gallery.ipynb`（全專案唯一一份 notebook） |
| AI 揭露                                         | ⏳        | 附錄 A.1、A.2 已填；A.3 尚在補齊                                               |
| 簡報（12/14，20 分）                            | ❌ 未開始 | 見 [issue #18](https://github.com/onenok/CIS341-project2/issues/18)             |

逐項的實測依據另見 [internal/docs/TASKS.md](internal/docs/TASKS.md)（內部文件）。

# CIS341 Project 2 — Searchable Photo Gallery

以小組形式建立的 CLIP 相片藝廊：用一段文字描述搜尋 50 張提供的相片，再加上自選的加分功能。

- 課程規格：[requirements/CIS341-Project2-2627.zh-hant.md](requirements/CIS341-Project2-2627.zh-hant.md)（英文版同目錄）
- 評分：Baseline 30 + Extras 50 + Presentation 20 = 100

## 目錄結構

```text
project2/
├── notebooks/gallery_dev.ipynb            開發用 notebook（輸出清空）
├── submission/                            繳交用 notebook（保留輸出，由開發檔重新產生）
├── src/gallery/                           可重用的 Python 模組
│   ├── config.py                          路徑與常數
│   ├── index.py                           相片掃描 / ID / 索引存取
│   ├── search.py                          餘弦相似度排序（CLIP 編碼待補）
│   └── ui.py                              Gradio 介面（待補）
├── tools/                                 一次性腳本（unpack_sample、sync_submission）
├── docs/                                  PLAN.md、分工表
├── data/
│   ├── sample.zip                         Moodle 提供的 50 張相片
│   ├── photos/                            解壓後的相片（不進版控，可重建）
│   └── extra/                             自選新增相片（不進版控，走 Drive 分享）
├── artifacts/                             嵌入矩陣、Decider 答案（不進版控）
├── assets/screenshots/                    notebook 與簡報用的截圖
└── requirements/                          課程規格（md / pdf / 示意圖）
```

### 關於 `.gitkeep`

Git **只追蹤檔案，不追蹤資料夾**，所以空資料夾無法 commit、clone 下來也不會出現。
本專案有幾個「資料夾要存在、但內容不進版控」的情況，用一個空的 `.gitkeep` 佔位：

| 佔位檔 | 原因 |
| --- | --- |
| `data/photos/.gitkeep` | 相片可由 `data/sample.zip` 重建，1.29 MB 不值得進版控 |
| `data/extra/.gitkeep` | 自選加分相片同樣不進版控，依規格改用 Drive 分享 |
| `artifacts/.gitkeep` | 嵌入矩陣、Decider 答案屬產出物，重跑 notebook 即可再生 |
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

Colab 上的安裝指令寫在 notebook 的設定 cell，使用 `%pip install`；相片同樣用 `tools/unpack_sample.py` 解壓。

### 三台電腦配置不同時怎麼辦

三個人（以及講師的 Colab）的機器不一樣，但**這個專案不需要一致的 GPU**，理由如下：

| 項目 | 會不會因機器不同而改變結果 | 說明 |
| --- | --- | --- |
| `torch` 是 CPU 版還是 CUDA 版 | **不會改變結果**，只影響速度 | PyPI 上的 Windows `torch` 預設就是 CPU 版（`+cpu`）。三人照 `pip install -e .` 裝，拿到的是一樣的 CPU 版 |
| 有沒有 NVIDIA GPU | 不影響 | 50 張相片用 `ViT-B/32` 在 CPU 上編碼約 10–20 秒，不需要 GPU |
| 同一模型、同一前處理 | 結果一致（浮點誤差約 1e-6） | CPU 與 GPU 的浮點運算次序不同，數值會差一點點，但不會改變 Top-5 排序 |
| 嵌入向量檔（`artifacts/`） | **不進版控** | 每人各自重建，因此不存在「你算的檔案我用不了」的問題 |

**結論：不要為 GPU 特別安裝 CUDA 版 torch。** 預設的 CPU 版在三人機器上完全一致，
也最不容易出錯。若某人真的想加速，可以在自己機器額外安裝，但**不要改 `pyproject.toml`**：

```powershell
# 選用，只影響速度；沒裝也能跑
pip install --index-url https://download.pytorch.org/whl/cu126 torch torchvision
```

已驗證可用的版本（本機 CPU）：

```text
Python      3.12.10
torch       2.15.0+cpu
torchvision 0.29.2+cpu
open-clip-torch 4.2.2
gradio      5.50.0      # pyproject 釘在 >=5.0,<6
matplotlib  3.11.2
pillow      13.0.0
numpy       2.5.5
```

`gradio` 刻意釘在 `<6`：網路上多數範例與 API 說明是 5.x，升到 6 會有 breaking change。

兩個跨機器要注意的細節：

1. **第一次執行 Step 2 會下載 CLIP 權重**（`ViT-B/32` 約 350 MB，存到 `~/.cache/huggingface`）。
   需要網路；三人各自下載一次。
2. **`open_clip.create_model_and_transforms` 回傳 3 個值**，第 3 個是 `preprocess_val`，不是 tokenizer。
   分詞器要另外用 `open_clip.get_tokenizer('ViT-B/32')` 取得。

```python
import open_clip
model, preprocess_train, preprocess_val = open_clip.create_model_and_transforms("ViT-B/32")
tokenizer = open_clip.get_tokenizer("ViT-B/32")
```

## 資料

- `data/sample.zip` 來自 Moodle 的 Project 2 Submission Box，解壓到 `data/photos/`（50 張）。
- 新增相片放 `data/extra/`，並依規格用 Google Drive / OneDrive 分享給講師，同時記錄來源。

## 協作規則

1. **main 只由組長（OneNok_HK）推送。** 組員不要直接 push main。
2. 組員一律從最新 main 開分支，命名 `<名字>/<模組>`，例如 `shing/search`、`ken/tagging`：

   ```powershell
   git fetch origin
   git checkout -b shing/search origin/main
   git push -u origin shing/search
   ```

3. 完成一個可命名的範圍就開 PR 回 main，並在 PR 描述貼上「改了什麼 / 怎麼驗」。
4. 不要用 fork。請組長把你們加為 collaborator 後直接在此 repo 開分支。
5. **`.ipynb` 衝突幾乎無法手解**（base64 輸出、`execution_count`、cell id 都會對不上），所以：
   - 一次只有一個人在改同一份 notebook；
   - 大改動前先 `git pull --rebase`；
   - 若真的衝突，以「重建該 cell」為準，不要硬解 JSON。
6. 不要 commit 進 `data/photos/`、`data/extra/`、`artifacts/`（已在 `.gitignore`）。

## 目前進度

- [ ] Baseline Step 1 環境與藝廊
- [ ] Baseline Step 2 預先計算嵌入
- [ ] Baseline Step 3 `search()`
- [ ] Baseline Step 4 Gradio 介面
- [ ] Baseline Step 5 搜尋測試表
- [ ] Extras（見 [docs/PLAN.md](docs/PLAN.md)）
- [ ] 簡報

## AI 使用揭露

規格要求每個 baseline 步驟與每個加分項旁都要寫揭露，缺漏最多扣 25 分。填寫位置：`notebooks/gallery_dev.ipynb` 最後的 AI Disclosure 區塊，格式為
`工作部分 / 我給 AI 的輸入 / AI 的輸出 / 我驗證了什麼 / 我的最終決定`。
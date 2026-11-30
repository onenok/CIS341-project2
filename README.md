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
| `torch` 是 CPU 版還是 CUDA 版 | **不影響結果**，只影響速度 | CPU 版與 CUDA 版算出的向量差異約 1e-6，不改變 Top-5 排序 |
| 有沒有 NVIDIA GPU | 只影響速度 | 50 張相片在 CPU 上 4.3 秒、GTX 1650 上 0.7 秒（實測 6.2 倍） |
| 同一模型、同一前處理 | 結果一致 | 三人必須都用 `ViT-B/32` + `pretrained='openai'`，否則向量不可比 |
| 嵌入向量檔（`artifacts/`） | **不進版控** | 每人各自重建，因此不存在「你算的檔案我用不了」的問題 |

**`pyproject.toml` 只管 CPU 版**，這樣沒 GPU 的機器與講師的 Colab 都不會被拖累。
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
7. **用 AI agent 協助時，請先讓它讀 [AGENTS.md](AGENTS.md)。** 裡面寫了 torch 版本、
   notebook 雙檔、AI 揭露等必守規則。`.github/copilot-instructions.md` 是給 VS Code
   內建 Copilot 的自動入口，內容指向同一份。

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
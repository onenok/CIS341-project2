# AGENTS.md — 給 AI agent 的工作守則

本檔供任何在此 repo 工作的 AI agent（Copilot、Claude、Cursor、Codex 等）閱讀。
人類請閱讀 [README.md](README.md)。

## 專案現況

- 主題：CIS341 Project 2，以 CLIP 做文字搜尋的相片藝廊，50 張樣本相片 + 自選加分項。
- 交付檔：`submission/CIS341_Group06_Project_Gallery.ipynb`（全專案唯一一份 notebook）。
- 評分：Baseline 30 + Extras 50 + Presentation 20。
- 第一次繳交：2026-12-13 23:59；簡報：2026-12-14。
- 組員三人，各自使用不同電腦，**硬體配置不一致**。
- **作業系統：Windows 11 + PowerShell 7**，未在其他作業系統測試過。

## 硬性規則

### 1. Python 版本固定 3.12

- `pyproject.toml` 必須維持 `requires-python = ">=3.12,<3.13"`。
- 嚴禁放寬此版本約束。

### 2. `pyproject.toml` 的 torch 維持 CPU 版

- 必須維持下列約束：

```toml
"torch>=2.2",
```

- **禁止事項**：
  - 嚴禁改為 CUDA 版。
  - 嚴禁加上 `+cu126` 之類的 local version。
- 理由：評分者會在沒有 GPU 的機器上執行；`pyproject.toml` 一旦綁定 CUDA wheel，
  那些環境將被迫下載 2.6 GB，且可能安裝失敗。本專案**不支援 Google Colab**
  （資料與產出物都在 repo 週邊的檔案系統：`data/photos`、`data/extra`、`data/videos`、
  `artifacts/`、`data/annotations/`，Colab 只看得到上傳或掛載的檔案，其餘路徑不存在）。

### 3. 若發現 torch 與本機環境／配置不相容，改 notebook 的 cell 0.2

- 此為本專案對 agent 的明確要求。
- 符合下表任一情況時，必須在 notebook 載入 torch 的位置
  （`submission/CIS341_Group06_Project_Gallery.ipynb` 的 cell 0.2「依本機環境自動選擇 torch 後端」）
  額外加上適合當前配置／環境的版本。

| 情況 | 該做的事 |
| --- | --- |
| 機器有 NVIDIA GPU，但 `torch.version.cuda is None`（裝到 CPU wheel） | 把 `CUDA_TORCH` / `CUDA_TORCHVISION` 換成與該機器驅動相符的 CUDA 版本，並在註解寫明理由 |
| 裝了 CUDA 版但 `torch.cuda.is_available()` 為 False（驅動太舊） | 降級 `CUDA_*` 常數到較舊的 CUDA 索引（例如 cu121、cu118） |
| 沒有 NVIDIA GPU（AMD／Intel 內顯、Mac） | `DEVICE` 保持 `cpu`；**不要**嘗試裝 CUDA 版 |
| 在 Colab 上跑 | **不支援**。資料與產出物都在 repo 週邊的檔案系統，Colab 只看得到上傳或掛載的檔案；不要為了 Colab 改動 notebook 的 torch 區塊 |
| `torch` 與 `torchvision` 版本不匹配（`operator torchvision::nms does not exist`） | 兩者一起換成同一個 CUDA tag 的成對版本 |

改動方式：

1. 只改 cell 0.2 的常數區（`CUDA_WHEEL_INDEX`、`CUDA_TORCH`、`CUDA_TORCHVISION`），
   或在該格下方加一個明確標註的覆寫區塊。
2. **不要改 `pyproject.toml` 的 torch 約束**（見規則 2）。
3. 在註解寫下「為什麼這個機器需要這個版本」，讓下一個人看得懂。
4. 執行該格，確認印出的 `device` 與你的預期一致。
5. 這個改動就是直接改在交付檔上，commit 即可；沒有額外的同步步驟。

已驗證的對照（本 repo 建立者的機器，GTX 1650 / 驅動 591.44）：

```text
CPU wheel : torch 2.15.0+cpu     + torchvision 0.29.2+cpu
CUDA wheel: torch 2.14.1+cu126   + torchvision 0.29.1+cu126
```

CUDA 索引上沒有 `2.15.x`，所以兩邊版本號不同、必須成對更換。

### 4. notebook 只有一份

- 唯一的一份是 `submission/CIS341_Group06_Project_Gallery.ipynb`
- 沒有「來源檔 → 交付檔」的同步步驟，**直接改這一份**
- 改完 commit 前確認 `git status` 只列出預期的檔案
- **版控中的這一份不保存執行輸出**：`outputs` 一律清空、`execution_count` 一律 `null`。
  cell 輸出會把執行者機器的絕對路徑寫進版控（`C:\Users\<名字>\...`，
  來自 PIL 警告、huggingface_hub 快取警告、`print` 出來的目錄），也讓每次 diff 變成數十 MB。
  驗證方式是完整跑一次並檢查有沒有 error／洩漏，**跑完再清空才 commit**。
  要留證據的結果另存成 `docs/` 下的圖片或表格。

### 5. AI 使用揭露要填

**填寫位置**
- 僅限填寫 `submission/` 最底部 Appendix A 的表格；每位組員各一張表。
- 每完成任一部分，必須在對應組員的表格補一列。

**欄位格式**
- 每列欄位依序為：`項次 / 工作部分 / 我使用的工具 / 我給 AI 的輸入 / AI 的輸出 / 我驗證了什麼 / 我的最終決定`。

**內容規則**
- 「我給 AI 的輸入」：使用者要求 agent 執行的事項，必須以原句填入。
- 「AI 的輸出」：必須填入 agent 實際執行的內容。
- 尚未開始的部分，必須明確標註「尚未開始」。

**禁止事項**
- 嚴禁將 agent 執行的驗證記錄為使用者執行；驗證由 agent 執行者，必須標明為 agent 執行。
- 嚴禁留空。
- 嚴禁編造未執行的工作內容。

## 常用指令

本專案的 shell 是 **Windows 的 PowerShell**，未在其他作業系統測試過。
下列指令在 cmd 或 bash 會失敗（`py -3.12`、`\` 路徑分隔都只在 PowerShell／Windows 有效）。
不要為了「跨平台」把這些指令改成 bash 版本 —— 改了就不是本專案驗證過的環境。

```powershell
# 環境（Python 3.12，不用 uv）
# 最快的方式是跑根目錄的 setup.bat：找 3.12 -> 建 venv -> 安裝 -> 解壓 -> 自我驗證，失敗即停。
# 下面是它做的事，供逐步確認或除錯。
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -e .

# 相片與短片
.venv\Scripts\python.exe tools/unpack_sample.py                                                   # 50 張相片
.venv\Scripts\python.exe tools/unpack_videos.py                                                   # 8 段短片（可選，6.8 用）

# 驗證
.venv\Scripts\python.exe -c "from gallery.index import scan_gallery; print(len(scan_gallery()))"   # 應為 50
.venv\Scripts\python.exe -m pip check                                                             # 應無衝突
```

**`py -3.12` 不能省略**：PATH 上的 `python` 在很多機器上是 Microsoft Store 的版本
（本機實測 3.10.11），建出來的 venv 會被 `requires-python = ">=3.12,<3.13"` 擋掉。

**不需要 activation**：直接呼叫 `.venv\Scripts\python.exe` 就等於指定 venv 的直譯器，
不必跑 `Activate.ps1`，也就沒有 `Activate.ps1 因為執行原則而無法載入` 的問題。
`%pip`／`!pip` 在 notebook 內並不等於這個指令：`%pip` 裝進 kernel 的直譯器，`!pip` 走 shell。

**選 kernel 是 UI 動作**：kernel 進程在第一格執行前就已啟動、直譯器已綁死，
notebook 內的任何程式碼都無法切換它。所以 `submission/` 的 0.0 只做檢查，
不合規就列出問題並 `raise`，不代為安裝。

## Git 規則

- `main` 只由 repo 擁有者推送；其他成員開 `<名字>/<模組>` 分支後開 PR
- commit message 用 Conventional Commits，body 寫「為什麼」與可量測數字
- 用 `git add -- <明確路徑>`，不要 `git add -A`
- `.ipynb` 幾乎無法解衝突：同一時間只讓一個人改同一份 notebook

## 不要做的事

- 不要 `git add` 進 `data/photos/`、`data/extra/`、`artifacts/`（已在 `.gitignore`）
- 不要改 `.gitattributes` 的行尾設定
- 不要在 notebook 裡留下測試用的絕對路徑
- 不要把 CLIP 權重或嵌入矩陣 commit 進 repo
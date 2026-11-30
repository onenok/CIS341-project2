所有 agent 工作守則都在倉庫根目錄的 [AGENTS.md](../AGENTS.md)。

必讀的三條：

1. Python 固定 3.12，`pyproject.toml` 的 `torch` **保持 CPU 版**，不要綁 CUDA wheel。
2. **若發現目前的 torch 與本機環境／配置不相容**（有 NVIDIA GPU 卻裝到 CPU wheel、
   驅動太舊導致 `torch.cuda.is_available()` 為 False、`torch`/`torchvision` 版本不匹配），
   請在 notebook 載入 torch 的位置（`notebooks/gallery_dev.ipynb` 的 cell 0.2）
   額外加上適合你當前配置的版本，並註解說明原因。
3. notebook 是雙檔：改 `notebooks/gallery_dev.ipynb`，再跑
   `python tools/sync_submission.py` 產生交付檔，不要手改 `submission/`。
# Colab 執行風險紀錄

> 建立於 2026-12-05。記錄「notebook 在全新 Colab session 直接開啟即失敗」這個問題的
> 實測證據、影響範圍與修法。
>
> **分類說明**：本檔的「事實」段落全部可用指令重現；「判斷」段落是我的推論，已分開標示。

---

## 1. 事件

使用者把 `notebooks/gallery_dev.ipynb`（或交付檔）上傳到 Google Colab，直接執行時，
**第 4 格（cell 0.1 環境探測）立即拋出 `FileNotFoundError`**，notebook 無法繼續。

---

## 2. 實際錯誤

```text
FileNotFoundError: [Errno 2] No such file or directory: '/content/project2/artifacts'
```

出錯行：cell 0.1 的 `ARTIFACT_DIR.mkdir(exist_ok=True)`
（`/usr/lib/python3.13/pathlib/_local.py` 第 722 行 `os.mkdir(self, mode)`）

---

## 3. 根本原因鏈（六條，逐條可驗證）

不是單一 bug，是六個問題疊在一起。只修第 2 條不會讓 notebook 跑起來。

| # | 位置 | 問題 | 為什麼會失敗 |
| --- | --- | --- | --- |
| 1 | `notebooks/gallery_dev.ipynb` cell 0.1 L8–12 | `find_project_root()` 在 Colab 分支**直接回傳 `/content/project2`**，不檢查該路徑是否存在，也不檢查 `data/photos` | 路徑根本不存在也照樣回傳 |
| 2 | cell 0.1 L23 | `ARTIFACT_DIR.mkdir(exist_ok=True)` **缺 `parents=True`** | 父目錄 `/content/project2` 不存在 → `FileNotFoundError`（**使用者看到的錯誤**） |
| 3 | cell 2 | 唯一的 `%pip install` **整行被註解** | 乾淨 Colab 沒有 `gradio`、`open_clip_torch` → 後面 `import gradio` 失敗 |
| 4 | 全 notebook | **沒有任何一格會 `git clone` 或取得 repo** | `/content/project2` 永遠不會出現 |
| 5 | 全 notebook | **沒有任何一格會呼叫 `tools/unpack_sample.py`** | 就算 repo 在，`data/photos/` 仍為空 → Step 1 掃到 0 張照片 |
| 6 | `pyproject.toml` L10 | `requires-python = ">=3.12,<3.13"`，Colab 目前是 **3.13** | `pip install -e .` 會被 pip 直接拒絕（`Requires-Python` 不符） |

### 補充事實

| 項目 | 實測值 |
| --- | --- |
| Colab Python 版本 | 3.13（由 traceback 路徑 `/usr/lib/python3.13/` 得知） |
| `pyproject.toml` | `requires-python = ">=3.12,<3.13"` → **Colab 上 `pip install -e .` 不可用** |
| cell 1 的說明 | 只寫「將 repo 複製到 `/content/project2`」給人看，**沒有自動化** |
| `data/sample.zip` | ✅ 有納入版控，1,349,638 bytes（`git cat-file -s HEAD:data/sample.zip`） |
| GitHub repo | ✅ **public**（`onenok/CIS341-project2`，`private: false`）→ 任何人可 `git clone` |
| 本機與 origin | 同步（`rev-list --left-right --count` = `0  0`），問題在雲端也一樣存在 |

---

## 4. Colab 上「不存在」的檔案（實測 `git ls-files`）

這是比 cell 0.1 更深的問題：即使解決了路徑，很多資料在 Colab 上根本拿不到。

| 路徑 | 版控狀態 | Colab 上的後果 |
| --- | --- | --- |
| `data/sample.zip` | ✅ 已納入 | 可用 `unpack_sample.py` 還原 50 張 |
| `data/photos/*` | ❌ `.gitignore` | 需靠 `sample.zip` 還原 |
| `data/extra/*`（250 張） | ❌ `.gitignore` | **6.2 之後全部中止**；需手動下載 `extra.rar` |
| `data/extra/sources.csv` | ❌ **未納入版控** | Extra 1 的來源清單在 Colab 不存在 |
| `artifacts/*` | ❌ `.gitignore` | 索引要重建（可接受） |
| `artifacts/decider_results.json` | ❌ `.gitignore` | **Extra 2／3／4 的標籤與評分全部看不到** |
| `artifacts/manual_labels_50.csv` | ❌ `.gitignore` | 550 格人工標註在 Colab 不存在 |
| `artifacts/tag_comparison_50.csv` 等 | ❌ `.gitignore` | 比較表需重新產生 → **要再花 API 額度** |
| `data/annotations/tag_disagreement_notes.csv` | ✅ 已納入 | 可用 |
| `data/annotations/tag_uncertain_notes.csv` | ✅ 已納入 | 可用 |

> 推論：`data/annotations/` 只納入了兩份「說明文字」，而真正的標註與比較表都在
> `artifacts/` 內，被 `.gitignore` 排除。這代表**講師在 Colab 看不到 Extra 2／3 的證據**，
> 除非交付時另外附上，或 notebook 自動從 Drive 取得。

---

## 5. 影響的分數（rubric 對照）

| Rubric 位置 | 原文 | 分 | 影響 |
| --- | --- | --- | --- |
| L49（Step 2 前言） | "Keep the code to rebuild the index from the shared gallery so **we can run your notebook in a fresh Colab session**" | Step 2 的 7.5 分整段以此為前提 | 起不來 → 前提不成立 |
| L59（Step 3 前言） | "**We will call `search` directly in a fresh Colab session** using our own queries against the 50 supplied photos" | — | 同上 |
| A.1 第 3 列（L306） | "We run our own queries in a fresh Colab session against the 50 supplied photos and assess the returned matches" | **4** | 直接歸零 |
| A.4（L368 附近） | "If data or a link is missing, we can only award marks for work we can verify" | 全案 | 無法驗證的部分不給分 |

**最壞情境**：講師上傳 notebook 到 Colab → 第一格就爆 → 只能看程式碼與截圖 → 所有需要執行才能驗證的項目都打折。

---

## 6. 第二層問題：12/14 現場演示

上台需要在 B802 CBCC 開 notebook 演示。若依賴 Colab：

- Colab 需要網路，教室網路品質未知
- Colab 冷啟動 + 安裝 `gradio`／`open-clip-torch` + 下載 CLIP 權重，估計 **3–5 分鐘**
- 6.2 之後要 300 張索引，重建時間更長
- 若現場失敗，**沒有備援**

→ 需要本機預跑 + 預錄/截圖備援（詳見 §7 層級 3）。

---

## 7. 修法（三層，依重要性排序）

### 層級 1 — 讓 notebook 在 Colab 一鍵起來（**最高優先**）

**✅ 已於 2026-12-05 在分支 `colab-bootstrap` 實作並推送（commit `e13d391`）。**
以下為實際落地的內容，共改 **3 處**，與下方草稿的差異已標明。

**cell 2 由「被註解的 `%pip install`」改為 cell 0.0 bootstrap**（實際內容）：

```python
# 0.0 Colab 一鍵準備（本機已用 pip install -e . 裝好，這格會自動跳過）。
#
# 用 Colab 的 GitHub 連結開啟本 notebook 時，/content 只有筆記本檔本身，
# 沒有 src/、data/、tools/，所以下面三件事必須自動做，否則第 0.1 格會失敗。
import subprocess
import sys
from pathlib import Path

PROJECT = Path("/content/project2")

if "google.colab" in sys.modules:
    if not PROJECT.exists():
        subprocess.run(
            ["git", "clone", "--depth", "1",
             "https://github.com/onenok/CIS341-project2.git", str(PROJECT)],
            check=True,
        )
    # 不執行 pip install -e .：pyproject.toml 限定 Python <3.13，Colab 目前是 3.13。
    # 第 0.1 格會把 src/ 插進 sys.path，所以只缺這兩個套件。
    get_ipython().run_line_magic("pip", "install -q 'gradio>=5.0,<6' open-clip-torch")
    # unpack_sample.py 用 __file__ 定位專案根目錄，從任何 cwd 呼叫都正確。
    subprocess.run([sys.executable, str(PROJECT / "tools" / "unpack_sample.py")], check=True)
    print("Colab 環境準備完成：", PROJECT)
else:
    print("非 Colab 環境，略過第 0.0 格。")
```

> 與草稿的差異：移除了 `-c core.autocrlf=false`。理由是 `.gitattributes` 已把 `*.zip` 標成
> `binary`（`git check-attr` 實測：`binary: set`、`text: unset`），`sample.zip` 不會被行尾轉換破壞，
> 而 Colab 是 Linux、本來就不會做 CRLF 轉換。少一個參數就少一個要解釋的東西。

**cell 3 的改動：只有一行**（實作後修正了原本的判斷）：

```python
ARTIFACT_DIR.mkdir(exist_ok=True)                  # 改前
ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)    # 改後
```

**`find_project_root()` 沒有改。** 原本的草稿要在 Colab 分支加「路徑不存在就報錯」，
但實測 clone 之後 `artifacts/` 一定存在（`data/.gitkeep`、`artifacts/.gitkeep` 都在版控內），
所以那段防禦是多餘的改動。**不確定性越低越好，因此不改。**

**cell 1 的說明改成**：

> - **Colab**：選擇「執行階段 → 變更執行階段類型 → GPU」，然後從第一格依序執行。
>   第 0.0 格會自動把 repo 複製到 `/content/project2`、安裝 `gradio` 與 `open-clip-torch`，
>   並解壓 `data/sample.zip` 到 `data/photos/`，不需手動準備。

**選項 A（不做影片 extra 時）**：Step 1–5 到此就能跑完（50 張）。
**選項 B（要跑到 6.x）**：cell 0.0 需再加下載 `extra.rar` 並解壓到 `data/extra/`（1.06 GB，Colab 磁碟夠但要時間）。

### 層級 2 — 讓 `search()` 的 4 分防守成立

要求：講師在**全新 session** 用**自己的查詢**對**提供的 50 張**直接呼叫 `search()`。

現況：`src/gallery/search.py` 的 `SearchEngine` 已接受 `index_dir`，`build(photos)` 接受照片清單 →
**防守路徑的程式碼已經在了，缺的只是 notebook 展示**。

需要新增一格（Step 3 之後）。以下簽名已對照 `src/gallery/search.py` L46–116 與 `src/gallery/index.py` L40 確認：

```python
# 3.3 防守：只用提供的 50 張，在乾淨的 session 直接呼叫 search()
from pathlib import Path

from gallery.index import scan_gallery
from gallery.search import SearchEngine

photos_50 = scan_gallery(PHOTO_DIR)          # 只掃 data/photos，不含 data/extra
assert len(photos_50) == 50, f"預期 50 張，實際 {len(photos_50)} 張"

engine_50 = SearchEngine(index_dir=Path("/tmp/index_50"))   # 不污染 artifacts/
engine_50.build(photos_50)                                  # encoder 由 build 內部載入

for query in ("a dog on the beach", "a red car", "an astronaut on the moon"):
    hits = engine_50.search(query, k=5)
    print(f"{query!r} -> {len(hits)} hits")
    for path, score in hits:
        print(f"   {path.stem}  {score:.4f}")
```

關鍵 API 事實（已驗證）：

- `SearchEngine(model_name, device, index_dir, batch_size)` — `index_dir` 可指定，預設 `artifacts/index`
- `SearchEngine.build(photos)` **只吃 photos**，encoder 在內部 lazy 載入
- `SearchEngine.search(query, k=5)` 回 `list[tuple[Path, float]]`，空查詢回 `[]`
- `scan_gallery(*folders)` 預設掃 `PHOTO_DIR`

### 層級 3 — 12/14 演示備援

- 本機先跑完整份 notebook 並保留輸出，將 `submission/` 的檔案作離線備份（USB + 本機）
- 預錄一段 3–5 分鐘的完整演示影片
- Gradio 演示優先用本機 `python -m gallery.ui`（不需網路）
- 準備 `artifacts/index_300/` 與 `data/extra/` 的本機副本，避免現場重算

---

## 8. 若改用 Colab 的 GitHub 連結開啟（2026-12-05 追加）

你打算用這種方式開啟：

```
https://colab.research.google.com/github/onenok/CIS341-project2/blob/main/notebooks/CIS341_Group06_Project_Gallery.ipynb
```

**這條連結目前是 404。** 實測結果：

| URL                                                                    | 結果                              |
| ---------------------------------------------------------------------- | --------------------------------- |
| `.../blob/main/notebooks/CIS341_Group06_Project_Gallery.ipynb`（你給的） | ❌ **404**（GitHub 上不存在此檔） |
| `.../blob/main/submission/CIS341_Group06_Project_Gallery.ipynb`         | ✅ 200                            |

`git ls-files notebooks submission` 實測，`notebooks/` 底下只有 `AI_EDIT_LOG.md` 與 `gallery_dev.ipynb`；
交付檔實際在 `submission/`。**正確連結**：

```
https://colab.research.google.com/github/onenok/CIS341-project2/blob/main/submission/CIS341_Group06_Project_Gallery.ipynb
```

### 8.1 這種開啟方式會不會改變修法？

**修法方向不變，但從「建議」變成「必須」，而且多了三個新風險。**

以下三點決定了「必須」：

1. 透過 GitHub 連結開啟時，Colab **只把那個 `.ipynb` 抓下來**放進 `/content`。
   `/content` 只有筆記本檔本身，**沒有 `src/`、`data/`、`tools/`、`artifacts/`**。
   → cell 0.0 的 `git clone` 不是可選項，是唯一能讓 `from gallery...` 與 `data/photos` 存在的途徑。
2. 這種方式**不會**把 repo 放在 `/content/project2`，而 cell 0.1 的 Colab 分支寫死要那個路徑。
3. Colab 的 GitHub 開啟**不會**在 notebook 內留下 repo URL 可供程式讀取，所以 URL 必須寫成常數（層級 1 的 `REPO_URL` 已經是）。

### 8.2 三個新風險

| #   | 風險                                                                                                                                 | 對策                                                                     |
| --- | ------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------ |
| R1  | **連結釘在 `main` 分支。** 你修好的內容若沒 commit + push 到 `main`，12/14 開連結拿到的還是舊的壞版本。**目前就已經是這個狀態**（見 8.3） | 修完 → `sync_submission.py` → commit → `git push origin main` → 再開連結 |
| R2  | **repo 必須維持 public。** 若評分前改成 private，連結立刻失效                                                                        | 到評分結束前不要改 private／不要改 repo 名                               |
| R3  | **在 Colab 裡的修改無法存回 GitHub。** 只能在「檔案 → 儲存副本到雲端硬碟」                                                                  | 不要在 Colab 改完就當作已完成；一律回本機改 `gallery_dev.ipynb` 再同步   |

### 8.3 目前已經存在的分支落差（實測）

| 檔案                                       | 6.4／6.5／6.6 的標題層級 | 是否已進版控 |
| ------------------------------------------ | ------------------------ | ------------ |
| 本機 `notebooks/gallery_dev.ipynb`（工作區）| `###`                    | ❌ 未提交     |
| GitHub `submission/...ipynb`（`main`）      | `####`                   | ✅ 已提交     |

- `git status`：`M notebooks/gallery_dev.ipynb`，diff 為 **+5 / −4 行**
- `git rev-list --left-right --count origin/main...HEAD` = `0  0`（沒有未推送的 commit）
- 內容就是 6.4／6.5／6.6 由 `####` 改 `###`，加 1 處輸出 metadata

→ 也就是說，**現在用 GitHub 連結開起來的版本，比你本機的版本舊。** 這個落差本身不影響執行，
但它證明了 R1 是真的會發生：只要不同步 push，Colab 拿到的就不是你以為的那份。

### 8.4 附帶確認（不是問題）

- **`.zip` 不會被行尾轉換破壞**：`.gitattributes` 有 `*.zip binary`，
  `git check-attr -a data/sample.zip` 回 `binary: set`、`text: unset`。clone 後可直接用。
- **`unpack_sample.py` 可從任何 cwd 呼叫**：它用 `Path(__file__).resolve().parents[1]` 定位 ROOT，
  所以 `subprocess.run([sys.executable, "/content/project2/tools/unpack_sample.py"])` 一定正確。
- **`sample.zip` 結構**：52 個 entry，全部在 `sample/` 之下，`unpack_sample.py` 用
  `PurePosixPath(...).name` 攤平 → 解出 **50 張**，與 `data/photos/` 現有張數一致（實測 50）。
- **clone 大小**：版控內最大的檔案是 `data/sample.zip`（1.35 MB）、兩個 notebook（各 8.1 MB）、
  `requirements/` 的 PDF 與圖（合計約 6 MB）。`--depth 1` clone 約 15–20 MB，Colab 幾秒可完成。
- **不需要更新 `pyproject.toml`**：cell 0.1 已把 `src/` 插進 `sys.path`，
  所以不 `pip install -e .` 也能 `import gallery`。這正好繞過「Colab 是 3.13、`<3.13` 會擋」的問題。

---

## 9. 待你決定

1. ~~是否採用層級 1 的改法~~ → **已採用，在分支 `colab-bootstrap`（commit `e13d391`）**。
   待你在 Colab 實測後合併進 `main`。
2. 選項 A（只跑到 Step 5）還是選項 B（連 6.x 都要能在 Colab 跑）？
3. Extra 2／3 的證據檔案（`artifacts/*.csv`、`decider_results.json`）
   是否要改放到 `data/annotations/` 納入版控，或改由 notebook 從 Drive 下載？
4. 12/14 的演示要走本機還是 Colab？
5. ~~是否改用 `submission/` 的連結~~ → **是**，見 §8。

### 9.1 驗收步驟（分支測試用）

```
https://colab.research.google.com/github/onenok/CIS341-project2/blob/colab-bootstrap/submission/CIS341_Group06_Project_Gallery.ipynb
```

1. 開啟後，「執行階段 → 變更執行階段類型 → 選 GPU」
2. 「執行階段 → 全部執行」
3. 預期：第 0.0 格印出 `Colab 環境準備完成： /content/project2`，其後 Step 1 印出 50 張
4. 確認沒問題後再合併進 `main`；**合併後**把上面的 `colab-bootstrap` 換成 `main` 就是正式連結

---

## 附錄：重現方式

```powershell
# 1. 確認 notebook 在 Colab 分支的行為
Select-String -Path notebooks\gallery_dev.ipynb -Pattern 'content/project2|mkdir'

# 2. 確認 pyproject 的 Python 限制
Select-String -Path pyproject.toml -Pattern 'requires-python'

# 3. 確認 repo 是公開的（可直接 git clone）
curl.exe -s https://api.github.com/repos/onenok/CIS341-project2 | Select-String '"private"'

# 4. 確認哪些資料沒有納入版控
git ls-files data/

# 5. 確認可以用來開 Colab 的 notebook 路徑（哪一條 404）
git --no-pager ls-files notebooks submission
curl.exe -s -o NUL -w "%{http_code}  submission`n" https://github.com/onenok/CIS341-project2/blob/main/submission/CIS341_Group06_Project_Gallery.ipynb
curl.exe -s -o NUL -w "%{http_code}  notebooks`n"  https://github.com/onenok/CIS341-project2/blob/main/notebooks/CIS341_Group06_Project_Gallery.ipynb

# 6. 確認 .zip 不會被行尾轉換搞壞
git --no-pager check-attr -a data/sample.zip

# 7. 確認本機 dev notebook 是否與 main 有落差
git --no-pager status --short
git --no-pager rev-list --left-right --count origin/main...HEAD
```
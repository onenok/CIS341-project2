# PR #9（`cardo/main_format`）審查結果與 rebase 指引

> 審查者：Ho Nok Hei
> 審查日期：2026-12-07
> 對象：PR #9，2 個 commit（`ba79e4f added extra 6.4 with your main format`、`67dd541 completed 6.6`）
> 基準：`origin/main` = `f0c53c4`（已含 PR #10、#11 與 `33e9115`）

## 一、為什麼現在不能合併

| 事實 | 數字 |
| --- | --- |
| merge-base | `ee5583c`，落後現行 `origin/main` **17 個 commit** |
| 衝突區塊 `notebooks/gallery_dev.ipynb` | **25 個** |
| 衝突區塊 `submission/CIS341_Group06_Project_Gallery.ipynb` | **27 個** |
| 移除衝突標記後的 JSON | 仍無法解析（`Expecting ',' delimiter`） |

你的分支是以 **10/54 格的舊版筆記本**為底重排成 61 格，與現行 `origin/main` 只有 19 格逐字相同。
直接合併會把 `main` 上這 17 個 commit 的成果一併蓋掉，因此不能按「解衝突」的方式處理。

## 二、請執行 rebase

```powershell
git fetch origin
git switch cardo/main_format
git rebase origin/main
```

衝突只會出現在 `notebooks/gallery_dev.ipynb` 與 `submission/CIS341_Group06_Project_Gallery.ipynb`。
其餘 50 個檔案（`data/sample/sample/*.jpeg`）不會衝突。

**建議做法：不要逐格解衝突。** 改成：

1. rebase 時若整份筆記本衝突，直接取 `origin/main` 的版本：
   `git checkout --theirs notebooks/gallery_dev.ipynb submission/CIS341_Group06_Project_Gallery.ipynb`
   （rebase 過程中「theirs」= 你要套用上去的 `origin/main`）
2. `git rebase --continue`，把分支回到「與 `main` 完全相同」的狀態
3. 再依下面第五節，把 6.4／6.5／6.6 加成 **一個乾淨的 commit** 疊上去

這樣 diff 只會有你真正新增的內容，review 一次就能過。

## 三、合併後會退回舊狀態的位置（rebase 後必須確認還在）

以下多數**不是你的改動造成的**，而是分支點 `ee5583c` 本來就是這樣；
列出來是因為合併你的版本會讓 `main` 退回那個狀態。請在 rebase 後確認它們還是現行版。

| 位置 | 分支點 `ee5583c` 的狀態 | 現行 `origin/main` | 是否你造成 |
| --- | --- | --- | --- |
| cell 0 貢獻表 | 姓名／學號空白 | 三列完整 | ❌ 不是（你只補了 `Chui Lap Tsuen` 與 `Baseline 1-3,`） |
| cell 5／8／11 等 | 「（本組唯一的 AI 揭露）」 | 已移除該贅語 | ❌ 不是 |
| cell 55 | 「6.11 整合介面：三個分頁」 | 四個分頁 + `mixed_search` | ❌ 不是 |
| 6.3.7 | 只有 2 格 | 3 格（新增程式格與結論段） | ❌ 不是 |
| 6.8 影片搜尋 | 沒有這一節 | 4 格 | ❌ 不是 |
| A.2 | 8 列空白模板 | 10 列英文（PR #11） | ⚠️ 你的版本 7 列 |
| cell 17（Step 4） | `demo.launch(allowed_paths=[str(PHOTO_DIR)])` | `build_interface` + `serve_paths()` | ✅ **是**：你改成 `base_interface.launch(allowed_paths=["C:\\"])` |

`allowed_paths=["C:\\"]` 會把整顆 C 槽開放給瀏覽器，這條不能進去；現行版由
`gallery.ui.serve_paths()` 只回傳五個資料夾（`data/photos`、`data/extra`、`artifacts`、
`data/videos`、`data/video_frames`）。

## 四、Step 5 的數據錯誤（最重要）

我用**現行索引**（50 張、QuickGELU 修正後）重跑了你表格裡的 8 組查詢。
`Acceptable count` 那一欄 8 組全部正確，但 `Top-5 returned` 只有 **2/8** 與現況相符。

| # | Query | 你的 Top-5 | 現行索引實測 | 相符 |
| --- | --- | --- | --- | --- |
| 1 | a person playing guitar | 19194601, 19065962, 19274991, 19143468, 19093516 | 19194601, **19274991, 19143468, 19240445, 19065962** | ❌ |
| 2 | a red car | 19342807, 19294341, 19116737, 19314807, 19143386 | 19342807, **19143386, 19294341, 19314807, 19316799** | ❌ |
| 3 | a Border Collie in forest | 19225715, 19225713, 19310131, 19332792, 19336075 | 同左 | ✅ |
| 4 | a black guy using laptop | 19240445, 19143468, 19065962, 19336075, 18758963 | 同左 | ✅ |
| 5 | a dog | 19225715, 19225713, 19332792, 19225765, 19093516 | **19225713, 19225715**, 19332792, 19225765, **10787150** | ❌ |
| 6 | a woman | 19310131, 19116737, 19237696, 19093516, 19031636 | **19237696, 19310131, 19225765, 18758963, 19274991** | ❌ |
| 7 | a jet fighter | 19093516, 19116737, 19294342, 19294341, 19085886 | **19294342**, 19116737, **19093516**, 19294341, **19168478** | ❌ |
| 8 | a cosplayer | 19031636, 19310131, 19237696, 19065962, 19274991 | 19031636, **19237696, 19274991, 18758963, 19310131** | ❌ |

原因是那份表是 **12/04 QuickGELU 修正之前**跑的。現行 `main` 的 cell 18 已經有這段說明，
你的改寫把它刪掉了，所以要補回來（見下）。

### 連帶要改的敘述句

| 你的句子 | 問題 | 改成 |
| --- | --- | --- |
| `Query 5 ... 19225765(woman holding dogs) and 19093516(sea view) filled the remaining Top-5 slots` | 第 5 名現在是 `10787150`，不是 `19093516`（海景） | `... 19225765 (woman holding dogs) and 10787150 filled the remaining slots; the sea view (19093516) was fifth before the QuickGELU fix.` |
| `Query 6 ... ranked 1st and 3rd respectively` | 應為第 1 與第 2 名 | `ranked 1st and 2nd respectively` |
| `Query 6 ... alongside 19116737(a flower), 19093516(farbrics hanging in forest), and 19031636(two woman in kimono)` | 這三張都已不在 Top-5，現為 `19225765`、`18758963`、`19274991` | 換成這三個 ID，並重新說明它們為何被排進來 |
| `In Query 5, expected photos all appeared in the Top-5` | 這句仍然成立，可保留 | — |
| `Single-Match Queries (Queries 1–4): Each query returned its expected photo at rank #1` | 仍然成立（4 組都是第 1 名），可保留 | — |

### 你的版本還刪掉了這段（要補回）

> **預期清單修正（2026-12-04）**：Query 5 原本把 `19261795` 列為「狗」，核對原圖後確認那是一隻山羊，
> 已改為 `19225715`、`19225713`、`19332792` 三張真正的狗；可接受結果數因此由 1 修正為 3。
> 這是預期清單寫錯，不是模型表現變動。

以及這段（QuickGELU 的時間戳說明）：

> 四張截圖由 Chui Lap Tsuen 於 2026-12-03 擷取，早於 2026-12-04 的 QuickGELU 修正，
> 因此相似度小數與現行索引相差約 0.003，個別名次也有微調；第一名與「缺席主題仍回傳前五名」
> 的結論不變。**現行索引的完整數字以下一格的表格為準。**

## 五、需要修正的地方

### 5.1 你的改動造成的

| 位置 | 你的寫法 | 實際 |
| --- | --- | --- |
| cell 17（Step 4） | `base_interface.launch(allowed_paths=["C:\\"])` | 分支點是 `demo.launch(allowed_paths=[str(PHOTO_DIR)])`；現行是 `build_interface` + `serve_paths()`。開放整顆 C 槽不可接受 |
| Step 5 的 Top-5 表格 | 8 組查詢的 ID 清單 | 6/8 與現行索引不符（見第四節）；`Acceptable count` 全對 |
| Step 5 的敘述句 | 見第四節的三句 | 依現行索引改寫 |
| A.2 | 7 列 | 現行 10 列（PR #11 併入，不能退回） |

### 5.2 來自分支點 `ee5583c`，不是你的改動

這三項你的版本的確還是舊內容，但**原本就是舊的**，只要 rebase 到 `origin/main` 就會自動變成新版：

| 位置 | 舊內容 | 現行 |
| --- | --- | --- |
| cell 5／8／11 等 | 「（本組唯一的 AI 揭露）」 | 已移除（三張表都有揭露，不是唯一） |
| cell 0 貢獻表 | 姓名／學號空白 | 三列完整 |
| cell 55 | 「6.11 整合介面：三個分頁」 | 四個分頁 + `mixed_search` |

同樣地，6.3.7 只有 2 格、沒有 6.8 影片搜尋這兩件事，也是分支點就沒有，不是被刪掉的。

## 六、6.4／6.5／6.6 的程式碼：可用，但架構要改

我逐一核對過你用的 API，**全部存在且簽名吻合**：

| 你用到 | 現行 `main` | 結果 |
| --- | --- | --- |
| `labels.has_labels / tags / quality` | 存在 | ✅ |
| `SearchEngine(device=, index_dir=)` | 存在 | ✅ |
| `build_index / save_index / scan_gallery` | 存在 | ✅ |
| `ARTIFACT_DIR / "index_300"` | 與 6.2、6.9 慣例一致 | ✅ |
| `encode_images` 未正規化 | `rank()` 內部會 `normalize()` | ✅ |
| `format_results(results)` | 吃 `list[tuple[Path, float]]` | ✅ |

**唯一的架構問題**：`filter_interface.launch(...)` 是**第二個** Gradio app。

實測（nbclient + `ipykernel`，gradio 5.50.0）：Jupyter kernel 內 `sys.ps1` 存在，
所以 `is_in_interactive_mode` 為 True，`launch()` **不會阻塞**、下一格照樣執行。
換句話說，你原本的寫法在 notebook 裡跑得完 Run All，這點我先前判斷錯了。

它真正的問題有三個：

1. 多一個 app 在跑：同一份筆記本會有兩個伺服器、兩份 UI，評分者要點兩次
2. 違反現行 6.11 的前提「整份 notebook 唯一的介面」
3. 重複 import：`build_index`、`save_index`、`scan_gallery` 各兩次，`encode_texts` 兩次
4. `IMAGE_EXTS`／`UPLOAD_DIR`／`filter_engine` 在宣告它們的那一格**之前**就被函式引用

（唯一會阻塞的組合是 `debug=True`：gradio 的 `block_thread()` 是 `while True: sleep(0.1)`，
而且 `debug` 是獨立條件，`prevent_thread_lock=True` 也救不回來。所以 `debug=True` 不要放進交付檔。）

**改法**：三個函式保留，但改成注入 `build_interface`，由 6.11 那一個 `launch()` 統一啟動。
具體的參數與程式碼我會另外附上（見 `docs/plan/hugo/pr9-salvage-plan.md` 第六節），
你 rebase 完直接貼上即可。

## 七、`data/sample/sample/` 的 50 張 `.jpeg`

與 `data/sample.zip` 內容重複（1.3 MB）。`tools/unpack_sample.py` 解壓到 `data/photos/`，
所以這 50 張不需要進版控。建議 rebase 後移除：

```powershell
git rm -r --cached data/sample/sample
```

並在 `.gitignore` 加 `data/sample/sample/`。

## 八、rebase 後的檢查清單

- [ ] `git log --oneline origin/main..HEAD` 只有你自己新增的 commit
- [ ] `python -m pytest tests -q` → 144 passed
- [ ] `python -m ruff check src tests` → All checks passed
- [ ] `python tools/sync_submission.py` 重跑，`submission/` 與 `notebooks/` 逐格相同
- [ ] notebook 仍是 61 格、A.1 35 列、A.2 10 列、A.3 有你的列
- [ ] `git diff origin/main --stat` 只列出你真正改的檔案
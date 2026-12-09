# PR #9 整合（6.4／6.5／6.6）— 設計與實作計劃

> 相關：[pr9_review.md](../../teammate_messages/cardo/pr9_review.md)、
> [listing-extra4-plan.md](listing-extra4-plan.md)、[TASKS.md](../../TASKS.md)
> 決策者：Cardo（2026-12-07）：**方案 A ＋ 300 張索引**

## 問題陳述

`cardo/main_format` 上有 6.4（Listings 5%）、6.5（Uploading 10%）、6.6（Search by photo 5%），
但**現行 `main` 的 6.11 沒有這三個功能**。Cardo 的 6.4.3 另外建了一個 `filter_interface`
（四頁 `gr.Blocks`），它與 6.11 的 `demo` 是兩個獨立的 app，而且 `filter_interface` 從未 `launch()`。

requirement 對這三項的敘述都是「**in the interface**」，所以功能必須出現在 6.11 的分頁上，
不能只停在程式碼與輸出。目前的整合版 `C_integrated.ipynb` 就是這個狀態：程式在、畫面不在。

## 設計演進紀錄

| 版本 | 方案 | 結果 |
| --- | --- | --- |
| v1 | 直接合併 PR #9 並逐格解衝突 | ❌ 25／27 衝突區塊、JSON 不合法；合併後會退回分支點 `ee5583c` 的狀態 |
| v2 | 退回 Cardo 自行 rebase，我方不介入 | ❌ 時間不可控（截止 12/13） |
| v3 | 函式原樣搬進 notebook，`launch()` 換成注入 `build_interface` | ❌ 當時以為 `launch()` 會阻塞；實測後此理由作廢 |
| v4 | 三個函式移入 `src/gallery/browse.py`，`build_interface` 加三個具名參數 | ❌ Cardo 希望程式留在 notebook 可直接看到；這是他這條分支的原始目的 |
| **v5（採用）** | `build_interface(..., extra_tabs=())`，分頁 builder 留在 notebook | ✅ `src/` 只動 6 行；Cardo 的函式、版面、`.click` 接線全部留在 notebook |
| **v6（採用）** | 同 v5，但三個 builder 從 6.4 結尾搬到 6.11：builder 格編號 `# 6.11.1`，原介面格改成 `# 6.11.2`；6.4／6.5／6.6 各加一行指引 | ✅ 與 6.9／6.10 的「6.x 只管資料、6.11 組介面」慣例一致；執行順序不變（見下） |

### v4 → v5 的實測依據

| 當時的假設 | 實測結果 | 影響 |
| --- | --- | --- |
| Jupyter 內 `launch()` 會阻塞 | ❌ kernel 內 `sys.ps1` 存在 → 預設 `launch()` 不阻塞；只有 `debug=True` 會 | 「不能 Run All」不能當理由 |
| 分頁只能由 `ui.py` 建 | ❌ `with gr.Tab(label): build_tab()` 可行（gradio 5.50.0 實測：3 個分頁、事件正常註冊、`len(demo.fns)` 正確） | 版面可以留在 notebook |

### v5 → v6 的實測依據

使用者 2026-12-07 選定：把三個 builder 搬進 6.11，編號 `# 6.11.1`（原介面格改成 `# 6.11.2`），
並在 6.4／6.5／6.6 各加一行「分頁建構在 6.11.1」的指引。

| 檢查 | 實測結果 | 影響 |
| --- | --- | --- |
| 誰引用這三個名字 | 只有定義格與 6.11.2（`extra_tabs=[...]`）；6.7／6.8／6.9／6.10 全無 | 搬移不改變 Run All 的執行順序 |
| 該格有無輸出 | `execution_count = None`、`outputs = []` | 搬移不丟證據 |
| 名字解析時機 | `def` 內引用在呼叫時才解析 | 定義只要在 6.11.2 之前即可 |
| Step 4 的 gate（cell 17） | 只看 `(ARTIFACT_DIR / "index_300").is_dir()` | 與 builder 無關，不受影響 |

## 目標行為

`demo` 由 4 個分頁變成 **7 個**，仍然只有一個 `launch()`：

| 分頁 | 來源 | 綁定索引 |
| --- | --- | --- |
| Text Search | `ui.build_interface` | **300 張**（`engine.search`）／有 6.8 幀向量時 300 張＋影片幀 |
| Voice Search | `ui.build_interface` | **300 張**（同一個 `search` 參數） |
| Albums | `ui.build_interface` | 300 張 |
| Duplicates | `ui.build_interface` | 300 張 |
| **Browse by tag** | notebook `build_browse_tab()` | **300 張** |
| **Add Photos** | notebook `build_upload_tab()` | **300 張**（寫入 `index_300`） |
| **Search by Photo** | notebook `build_photo_tab()` | **300 張** |

Step 4 的示範介面（cell 17 的 `demo`）**維持 50 張**，因為 Step 5 的 8 組查詢表與四張截圖
都是以 50 張索引產生的，那些證據不改。

## 架構決策

### 決策一：`extra_tabs` 而不是三個具名參數

`ui.py` 只加一個參數與 4 行迴圈：

```python
ExtraTab = tuple[str, Callable[[], None]]

def build_interface(
    search: SearchFn,
    k: int = 5,
    *,
    ...,
    extra_tabs: Sequence[ExtraTab] = (),
) -> gr.Blocks:
    ...
        for label, build_tab in extra_tabs:
            with gr.Tab(label):
                build_tab()
```

- **拒絕的方案**：`browse_filters=`／`add_photos=`／`photo_search=` 三個具名參數。
  那要把 Cardo 的版面搬進 `ui.py`（約 60–80 行），他就看不到自己寫的分頁長相。
- **接受的代價**：分頁內部沒有 `pytest` 覆蓋。這一層的證據改用 6.4／6.5／6.6 各格的
  實際執行輸出，與 6.7 語音、6.8 影片現在的舉證方式一致。

### 決策二：builder 留在 notebook，且不得自己開 `gr.Blocks()`

`build_tab()` 被呼叫時已經在 `demo` 的 context 裡，再開一層 `Blocks` 會產生第二個 app。
Cardo 原本的 `with gr.Blocks() as filter_interface:` 要改成 `def build_xxx_tab():`，
內容不變、縮排退一層。

### 決策三：Cardo 原版 6.4.3 的 Text Search 分頁不併

Cardo 的 `filter_interface` 有四頁，第一頁是 Text Search，與 6.11 重複（6.11 那頁還支援
影片混排）。整合後只併三頁，Text Search 由 6.11 提供。（他的 `# 6.4.3` 編號在本 repo 已不存在：
使用者把它改成 `# 6.4-5-6`，v6 再搬進 6.11 成為 `# 6.11.1`。）

### 決策四：三個分頁綁 300 張

Cardo 2026-12-07 明確選擇 300 張 cache。實作上 builder 的 closure 直接抓 6.4.1 建的
`filter_engine`（`ARTIFACT_DIR / "index_300"`），不需要經過 `build_interface` 傳遞。

### 決策五：6.11 的 Text Search 改綁 300 張（`engine.search`）

原本 6.11.1 傳的是 `search`（50 張），而 `mixed_search` 內部用的是 `engine`（300 張）。
結果是同一個 Text Search 分頁「有跑 6.8 就 300 張、沒跑就只有 50 張」，同一份交付檔在
不同機器上會給出不同的 Top-5。這是加 `mixed_search` 時沒有回頭統一造成的，不是設計。

- **選擇**：6.11.1 的第一個參數由 `search` 改成 `engine.search`，七個分頁全部落在 300 張上。
- **不動的東西**：Step 4 的示範介面（cell 17 的 `demo = build_interface(search, k=5)`）維持 50 張。
  Step 5 的 8 組查詢表、四張截圖、`assets/screenshots/` 六張圖、A.1 的數字全部指的是
  Step 4 那個 50 張的介面，因此一句都不用改。
- **相容性已核對**：`SearchFn = Callable[[str, int], Sequence[tuple[Path, float]]]`（`ui.py:31`）；
  `SearchEngine.search` 的簽名是 `(self, query: str, k: int = 5) -> list[tuple[Path, float]]`，
  bound method 傳進去型別相符，`run()` 以 `search(query, k)` 位置參數呼叫也相符。
- **拒絕的方案**：全部統一 300 張（連 Step 3／4／5 的 `search()` 一起換）。那要重跑
  Step 5 的表格、重拍 4 張截圖、重做 6 張 assets、回頭改 A.1 的引用數字，
  換來的只是「Step 4 與 6.11 用同一份索引」這一點，不值得。
- **副作用**：Voice Search 與 Text Search 共用 `build_interface` 的 `search` 參數，
  所以語音分頁也會變 300 張。這是一致的，且 6.7 的轉錄示範用的是 `search()` 直接呼叫
  （50 張），兩者的差異要在 6.11 的說明寫一句。

### 決策六：改動邊界——只修程式碼與過時敘述，不新增他沒寫的文字

使用者 2026-12-07：「之前允許修正的部分只限於代碼，以及過時文本。原本不存在的文本不應增加。」

| 類別 | 動作 | 例子 |
| --- | --- | --- |
| 會壞的程式碼 | ✅ 修 | 宣告順序、重複 import、`IMAGE_EXTS` 的 `.bmp`、兩個 `Blocks` |
| 過時敘述 | ✅ 修 | 分頁數量、章節編號 |
| 他沒寫的說明 | ❌ 不加 | 節錄說明、設計理由、對照表、作者歸屬註記 |

單元編號（`# 6.4.1`）可以留，那是全份 notebook 既有的格式；不要在後面補解釋。

## 介面設計

### `src/gallery/ui.py`（+7 行）

```python
# 型別別名放在檔案上方既有別名旁
ExtraTab = tuple[str, Callable[[], None]]

# build_interface 的簽名尾端
    extra_tabs: Sequence[ExtraTab] = (),

# docstring 補一段
    ``extra_tabs`` appends caller-built tabs after the built-in ones. Each item is
    ``(label, builder)``; ``builder`` runs inside ``with gr.Tab(label):`` and must
    create its own components and wire its own events.

# 在 Duplicates 分頁之後、return demo 之前
        for label, build_tab in extra_tabs:
            with gr.Tab(label):
                build_tab()
```

### `notebooks/gallery_dev.ipynb`

使用者已手動把 6.4／6.5／6.6 拆成三節（`###` 標題 + 各自的 code 格），現為 69 格。
下表是搬移後的目標佈局（v6）。

| cell（搬移後） | 內容 | 狀態 |
| --- | --- | --- |
| 44 | `### 6.4 Listings from saved results（5%）` | 使用者已拆出 |
| 45 | `# 6.4.1` setup（import、`IMAGE_EXTS`、`filter_engine`、`tag_choices`、`quality_choices`） | 已完成 |
| 46 | `# 6.4.2` `browse_by_filters` | 使用者已從 46 拆出 |
| 47 | `### 6.5 Uploading photos（10%）` | 使用者已拆出 |
| 48 | `# 6.5` `add_photos` | 使用者已拆出 |
| 49 | `### 6.6 Searching by photo（5%）` | 使用者已拆出 |
| 50 | `# 6.6` `search_by_photo` | 使用者已拆出 |
| ~~51~~ | ~~`# 6.4-5-6` 三個 builder~~ | **搬走**（原位置刪除） |
| 52–61 | 6.7／6.8／6.9／6.10 | 不動 |
| 62 | `# 6.11.1` 三個 builder（`build_browse_tab`／`build_upload_tab`／`build_photo_tab`） | **新位置** |
| 63 | `### 6.11 整合介面：七個分頁（示範用）` | 已改 7 列 |
| 64 | `# 6.11.2` `build_interface(engine.search, ..., extra_tabs=[...])` | 編號由 `6.11.1` 改 `6.11.2` |

6.4／6.5／6.6 的 `###` 標題下各加一行指引（使用者 2026-12-07 同意）：

```markdown
> 分頁的版面與事件接線在 6.11.1；本節只定義行為。
```

builder 格的第一行改為 `# 6.11.1`，內容（三個 `def`）不變：

```python
# 6.11.1 三個分頁的版面；由 6.11.2 的 build_interface(extra_tabs=...) 呼叫。
def build_browse_tab():
    with gr.Row():
        tag_dd = gr.Dropdown(choices=tag_choices, value="All", label="Tag Filter")
        ...
    for trigger in (run_btn.click, query_box.submit, tag_dd.change,
                    qual_dd.change, k_slider.change):
        trigger(browse_by_filters, inputs, outputs)


def build_upload_tab(): ...


def build_photo_tab(): ...
```

## 實作步驟

| # | 動作 | 獨立驗證 | 狀態 |
| --- | --- | --- | --- |
| 1 | `ui.py` 加 `ExtraTab` 別名、`extra_tabs` 參數、4 行迴圈 | `pytest tests/test_ui.py -q` 全綠 | ✅ 2026-12-07 |
| 2 | `tests/test_ui.py` 加 2 個測試：builder 被呼叫且分頁標題出現；`extra_tabs=()` 時沒有多餘分頁 | 新增 2 個通過 | ✅ 2026-12-07 |
| 3 | notebook 新增 6.4／6.5／6.6 五格（含三個 builder，刪掉 Cardo 重複的 Text Search 頁） | 該格執行無錯，`filter_interface` 這個名字不再存在 | ✅ 2026-12-07 |
| 4 | notebook 6.11：第一個參數 `search` → `engine.search`、加 `extra_tabs=[...]`；分頁表改 7 列並寫明 300 張 | 重跑該格，`demo.blocks` 出現 7 個 Tab 標題；Text Search 的結果含額外相片 | ✅ 2026-12-07 |
| 5 | `.gitignore` 加 `data/uploads/` | `git status` 不出現上傳檔 | ✅ 2026-12-07 |
| 6 | `docs/TASKS.md` 補記；A.1 補一列揭露（記 salvage，Cardo 的記在 A.3） | 對照 `git diff` | ✅ 2026-12-07 |
| 7 | `python tools/sync_submission.py` | dev 與 submission 逐格 0 差異 | ✅ 2026-12-07 |
| 8 | `pytest -q`、`ruff check src/gallery tests` | 全綠、無新 E501 | ✅ 2026-12-07（146 passed） |
| **9** | **v6：三個 builder 由 6.4 結尾搬到 6.11 之前，編號 `# 6.11.1`；原介面格改 `# 6.11.2`；6.4／6.5／6.6 各加一行指引；A.1-35 與 `TASKS.md` 的「五格」描述同步修正** | 搬後 `git diff` 只有刪 43 行／增 43 行＋三行指引；重跑 6.11 仍 7 個分頁；`sync_submission.py` 0 差異 | ⏳ 待辦（2026-12-08） |

## 驗證

**自動**

| 檢查 | 指令 | 期望 |
| --- | --- | --- |
| 測試 | `pytest -q` | 144 → 146 passed |
| 風格 | `ruff check src/gallery tests` | All checks passed |
| 交付檔同步 | `python tools/sync_submission.py` 後逐格比對 | 0 差異、`str_source = 0` |
| 相依 | `python -m pip check` | No broken requirements |

**手動（真索引，非 mock）**

| 案例 | 操作 | 期望 |
| --- | --- | --- |
| 七個分頁 | 執行 6.11.1 | `Text Search / Voice Search / Albums / Duplicates / Browse by tag / Add Photos / Search by Photo` |
| 6.11 綁 300 | 在 6.11 的 Text Search 搜 `a red flower` | 回傳的 ID 含額外相片（例如 `wikimedia-49589527`），與 Step 5 表格（50 張）不同是預期行為 |
| Step 4 仍綁 50 | 只跑到 cell 19（不跑 6.2） | `demo` 的 Top-5 與 Step 5 表格逐列相同 |
| 只有一個 app | 檢查 cell 17 的 `HAS_EXTRAS_INDEX` 分支 | `index_300` 存在時 17 不 launch，只有 6.11 launch |
| 6.4 篩選 | `plants` ＋ 評級 ≥2 | `Showing N of 124 matching photo(s).`，caption 全含 `plants` |
| 6.4 先篩後排 | 同上 ＋ `a red flower` | 結果落在交集內、similarity 由高至低 |
| 6.5 上傳 | 上傳 1 張新圖 | 狀態列 `Added 1 photo(s). Total: 301.`，重跑 6.11 後仍在 |
| 6.6 以圖找圖 | 用圖庫內一張當查詢圖 | Top-1 是 1.0000 的自己（Cardo 選擇保留原樣） |
| 空結果 | 找一個空交集 | 顯示 `No photos match the selected filters.`，不是空白牆 |

## 風險與注意事項

| 風險 | 說明 | 緩解 |
| --- | --- | --- |
| builder 內又開 `gr.Blocks` | 會產生第二個 app | builder 只允許 `gr.Tab` 內容層級的元件；實作後檢查 `demo.blocks` 只有一組 Tab |
| builder 在 `with gr.Tab` 之外被呼叫 | 元件掛到錯的父層 | `ui.py` 的迴圈是唯一呼叫點 |
| 6.5 直接覆寫 `index_300` | 寫壞就沒有 300 張索引，只能重跑 6.2（約 5 分鐘 GPU） | 上傳前確認 `index_300` 已存在；必要時先複製一份 `index_300.bak` |
| 上傳目錄進版控 | `data/uploads/` 目前沒被忽略 | 步驟 5 補 `.gitignore` |
| 分頁內部沒有 pytest | builder 裡的錯誤只在執行時出現 | 6.4／6.5／6.6 三格必須留下實際輸出後才同步交付檔 |
| 索引不一致（50 vs 300） | Step 4 的 `demo` 是 50 張、6.11 是 300 張；同一份 notebook 兩套數字 | 決策五：Step 4／5 的證據不動，6.11 的說明寫明「整合介面用 300 張、Step 4 的示範是 50 張」 |
| `engine` 未建立就跑到 6.11 | `NameError` | 6.2 建 `engine`，6.11 在其後；`engine.search` 是 bound method，`engine` 不存在時該格直接報錯，不會安靜地退回 50 張 |
| 歸屬誠實 | 三支函式是 Cardo 寫的，整合是我做的 | A.1 只記「整合進 6.11、builder 化、測試」，A.3 由 Cardo 補 |
| v6 搬移後 6.4／6.5／6.6 看不到介面 | 評分者讀 6.4 只看到 `browse_by_filters` | 三節各加一行「分頁在 6.11.1」；6.11 的分頁表已列三頁與分數 |
| v6 搬移後編號漂移 | A.1-35 與 `TASKS.md` 寫「五格」、`6.4.3` | 步驟 9 一併修正為實際佈局（三節 7 格 + builder 在 6.11.1） |

## Out of scope

- 不改 `search_by_photo` 是否排除查詢圖（使用者 2026-12-07：暫時不更改）
- 不把 Step 3／4／5 的 `search()`（50 張）改成 300 張（決策五只改 6.11）
- 不採納 Cardo 對 Step 4／Step 5 的英文改寫（使用者 2026-12-07：不採用）
- 不修改 Cardo 的分支 `cardo/main_format`，也不替他 rebase
- 不搬動他的函式到 `src/`（v5 已否決 v4）

## 檔案清單

| 檔案 | 動作 |
| --- | --- |
| `src/gallery/ui.py` | ✅ 已加 `ExtraTab`、`extra_tabs` 參數、4 行迴圈（+13 行） |
| `tests/test_ui.py` | ✅ 已加 2 個測試 |
| `notebooks/gallery_dev.ipynb` | ✅ 已新增 6.4／6.5／6.6、改 6.11（7 頁 + `engine.search`）、A.1 補一列；⏳ 待辦：builder 搬到 6.11.1、介面格改 `6.11.2`、三節各加一行指引 |
| `.gitignore` | ✅ 已加 `data/uploads/` |
| `docs/TASKS.md` | ✅ 已補記；⏳ 待辦：把「五格」改成實際佈局 |
| A.1-35 | ⏳ 待辦：把「五格／`6.4.3`」改成實際佈局 |
| `submission/CIS341_Group06_Project_Gallery.ipynb` | 由 `tools/sync_submission.py` 產生，不手改 |

## 實作順序

1 → 2 →（測試綠）→ 3 → 4 →（重跑 6.11.1 看到 7 個分頁）→ 5 → 6 → 7 → 8

先讓 `ui.py` 與測試綠燈，再改 notebook；notebook 的輸出因此是最終版，不必重跑第二次。

## 待確認

1. **Cardo 的 rebase 時序尚未回覆**。他選了 A、300 張，但沒說何時 rebase。
   我們的實作不依賴他 rebase（在 `main` 上做），但他要在 12/10 前把自己的分支整理好，
   否則 12/13 前只剩我們這一版。
2. 本計劃尚未經使用者核准，未開始實作。
# Extra 4 Listings（只取 `browse_by_filters` 邏輯）— 設計與實作計劃

> 相關：[TASKS.md](../../TASKS.md)、[part-b-extras-plan.md](part-b-extras-plan.md)、
> PR #7（`92b5e1d`，分支 `cardoltChui/…`）

## 0. 背景

PR #7 這條分支做的是「把 `from gallery import …` 全部改寫成 notebook 內聯程式碼」，
`src/gallery/` 一個字都沒動。整條分支唯一有新邏輯的地方，是
`submission/…Gallery.ipynb` 的 index 33 裡那支 `browse_by_filters()`（31 行）。

這份計劃的範圍**只有那支函式的判定邏輯**：

| PR #7 裡的東西 | 取用？ | 原因 |
| --- | --- | --- |
| `browse_by_filters()` 的篩選與排序順序 | ✅ | 這是 Extra 4 的第三列（先篩選、再讓文字查詢排序） |
| 把模組改成 notebook 內聯 | ❌ | 內聯程式碼無法測試；且 `src/gallery/` 已有 93 個測試 |
| `!pip install -q open_clip_torch …` | ❌ | 本專案用 `pip install -e .`，notebook 不該自己裝套件 |
| `data/sample/sample/*.jpeg` 50 張 | ❌ | 與 `data/photos/` 完全重複，且 `.gitignore` 沒擋 |
| 另開 `gr.Blocks` 的獨立介面 | ❌ | 見下方 v2 |
| 英文標題與重新編號 | ❌ | 交付檔已有既有編號，重編會讓 A.1 的引用失效 |

## 問題陳述

`src/gallery/ui.py` 的 `build_interface()` 目前只建四個分頁（Text Search、Voice Search、
Albums、Duplicates）。**沒有任何入口可以依已存標籤或已存評級篩選相片**，
rubric 這三列因此全部落空：

| Rubric 列（requirements L333–335） | 分 | 現況 |
| --- | --- | --- |
| Filtering by saved tags in the interface | 2 | 沒有入口 |
| Sorting or filtering by saved quality ratings in the interface | 1 | 沒有入口 |
| Text search ranks the photos that pass a tag or quality filter, using saved answers | 2 | 沒有入口 |

`labels.py` 已經能讀答案（`tags()`、`quality()`、`quality_label()`、`photo_ids()`），
但目前只有 `ui.describe_labels()`（`src/gallery/ui.py:44`）拿它來組 caption，
沒有任何地方用它**過濾**。

## 設計演進紀錄

| 版本 | 方案 | 結果 |
| --- | --- | --- |
| v1 | 把 PR #7 的 `browse_by_filters()` 整段搬進 notebook 的新格 | ❌ 可預測的失敗：PR #7 的 `notebooks/` 版**沒有** `def browse_by_filters` 卻有 `filter_interface.launch()`（→ `NameError`），`submission/` 版**有** def 卻沒有 launch（→ 介面永不啟動）。同一支函式在兩份檔案各缺一半，證明是分別手改的；搬進來同樣無法測試 |
| v2 | 在 notebook 另開一格獨立的 `gr.Blocks` | ❌ requirements L315 寫「Use Gradio tabs as shown in Section 5」；且本 notebook 只允許一個 `launch()`（cell 17 已用 `HAS_EXTRAS_INDEX` 守住），第二個 `launch()` 會卡住後面的 cell |
| v3 | 新增 `src/gallery/listing.py` 純函式 ＋ `build_interface(..., photos=())` 開第五個分頁 | ⚠️ 可行，但 `photos` 與 `search` 分開注入，兩者可能來自不同索引 |
| v4 | 把「相片清單＋搜尋函式」綁成一個 `ListingSource` 物件注入 | ✅ 採用。用型別強制兩者同源，從結構上排除 v3 的錯配 |

## 目標行為

新增第五個分頁 **Browse & Filter**，四個控制項與一個結果牆：

| 控制項 | 值 | 預設 |
| --- | --- | --- |
| 標籤 | `全部` ＋ `labels` 快取裡實際出現的 tag key（10 個固定值之一） | `全部` |
| 最低評級 | `全部` / `1 以上` / `2 以上` / `3：清晰` | `全部` |
| 文字查詢（可留空） | 任意英文字串 | 空 |
| 顯示上限 | 1 … 相片總數 | 20 |

判定順序（rubric 第三列的原句是「ranks the photos that **pass** a filter」，所以先篩後排）：

1. 用已存答案過濾：`tag` ∈ `labels.tags(photo_id)`；`labels.quality(photo_id) >= min_quality`
2. 若 `query` 非空：`search(query, k=len(photos))` 取得**全集**排名，再只保留通過第 1 步的相片
3. 若 `query` 為空：維持 `scan_gallery()` 的順序（已按 `photo_id` 排序），不額外排序
4. 取前 `limit` 張

caption 沿用 `format_results()` 的三態（有標籤／`無標籤`／`未標註`），
有查詢時多一段 `similarity`：

| 情況 | caption |
| --- | --- |
| 有查詢 | `wikimedia-19003350 — similarity: 0.2814｜3：清晰｜plants、people` |
| 無查詢 | `wikimedia-19003350｜3：清晰｜plants、people` |

狀態列三種：

| 情況 | 文字 |
| --- | --- |
| 有結果、未截斷 | `顯示 12 張（共 300 張相符）` |
| 有結果、被 `limit` 截斷 | `顯示前 20 張（共 37 張相符，可調高顯示上限）` |
| 無結果 | `沒有相片符合目前的篩選條件，請放寬標籤或評級。` |

## 架構決策

### 1. 不在 `listing.py` 裡碰嵌入矩陣

用注入的 `search(query, k)` 取得全集排名，再按標籤／評級過濾。

理由是餘弦相似度**逐張獨立**：對全集排名後再過濾，與「先取出子集再排名」得到完全相同的順序。
所以介面層不需要 `matrix`、`tokenizer`、`DEVICE`，只需要一個 `SearchFn`。

- 拒絕的方案：把 `SearchEngine` 傳進 `ui.py` 自己算分數。那會讓 UI 層出現 numpy 與 CLIP 依賴，
  且 `build_interface()` 已經用注入（`albums`、`duplicates` 都是傳進來的）維持了「UI 不知道資料怎麼來」的邊界。

### 2. 讀 `labels.py`，不讀 PR #7 的 `get_photo_meta()`

`labels.py` 已有 mtime 快取、缺檔回空 dict 不報錯、`reset_cache()`。PR #7 那支
`get_photo_meta()` 是為內聯環境重寫的一份，沒有測試。

### 3. 標籤下拉用 key（`people`、`plants`），不是中文 label

`describe_labels()` 產生的 caption 就是 `plants、people`（`ui.py:44`）。
若下拉選單顯示「植物」而 caption 顯示 `plants`，同一個畫面上會出現兩套名稱。
`decider.TAG_DEFINITIONS` 的 label 是中文（`植物`），**只在說明文字裡用**。

### 4. 三個注入點，與 `labels.py` 的函式簽名同形

`tags_of`、`quality_of`、`lookup` 的預設值就是 `labels.tags`、`labels.quality`、`describe_labels`。
測試傳假的進去即可，不需要 monkeypatch 全域快取。

### 5. `ListingSource` 把「清單」與「搜尋」綁在一起

```python
@dataclass(frozen=True)
class ListingSource:
    photos: Sequence[Photo]
    search: SearchFn
```

`build_interface(..., listing: ListingSource | None = None)`；`if listing:` 才建分頁。
資料來源不一致（用 50 張的清單配 300 張的搜尋）在型別上就不可能發生。

## 介面設計

```python
# src/gallery/listing.py
DEFAULT_LIMIT = 20
ALL_OPTION = "全部"
QUALITY_CHOICES: tuple[tuple[str, int | None], ...] = (
    ("全部", None), ("1 以上", 1), ("2 以上", 2), ("3：清晰", 3),
)
NO_MATCH_MESSAGE = "沒有相片符合目前的篩選條件，請放寬標籤或評級。"

@dataclass(frozen=True)
class ListingSource:
    photos: Sequence[Photo]
    search: SearchFn

def available_tags(*, ids_of=labels.photo_ids, tags_of=labels.tags) -> list[str]:
    """回傳快取裡實際出現過的 tag key，排序後；無快取時回 []。"""

def filter_photos(photos, *, tag=None, min_quality=None,
                  tags_of=labels.tags, quality_of=labels.quality) -> list[Photo]:
    """依已存答案過濾，維持輸入順序。"""

def browse(source: ListingSource, *, tag=None, min_quality=None, query="",
           limit=DEFAULT_LIMIT, tags_of=..., quality_of=..., lookup=describe_labels
           ) -> tuple[list[tuple[str, str]], str]:
    """回傳 (gallery_items, status)，與 ui.format_results() 同形。

    ``limit`` 會夾在 ``1..len(source.photos)``；``source.photos`` 為空時直接回
    ``([], NO_MATCH_MESSAGE)``，不呼叫 ``search``。
    """
```

`ui.py` 的新增：

```python
def _caption(path: Path, score: float | None, lookup: LabelLookup) -> str: ...
def format_listing(pairs, *, lookup=describe_labels) -> list[tuple[str, str]]: ...
def build_interface(..., listing: ListingSource | None = None) -> gr.Blocks: ...
```

`_caption()` 是抽出來的共用字串產生器；`format_results()` 改為呼叫它，**輸出的字串逐字不變**
（既有 17 個 `FormatResultsTests` 是這件事的驗證）。

## 實作步驟

| # | 動作 | 獨立驗證方式 |
| --- | --- | --- |
| 1 | `ui.py` 抽出 `_caption()`，`format_results()` 改用它 | `pytest tests/test_ui.py -q` 全綠且不動任何斷言 |
| 2 | `ui.py` 新增 `format_listing()`（`score=None` 時不出現 `similarity`） | 新增 2 個測試 |
| 3 | 建 `src/gallery/listing.py`：`QUALITY_CHOICES`、`ListingSource`、`available_tags()`、`filter_photos()`、`browse()` | `tests/test_listing.py` 6 個測試 |
| 4 | `ui.py` 的 `build_interface()` 加 `listing` 參數與第五個分頁；`gr.Slider` 上限取 `len(listing.photos)`；按鈕用 `btn.click`、查詢框用 `submit`、兩個下拉用 `change`，全部指向同一個回呼 | 用假資料 `build_interface(...)` 建得起來，且 `.blocks` 內出現該 Tab 標題 |
| 5 | notebook 新增 `### 6.12` markdown ＋ 一格 code：標籤篩選、品質門檻、篩選後文字排序、空結果 | 實跑輸出寫在 cell 裡 |
| 6 | cell 49（6.11）的 `build_interface` 呼叫加 `listing=ListingSource(reloaded_engine.photos, search_extra)` | 重跑該格，介面出現五個分頁 |
| 7 | `docs/TASKS.md` 的 E-1b 缺口表回寫；附錄 A.1 補一列揭露 | 對照 `git diff` |

## 驗證

**自動**

| 檢查 | 指令 | 期望 |
| --- | --- | --- |
| 測試 | `pytest -q` | 93 → 101 passed |
| 風格 | `ruff check src/gallery tests` | 只有既有 `embed.py:67` E501 |
| notebook 風格 | `ruff check notebooks/gallery_dev.ipynb` | 不新增（現 26 筆全既有） |
| 相依 | `python -m pip check` | No broken requirements |

**手動（真實快取，非 mock）**

| 案例 | 操作 | 期望 |
| --- | --- | --- |
| 標籤過濾 | tag=`plants`，評級=全部，query 空 | 出現 124 張中的前 20 張，caption 全部含 `plants` |
| 品質門檻 | tag=`plants`，評級=`2 以上` | 張數由 124 降為實測值（3 分 + 2 分的 plants 相片），且 caption 只出現 `3：清晰` 或 `2：…` |
| 先篩後排 | tag=`plants`，評級=`2 以上`，query=`a red flower` | 結果全部落在 plants∩≥2 內，且 similarity 由高至低 |
| 空結果 | tag=`food_drink`（15 張）＋評級=`1 以上` 且取一個不存在的交集，或直接傳 `limit=0` 以外的極端組合 | 顯示 `NO_MATCH_MESSAGE`，不是空白牆 |
| 無快取 | 暫時改名 `artifacts/decider_results.json` | 標籤下拉只有 `全部`；不拋例外 |
| 與直接呼叫一致 | 本分頁不設篩選、同一 query，與 6.2 的 `search_extra()` 直接呼叫相比 | 前 5 名與分數完全相同（不是與 Text Search 分頁比：那個分頁綁的是 50 張索引，見風險 1、2） |

## 風險與注意事項

| 風險 | 說明 | 緩解 |
| --- | --- | --- |
| `search` 與 `photos` 不同源 | notebook 目前的 `search`（cell 12）綁的是 50 張的 `artifacts/index`，而 6.2 建的是 300 張的 `index_300`。若把 300 張的清單配 50 張的搜尋，250 張額外相片會被誤判成「不符合篩選」 | v4 的 `ListingSource` 讓兩者只能一起傳；notebook 明寫用 `search_extra` ＋ `reloaded_engine.photos` |
| 6.11 的分頁覆蓋範圍不一致 | 沿用既有行為：Text Search 與 Voice 分頁搜 50 張，Albums 與本分頁看 300 張。**這是既有狀況，不在本次修改範圍** | 在 6.12 的說明文字寫明各分頁的相片數，避免被當成 bug 或誤導 |
| 快取 300 張全有評級，但品質分佈極偏 | 實測 `quality`：3 分 266 張、2 分 33 張、1 分 1 張。所以「3：清晰」幾乎等於不篩，單看畫面看不出作用 | 6.12 的示範格必須**印出各組合的張數表**（例如標籤 `plants` 124 張中，3 分 / 2 分各幾張），用數字證明篩選真的生效，而不是只放一張「看起來差不多」的圖 |
| 標籤分佈同樣偏斜 | `plants` 124、`structures` 112、`text_symbols` 95，而 `food_drink` 只有 15、`animals` 27 | 示範挑「大標籤 ∩ 低評級」這種小交集，畫面才有明顯差異 |
| Gradio 版本的 `Dropdown` 參數差異 | 目前 gradio 5.50.0；`choices` 傳 `list[str]` 即可，不需要 tuple | 只用已在本專案其它分頁出現過的元件與參數 |
| 動到 `format_results` 會破壞 17 個測試 | 字串一旦改動，A.1 與截圖全部要重做 | 只抽函式、不改格式字串；測試先跑再改 |
| 歸屬誠實 | Extra 4 原分派給組員 3 | 若由組長代做，A.1 記在組長名下並寫明「agent 代為實作、我驗證」；A.3 不得記成 Cardo 做的 |

## 檔案清單

| 檔案 | 動作 |
| --- | --- |
| `src/gallery/listing.py` | 新增（約 120 行） |
| `src/gallery/ui.py` | 新增 `_caption()`、`format_listing()`、`listing` 參數與第五個分頁 |
| `tests/test_listing.py` | 新增 6 個測試 |
| `tests/test_ui.py` | +2（`FormatListingTests`） |
| `notebooks/gallery_dev.ipynb` | 新增 6.12（1 md + 1 code）；cell 49 加 `listing=` |
| `docs/TASKS.md` | E-1b 缺口表回寫（21.0 → 26.0） |
| `submission/CIS341_Group06_Project_Gallery.ipynb` | `python tools/sync_submission.py` 產生，不手改 |

## 不在範圍

- 不 merge PR #7，也不 rebase 它
- 不改 `format_results()` 的輸出格式（Step 4 的截圖與 A.1 已引用）
- 不做標籤多選、不做「依評級排序」下拉（rubric 那 1 分只要「篩選或排序」其一）
- 不做分頁內的獨立放大預覽面板（那是 Step 4 的 0.5 分缺口，另案）
- 不處理 6.11 各分頁相片數不一致的既有問題

## 實作順序

1 → 2 → 3 → 4 →（測試全綠）→ 6 → 5 → 7

先完成純函式與 UI 掛載並讓測試綠燈，再回到 notebook 寫示範格，
最後才補揭露與同步；這樣 notebook 的輸出是最終版，不需要重跑第二次。

## 待確認

這個 Extra 在分工裡屬於組員 3。要由我（組長）代做，或只把這份計劃交給他實作？
兩種走法的揭露寫法不同，先確定再動工。
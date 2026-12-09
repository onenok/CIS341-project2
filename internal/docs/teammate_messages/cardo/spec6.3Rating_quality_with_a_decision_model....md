**完全不需要這麼多。**  
你 Notebook 的 6.3 之所以這麼長，一是因為它把 **Tagging (5%)** 和 **Rating Quality (5%)** 混在一起寫，二是塞了大量開發期的防呆、重複驗證和外部工具邏輯。  
如果單看 Spec 中 **Rating quality with a decision model (5%)** 的實際要求，核心代碼只需要 **4 個極短的區塊**（總共約 30–50 行就能搞定）：

### **1\. 呼叫 API 與儲存結果（約 5–10 行）**

* **Spec 要求**：對每張相片問 1 題 3 選 1 的 choice 問題，存下原始回答與評級（無可用答案時標 Unrated），重跑時重用快取。  
* **實際所需**：因為 Spec 允許把 Tagging 和 Rating 放在**同一個 API 請求**裡，你只需要在原本送給 Decider 的 questions 字典中多加 1 個 quality 題目，解析時多讀一個欄位存進 JSON 快取即可。

### **2\. 在搜尋結果與預覽顯示評級（約 2–5 行）**

* **Spec 要求**：在一般搜尋結果和放大預覽的 caption 旁邊顯示評級。  
* **實際所需**：直接在原本產生 caption 的函式裡補上 rating \= ratings.get(photo\_id, "Unrated") 並拼進字串就結束了，**不需要**像 6.3.6 那樣重新建立一次 SearchEngine 來驗證。

### **3\. 展示最高與最低分相片（約 10–15 行）**

* **Spec 要求**：印出拿最高分（3）與最低分（1）的相片。  
* **實際所需**：直接從 JSON 快取篩出幾張 score \== 3 和 score \== 1 的 Photo ID，用迴圈 display(Image(...)) 印出來即可。

### **4\. 討論與模型評分不同的例子（0–5 行）**

* **Spec 要求**：討論幾個你會給不同評分的例子（例如主體清晰但背景模糊被扣分）。  
* **實際所需**：這部分主要是 **Markdown 文字分析**。Spec 根本沒要求寫 gallery.quality\_review 逐張建 CSV、也沒要求畫 14 張圖的 matplotlib 網格或存檔（6.3.7 整格幾乎都是多餘的）；直接挑 2–3 張有爭議的 ID 印出原圖，下面用文字說明原因就完全符合滿分標準。

將原本 10 個冗長的 Cell 精簡為 **5 個 Cell**，合併重複的 CSV 驗證、移除多層布林開關與重複載入的 SearchEngine，同時完整涵蓋 **Tagging (5%)** 與 **Rating Quality (5%)** 的所有 Spec 要求。

### **Cell 6.3.1：設定 API Key、合併提問並執行快取批次處理**

將 Tagging（是非題）與 Quality Rating（3 選 1）合併在同一次請求中，透過快取避免重跑扣費，最後只印出一行統計。

Python

```

import os, json
from pathlib import Path
from IPython.display import display, Image as IPyImage
import pandas as pd

# 1. 取得 API Key（Colab 優先，否則讀環境變數）
try:
    from google.colab import userdata
    API_KEY = userdata.get("OPENROUTER_API_KEY")
except Exception:
    API_KEY = os.environ.get("OPENROUTER_API_KEY", "")

# 2. 固定標籤與畫質評分定義（請填入你最終定案的標籤問題）
QUESTIONS = {
    "outdoor": "Is this photo taken outdoors? (yes/no)",
    "people":  "Are there any people visible? (yes/no)",
    "animal":  "Is there an animal in the photo? (yes/no)",
    "quality": "Rate the image quality: 1 (Poor/Blurry), 2 (Average), 3 (Sharp/Well-lit). Reply 1, 2, or 3."
}

# 3. 讀取或建立快取（假設 photo_paths 為 6.2 已掃描好的 {photo_id: path} 字典）
CACHE_PATH = Path("artifacts/decider_cache.json")
cache = json.loads(CACHE_PATH.read_text(encoding="utf-8")) if CACHE_PATH.exists() else {}

new_calls = 0
for pid, path in photo_paths.items():
    if pid in cache:
        continue
    # 呼叫你現有的 API 函式，回傳如 {"tags": [...], "quality_raw": "3", "rating": 3}
    # 若無法解析評分則標記為 "Unrated"
    cache[pid] = call_decider_api(path, QUESTIONS, api_key=API_KEY)
    new_calls += 1

CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
CACHE_PATH.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"完成：共 {len(cache)} 張（本次新增 API 呼叫：{new_calls}，使用快取：{len(cache) - new_calls}）")

```

### **Cell 6.3.2：50 張人工標記與模型一致率比較**

直接讀取已填好的人工標記檔 manual\_labels\_50.csv，計算各標籤一致率並列出分歧案例。

Python

```

manual_df = pd.read_csv("manual_labels_50.csv")
tag_cols = [c for c in QUESTIONS if c != "quality"]

rows, disagreements = [], []
for tag in tag_cols:
    matches = 0
    for _, r in manual_df.iterrows():
        pid = str(r["photo_id"])
        human = str(r[tag]).strip().lower() == "y"
        model = tag in cache.get(pid, {}).get("tags", [])
        if human == model:
            matches += 1
        else:
            disagreements.append({"photo_id": pid, "tag": tag, "human": human, "model": model})
    rows.append({"tag": tag, "agreement": f"{matches}/{len(manual_df)} ({matches/len(manual_df):.1%})"})

display(pd.DataFrame(rows))
display(pd.DataFrame(disagreements).head(10))

```

**Markdown 補充（1–2 段即可）**：簡述 2–3 個分歧原因（例如背景遠處的小人像、室內窗外景被誤判為戶外等邊界案例）。

### **Cell 6.3.3：展示多標籤、無標籤與最高／最低畫質相片**

將原本 6.3.5 與 6.3.6b 合併，用同一個小函式一次展示 Spec 要求的四類範例。

Python

```

def show_examples(title, pids, limit=4):
    print(f"\n=== {title} (共 {len(pids)} 張，顯示前 {min(limit, len(pids))} 張) ===")
    for pid in pids[:limit]:
        info = cache[pid]
        tags_str = ", ".join(info.get("tags", [])) or "No tags"
        print(f"{pid} | Tags: {tags_str} | Rating: {info.get('rating', 'Unrated')}")
        display(IPyImage(filename=str(photo_paths[pid]), width=220))

multi_tag = [pid for pid, v in cache.items() if len(v.get("tags", [])) >= 2]
no_tag    = [pid for pid, v in cache.items() if len(v.get("tags", [])) == 0]
top_rated = [pid for pid, v in cache.items() if v.get("rating") == 3]
low_rated = [pid for pid, v in cache.items() if v.get("rating") == 1]

show_examples("Multi-tag 相片", multi_tag)
show_examples("No-tag 相片", no_tag)
show_examples("最高畫質 (Rating = 3)", top_rated)
show_examples("最低畫質 (Rating = 1)", low_rated)

```

### **Cell 6.3.4：搜尋結果與預覽附加評級**

直接重用 6.2 已載入的搜尋引擎（例如 search\_engine），示範如何在 caption 旁加上評級；這段 format\_caption 函式也可以直接給 Gradio 介面共用。

Python

```

def format_caption(pid, score=None):
    rating = cache.get(pid, {}).get("rating", "Unrated")
    rating_str = f"Quality: {rating}/3" if rating != "Unrated" else "Quality: Unrated"
    score_str = f" | Sim: {score:.3f}" if score is not None else ""
    return f"{pid} | {rating_str}{score_str}"

# 示範一次查詢並顯示附帶評級的結果
results = search_engine.search("a dark room", top_k=3)
for pid, score in results:
    print(format_caption(pid, score))
    display(IPyImage(filename=str(photo_paths[pid]), width=220))

```

### **Cell 6.3.5：畫質評分分歧案例展示**

挑選 2–3 張你認為模型評分不合理（例如淺景深被誤判為模糊、暗調風格被扣分）的相片印出，下方用 Markdown 討論即可。

Python

```

disputed_ids = ["photo_012", "photo_087", "photo_204"]  # 換成你挑出的 2-3 張 ID

for pid in disputed_ids:
    info = cache.get(pid, {})
    print(f"{pid} | Model Rating: {info.get('rating', 'Unrated')} (Raw: {info.get('quality_raw')})")
    display(IPyImage(filename=str(photo_paths[pid]), width=260))

```

**Markdown 討論**：逐張用 1–2 句說明「模型給分 vs. 你的給分」以及原因（例如：photo\_012 主體清晰、構圖良好，但因背景散景模糊被模型評為 1 分，我會給 3 分）。


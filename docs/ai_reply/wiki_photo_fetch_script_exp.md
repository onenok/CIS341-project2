2026-12-03 15:51 (HKT)

用 Wikimedia Commons 的 Action API (`action=query`) 可以直接拿到圖片原檔 URL、檔案頁面、作者、授權條款（如 CC BY-SA / CC0）與 SHA-1 去重雜湊。下面提供一套可直接跑的 Python 腳本，透過 `sha1` 與檔名雙重去重，並把完整 metadata 寫入 JSON 方便做智能圖片庫樣本。

### 執行環境與準備

* **終端機**：建議在 PowerShell 7 執行（若在 WSL 跑也一樣支援）。
* **依賴套件**：只需 `requests`（`pip install requests`）。
* **合規重點**：Wikimedia API 要求自訂有意義的 `User-Agent`（含聯絡方式或專案名稱），否則容易被限流或擋掉；同時加上小延遲避免打爆伺服器。

### 批量抓取與去重腳本 (`fetch_wikimedia_samples.py`)

```python
import hashlib
import json
import re
import time
from pathlib import Path
import requests

API_URL = "https://commons.wikimedia.org/w/api.php"
OUTPUT_DIR = Path("./wikimedia_dataset")
HEADERS = {
    "User-Agent": "SmartImageGallerySampleBot/1.0 (contact@example.com)"
}
ALLOWED_EXT = {"jpg", "jpeg", "png", "webp"}


def cleanHtml(raw: str | None) -> str:
    if not raw:
        return ""
    return re.sub(r"<[^>]+>", "", raw).strip()


def fetchCandidates(query: str, limit: int = 30) -> list[dict]:
    params = {
        "action": "query",
        "format": "json",
        "generator": "search",
        "gsrsearch": f"filetype:bitmap {query}",
        "gsrnamespace": 6,  # File: namespace
        "gsrlimit": min(limit, 50),
        "prop": "imageinfo",
        "iiprop": "url|size|mime|sha1|extmetadata|descriptionurl",
        "iiurlwidth": 1280,
    }
    resp = requests.get(API_URL, params=params, headers=HEADERS, timeout=20)
    resp.raise_for_status()
    data = resp.json()
    pages = data.get("query", {}).get("pages", {})
    return list(pages.values())


def downloadUniqueImages(
    queries: list[str],
    targetPerQuery: int = 10,
    minWidth: int = 640,
) -> list[dict]:
    imagesDir = OUTPUT_DIR / "images"
    imagesDir.mkdir(parents=True, exist_ok=True)

    seenSha1: set[str] = set()
    seenTitles: set[str] = set()
    records: list[dict] = []

    for query in queries:
        collectedForQuery = 0
        candidates = fetchCandidates(query, limit=targetPerQuery * 3)

        for page in candidates:
            if collectedForQuery >= targetPerQuery:
                break

            title = page.get("title", "")
            if title in seenTitles:
                continue

            infoList = page.get("imageinfo", [])
            if not infoList:
                continue

            info = infoList[0]
            sha1 = info.get("sha1", "")
            width = info.get("width", 0)
            height = info.get("height", 0)
            origUrl = info.get("url", "")

            if not sha1 or sha1 in seenSha1 or width < minWidth:
                continue

            ext = origUrl.split(".")[-1].split("?")[0].lower()
            if ext not in ALLOWED_EXT:
                continue

            extMeta = info.get("extmetadata", {})
            licenseShort = cleanHtml(extMeta.get("LicenseShortName", {}).get("value"))
            licenseUrl = cleanHtml(extMeta.get("LicenseUrl", {}).get("value"))
            artist = cleanHtml(extMeta.get("Artist", {}).get("value"))

            # 確保至少有明確的授權與來源資訊
            if not licenseShort or not origUrl:
                continue

            try:
                imgResp = requests.get(origUrl, headers=HEADERS, timeout=30)
                imgResp.raise_for_status()
                content = imgResp.content
                actualSha1 = hashlib.sha1(content).hexdigest()

                if actualSha1 in seenSha1:
                    continue

                filename = f"{actualSha1[:12]}.{ext}"
                filePath = imagesDir / filename
                filePath.write_bytes(content)

                seenTitles.add(title)
                seenSha1.add(sha1)
                seenSha1.add(actualSha1)
                collectedForQuery += 1

                records.append({
                    "id": actualSha1[:12],
                    "query": query,
                    "title": title,
                    "localPath": str(filePath.as_posix()),
                    "originalUrl": origUrl,
                    "descriptionUrl": info.get("descriptionurl", ""),
                    "mime": info.get("mime", ""),
                    "width": width,
                    "height": height,
                    "sha1": actualSha1,
                    "artist": artist or "Unknown",
                    "license": licenseShort,
                    "licenseUrl": licenseUrl,
                })
                print(f"[OK] {query} -> {filename} ({licenseShort})")
                time.sleep(0.4)
            except requests.RequestException as exc:
                print(f"[SKIP] 下載失敗 {title}: {exc}")

    manifestPath = OUTPUT_DIR / "metadata.json"
    manifestPath.write_text(
        json.dumps(records, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"完成，共儲存 {len(records)} 張不重複圖片，清單位於 {manifestPath}")
    return records


if __name__ == "__main__":
    sampleQueries = [
        "modern architecture facade",
        "tokyo street night",
        "tropical fruit market",
        "vintage mechanical watch",
    ]
    downloadUniqueImages(sampleQueries, targetPerQuery=8, minWidth=800)

```

### 運作重點與延伸建議

* **雙層去重機制**：先用 Wikimedia 回傳的 `sha1` 與檔案標題過濾，下載後再對實際位元組算一次 `sha1`，避免不同檔名但內容相同的圖片混入樣本庫。
* **可追溯 Metadata**：每張圖在 `metadata.json` 都保留 `originalUrl`、`descriptionUrl`、`artist`、`license` 與 `licenseUrl`，方便未來做版權篩選（例如只留 `CC0` 或 `CC BY`）或前端顯示來源。
* **智能圖片庫整合**：若要做語意搜尋或自動標籤，可以直接讀取 `metadata.json` 的 `localPath` 餵給 CLIP、SigLIP 或多模態 embedding 模型建立向量索引。

你希望先針對哪些類別或授權類型（例如只要 CC0 / CC BY）抓取，還是需要加上圖片向量化與自動標籤的銜接腳本？
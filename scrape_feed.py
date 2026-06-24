"""
scrape_feed.py

Paginates r/anime feeds (top/hot/new) to collect more raw posts.
Saves each feed as data/anime_{feed}_full.json in the same structure
as the original files so build_dataset.py can read them unchanged.

Reddit caps at 100 per request; this fetches up to MAX_PAGES pages
per feed using the 'after' token, giving up to 500 posts per feed.
"""

import json
import time
import requests

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9",
}

FEEDS = [
    ("top",  {"t": "year"}),
    ("hot",  {}),
    ("new",  {}),
]

MAX_PAGES = 5          # 5 pages x 100 = up to 500 posts per feed
PAGE_LIMIT = 100
SLEEP_SEC  = 1.5       # stay well under 60 req/min


def fetch_page(feed: str, extra_params: dict, after: str | None) -> dict | None:
    url = f"https://www.reddit.com/r/anime/{feed}.json"
    params = {"limit": PAGE_LIMIT, "raw_json": 1, **extra_params}
    if after:
        params["after"] = after
    try:
        resp = requests.get(url, headers=HEADERS, params=params, timeout=15)
        if resp.status_code == 200:
            return resp.json()
        print(f"  HTTP {resp.status_code} on {feed} page")
        return None
    except Exception as e:
        print(f"  Error: {e}")
        return None


def scrape_feed(feed: str, extra_params: dict) -> list[dict]:
    all_children = []
    seen_ids = set()
    after = None

    for page in range(1, MAX_PAGES + 1):
        print(f"  [{feed}] page {page}/{MAX_PAGES}...", end=" ")
        data = fetch_page(feed, extra_params, after)
        if data is None:
            break

        children = data["data"]["children"]
        if not children:
            print("empty, stopping.")
            break

        new = [c for c in children if c["data"]["id"] not in seen_ids]
        for c in new:
            seen_ids.add(c["data"]["id"])
        all_children.extend(new)

        after = data["data"].get("after")
        print(f"{len(new)} posts (total {len(all_children)})")

        if not after:
            print(f"  [{feed}] no more pages.")
            break
        time.sleep(SLEEP_SEC)

    return all_children


def main():
    for feed, extra_params in FEEDS:
        print(f"\nScraping {feed}...")
        children = scrape_feed(feed, extra_params)

        # Wrap in the same Reddit API envelope as the originals
        output = {
            "kind": "Listing",
            "data": {
                "children": children,
                "after": None,
                "before": None,
            }
        }

        out_path = f"data/anime_{feed}_full.json"
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(output, f, ensure_ascii=False, indent=2)

        print(f"  Saved {len(children)} posts to {out_path}")

    print("\nDone. Now run build_dataset.py to rebuild dataset.csv.")


if __name__ == "__main__":
    main()

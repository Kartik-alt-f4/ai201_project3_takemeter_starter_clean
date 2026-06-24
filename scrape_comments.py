"""
scrape_comments.py

For each Discussion-flair post in the raw JSON files, fetches the full
comment thread via https://www.reddit.com/comments/{post_id}.json and
extracts top-level comments.

What we get per request:
  - The post itself        → suggested_label: discussion
  - Top-level comments     → suggested_label: opinion

Appends results to dataset.csv (skips IDs already present).
Rate limit: 1 request/sec to stay well under Reddit's 60 req/min cap.
"""

import json
import time
import requests
import pandas as pd

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "application/json, text/javascript, */*; q=0.01",
    "Accept-Language": "en-US,en;q=0.9",
}
MIN_COMMENT_LEN = 40   # skip one-liners
MAX_COMMENTS_PER_POST = 12
OUTPUT_CSV = "dataset.csv"

DISCUSSION_FLAIRS = {"discussion", "misc.", "writing club"}
BOT_AUTHORS = {"autolovepon", "automoderator", "animescheduler"}


def clean_text(title: str, body: str) -> str:
    body = (body or "").strip()
    if body in ("[removed]", "[deleted]", "nan", ""):
        text = title
    else:
        text = title + ". " + body
    return " ".join(text.split())[:500]


def get_discussion_post_ids() -> list[dict]:
    """Pull Discussion-flair post IDs and titles from the raw JSON files."""
    files = [
        "data/anime_hot.json",
        "data/anime_new.json",
        "data/anime_rising.json",
        "data/anime_top.json",
    ]
    seen = set()
    posts = []
    for path in files:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        for child in data["data"]["children"]:
            p = child["data"]
            flair = (p.get("link_flair_text") or "").lower().strip()
            if flair not in DISCUSSION_FLAIRS:
                continue
            pid = p.get("id", "")
            if pid in seen:
                continue
            seen.add(pid)
            posts.append({
                "id":    pid,
                "title": p.get("title", ""),
                "body":  p.get("selftext", ""),
                "flair": flair,
            })
    print(f"Found {len(posts)} Discussion-flair posts to fetch comments for.")
    return posts


def fetch_thread(post_id: str) -> dict | None:
    url = f"https://www.reddit.com/comments/{post_id}.json"
    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        if resp.status_code == 200:
            return resp.json()
        print(f"  HTTP {resp.status_code} for {post_id}")
        return None
    except Exception as e:
        print(f"  Error fetching {post_id}: {e}")
        return None


def extract_comments(thread_json: list) -> list[dict]:
    """Extract top-level comments from the second element of the thread JSON."""
    comments = []
    try:
        comment_listing = thread_json[1]["data"]["children"]
    except (IndexError, KeyError):
        return comments

    for child in comment_listing:
        if child.get("kind") != "t1":
            continue
        c = child["data"]
        author = (c.get("author") or "").lower()
        if author in BOT_AUTHORS:
            continue
        body = (c.get("body") or "").strip()
        if body in ("[removed]", "[deleted]", ""):
            continue
        if len(body) < MIN_COMMENT_LEN:
            continue
        comments.append({
            "id":              c.get("id", ""),
            "text":            " ".join(body.split())[:500],
            "label":           "",
            "suggested_label": "opinion",
            "notes":           "scraped_comment",
            "source":          "comment_scraper",
        })
        if len(comments) >= MAX_COMMENTS_PER_POST:
            break

    return comments


def main():
    # Load existing dataset to avoid duplicate IDs
    try:
        existing = pd.read_csv(OUTPUT_CSV)
        existing_ids = set(existing["id"].astype(str))
        print(f"Existing dataset: {len(existing)} rows, {len(existing_ids)} unique IDs.")
    except FileNotFoundError:
        existing = pd.DataFrame()
        existing_ids = set()
        print("No existing dataset.csv found — will create one.")

    posts = get_discussion_post_ids()
    new_rows = []

    for i, post in enumerate(posts):
        pid = post["id"]
        title_safe = post['title'][:60].encode('ascii', errors='replace').decode('ascii')
        print(f"\n[{i+1}/{len(posts)}] Fetching thread {pid}: {title_safe}")

        thread = fetch_thread(pid)
        if thread is None:
            continue

        # Add the post itself as a discussion row (if not already in dataset)
        if pid not in existing_ids:
            post_text = clean_text(post["title"], post["body"])
            if len(post_text) >= 30:
                new_rows.append({
                    "id":              pid,
                    "text":            post_text,
                    "label":           "",
                    "suggested_label": "discussion",
                    "notes":           "scraped_post",
                    "source":          "comment_scraper",
                })
                existing_ids.add(pid)

        # Add top-level comments as opinion rows
        comments = extract_comments(thread)
        added = 0
        for c in comments:
            if c["id"] not in existing_ids:
                new_rows.append(c)
                existing_ids.add(c["id"])
                added += 1

        print(f"  Post: {'added' if pid not in existing_ids else 'skipped (duplicate)'}  |  Comments added: {added}")
        time.sleep(1)

    if not new_rows:
        print("\nNo new rows to add.")
        return

    new_df = pd.DataFrame(new_rows)
    combined = pd.concat([existing, new_df], ignore_index=True)
    combined = combined.drop_duplicates(subset="id").reset_index(drop=True)
    combined.to_csv(OUTPUT_CSV, index=False, encoding="utf-8")

    print(f"\n{'='*50}")
    print(f"Added {len(new_rows)} new rows.")
    print(f"Total in dataset.csv: {len(combined)}")
    print(f"\nSuggested label distribution:")
    print(combined["suggested_label"].value_counts().to_string())

    gap = max(0, 210 - len(combined))
    if gap > 0:
        print(f"\nSTILL NEED ~{gap} more rows. Run again with more post IDs or scrape /new.")
    else:
        print(f"\nREADY: {len(combined)} rows. Open dataset.csv, review suggested_label, fill label column.")


if __name__ == "__main__":
    main()

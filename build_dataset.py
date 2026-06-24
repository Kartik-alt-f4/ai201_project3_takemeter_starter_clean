"""
build_dataset.py

Cleans and merges all available r/anime posts into dataset.csv.

Label taxonomy (seeking / opinion / discussion):
  seeking    -- asking for recommendations, help finding something, ID requests
  opinion    -- sharing a take, reaction, or verdict without inviting debate
  discussion -- proposing a topic for community debate or analysis

Sources (in priority order):
  1. data/r_anime_manual_dataset.csv  (225 posts, new version)
  2. data/anime_{feed}_full.json      (paginated scrape, if present)
  3. data/anime_{feed}.json           (original 100-post files, fallback)

Exclusion rules (applied to both sources):
  - Author is AutoLovepon or AutoModerator
  - Title matches episode discussion pattern (episode N discussion)
  - Title is news/announcement (trailer, visual, streaming, netflix...)
  - No usable body text AND title under 30 chars
  - Combined text under 30 characters after cleaning
"""

import json
import os
import re
import pandas as pd

BOT_AUTHORS = {"autolovepon", "automoderator"}

SEEKING_TITLE_KEYWORDS = (
    "recommend", "looking for", "suggest", "what should",
    "help", "find", "where to watch", "what to watch",
    "anyone know", "need help", "what anime", "how to watch",
    "is there an anime", "any anime", "pls help", "please help",
    "searching for", "can't find", "cannot find",
)

DISCUSSION_TITLE_KEYWORDS = (
    " vs ", " versus ", "who would", "what do you think",
    "anyone else", "unpopular opinion", "hot take",
    "thoughts on", "how do you feel", "do you think",
    "debate", "change my mind", "controversial", "overrated",
    "underrated", "why does", "why is",
)

NEWS_TITLE_KEYWORDS = (
    "trailer", "teaser", "visual", "season 2 new", "announces",
    "streaming", "netflix", "crunchyroll", "simulcast", "adaptation",
    "manga gets", "anime gets", "premiere", "release date",
)

EPISODE_DISCUSSION_RE = re.compile(
    r"episode\s+\d+\s+(discussion|review)|"
    r"\|\s*episode\s+\d+|"
    r"ep\.?\s*\d+\s+discussion",
    re.IGNORECASE,
)

SEEKING_CAP = 75


def clean_text(title: str, body: str) -> str:
    body = (body or "").strip()
    if body in ("[removed]", "[deleted]", "nan", ""):
        text = title
    else:
        text = title + ". " + body
    # strip HTML entities and excess whitespace
    text = re.sub(r"&amp;", "&", text)
    text = re.sub(r"&[a-z]+;", " ", text)
    text = re.sub(r"http\S+", "", text)
    return " ".join(text.split())[:500]


def guess_label(title: str, body: str) -> str:
    t = (title + " " + body).lower()
    if any(k in t for k in SEEKING_TITLE_KEYWORDS):
        return "seeking"
    if any(k in t for k in DISCUSSION_TITLE_KEYWORDS):
        return "discussion"
    return "opinion"


def is_dead_end(title: str, body: str, author: str) -> bool:
    if author.lower() in BOT_AUTHORS:
        return True
    if EPISODE_DISCUSSION_RE.search(title):
        return True
    title_lower = title.lower()
    if any(k in title_lower for k in NEWS_TITLE_KEYWORDS):
        body_stripped = (body or "").strip()
        if not body_stripped or body_stripped in ("[removed]", "[deleted]", "nan"):
            return True  # news post with no body = link only
    combined = (title + (body or "")).strip()
    if len(combined) < 30:
        return True
    return False


# ── Manual dataset ────────────────────────────────────────────────────────────

def load_manual_dataset() -> pd.DataFrame:
    df = pd.read_csv("data/r_anime_manual_dataset.csv")

    if "dead_end_flags" in df.columns:
        df = df[df["dead_end_flags"].isna() | (df["dead_end_flags"] == "")]

    rows = []
    for _, row in df.iterrows():
        title  = str(row.get("title", "") or "")
        body   = str(row.get("selftext", "") or "")
        author = str(row.get("author", "") or "")
        pid    = str(row.get("id", "") or "")

        if is_dead_end(title, body, author):
            continue

        text = clean_text(title, body)
        if len(text) < 30:
            continue

        rows.append({
            "id":              pid,
            "text":            text,
            "label":           "",
            "suggested_label": guess_label(title, body),
            "notes":           "",
            "source":          "manual_dataset",
        })

    result = pd.DataFrame(rows)
    print(f"Manual dataset: {len(result)} usable posts (from {len(df)} after dead-end filter)")
    print("  " + result["suggested_label"].value_counts().to_string().replace("\n", "\n  "))
    return result


# ── JSON feed files ───────────────────────────────────────────────────────────

FLAIR_TO_SUGGESTED = {
    "what to watch?": "seeking",
    "help":           "seeking",
    "discussion":     "discussion",
    "misc.":          "discussion",
    "writing club":   "discussion",
}

EXCLUDE_FLAIRS = {
    "fanart", "video", "clip", "art", "cosplay", "merch", "music",
    "promotion", "official media", "news", "episode", "rewatch",
    "daily", "weekly",
}


def load_json_files() -> pd.DataFrame:
    candidates = [
        ("data/anime_top_full.json",    "data/anime_top.json"),
        ("data/anime_hot_full.json",    "data/anime_hot.json"),
        ("data/anime_new_full.json",    "data/anime_new.json"),
        ("data/anime_rising_full.json", "data/anime_rising.json"),
    ]
    files = [full if os.path.exists(full) else fallback for full, fallback in candidates]
    active = [f for f in files if os.path.exists(f)]
    print(f"JSON sources: {active}")

    rows = []
    for path in active:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        for child in data["data"]["children"]:
            p      = child["data"]
            title  = str(p.get("title", "") or "")
            body   = str(p.get("selftext", "") or "")
            author = str(p.get("author", "") or "")
            flair  = (p.get("link_flair_text") or "").lower().strip()
            pid    = str(p.get("id", "") or "")

            if flair in EXCLUDE_FLAIRS:
                continue
            if is_dead_end(title, body, author):
                continue

            text = clean_text(title, body)
            if len(text) < 30:
                continue

            suggested = FLAIR_TO_SUGGESTED.get(flair) or guess_label(title, body)
            rows.append({
                "id":              pid,
                "text":            text,
                "label":           "",
                "suggested_label": suggested,
                "notes":           "",
                "source":          "json_" + os.path.basename(path).replace(".json", ""),
            })

    result = pd.DataFrame(rows)
    print(f"JSON files: {len(result)} usable posts after filtering")
    if not result.empty:
        print("  " + result["suggested_label"].value_counts().to_string().replace("\n", "\n  "))
    return result


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    manual_df = load_manual_dataset()
    json_df   = load_json_files()

    combined = pd.concat([manual_df, json_df], ignore_index=True)
    combined = combined.drop_duplicates(subset="id")
    combined = combined.drop_duplicates(subset="text")
    combined = combined[combined["text"].str.len() >= 30].reset_index(drop=True)

    # Cap seeking so it doesn't dominate
    seeking     = combined[combined["suggested_label"] == "seeking"]
    non_seeking = combined[combined["suggested_label"] != "seeking"]
    if len(seeking) > SEEKING_CAP:
        print(f"\nCapping seeking at {SEEKING_CAP} (had {len(seeking)})")
        seeking = seeking.sample(n=SEEKING_CAP, random_state=42)

    combined = pd.concat([seeking, non_seeking], ignore_index=True)
    combined = combined.sample(frac=1, random_state=42).reset_index(drop=True)

    combined.to_csv("dataset.csv", index=False, encoding="utf-8")

    print(f"\n{'='*50}")
    print(f"Total rows in dataset.csv: {len(combined)}")
    print(f"\nSuggested label distribution:")
    print(combined["suggested_label"].value_counts().to_string())
    print(f"\nSource breakdown:")
    print(combined["source"].value_counts().to_string())

    gap = max(0, 210 - len(combined))
    if gap > 0:
        print(f"\nSTILL NEED ~{gap} more posts to hit 210 target.")
        print("Run scrape_feed.py first, then re-run this script.")
    else:
        print(f"\nREADY: {len(combined)} posts available for labeling.")
        print("Open dataset.csv, review suggested_label, fill the label column.")
        print("Target: ~70 per class (seeking / opinion / discussion).")

    print(f"\nSample rows:")
    preview = combined[["suggested_label", "text"]].copy()
    preview["text"] = preview["text"].str[:90].str.encode("ascii", errors="replace").str.decode("ascii")
    for _, row in preview.head(8).iterrows():
        print(f"  [{row['suggested_label']:10s}] {row['text']}")


if __name__ == "__main__":
    main()

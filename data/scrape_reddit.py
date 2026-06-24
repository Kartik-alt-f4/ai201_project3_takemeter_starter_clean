import json
import csv
import os

# List your downloaded files here
json_files = ['anime_new1.json','anime_new2.json','anime_rising1.json', 'anime_hot1.json','anime_hot2.json' ,'anime_top1.json', 'anime_top2.json']
all_posts = []

print("Processing downloaded JSON files...")

for file in json_files:
    if not os.path.exists(file):
        print(f"⚠️ File {file} not found. Skipping.")
        continue
        
    try:
        with open(file, 'r', encoding='utf-8') as f:
            data = json.load(f)
            
        # Navigate Reddit's nested JSON structure
        posts = data['data']['children']
        
        for post in posts:
            d = post['data']
            # Skip stickied mod posts if desired
            if d.get('stickied'):
                continue
                
            all_posts.append({
                "id": d['id'],
                "title": d['title'],
                "selftext": d.get('selftext', '')[:500], # Truncate long text
                "author": d.get('author', '[deleted]'),
                "score": d['score'],
                "num_comments": d['num_comments'],
                "url": f"https://reddit.com{d['permalink']}"
            })
            
        print(f"✅ Loaded {len(posts)} posts from {file}")
        
    except Exception as e:
        print(f"❌ Error reading {file}: {e}")

# Deduplicate just in case
unique_posts = list({p['id']: p for p in all_posts}.values())

# Save to CSV
output_file = 'r_anime_manual_dataset.csv'
with open(output_file, 'w', newline='', encoding='utf-8') as f:
    writer = csv.DictWriter(f, fieldnames=["id", "title", "selftext", "author", "score", "num_comments", "url"])
    writer.writeheader()
    writer.writerows(unique_posts)

print(f"\n🎉 Success! Saved {len(unique_posts)} unique posts to '{output_file}'.")
print("Next: Open the CSV, shuffle rows, and annotate your 200 posts.")   
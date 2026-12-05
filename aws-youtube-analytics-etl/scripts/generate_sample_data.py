"""Generate a synthetic YouTube-trending dataset that mimics the Kaggle
"Trending YouTube Video Statistics" schema (USvideos.csv + US_category_id.json),
so the pipeline can be exercised end-to-end without downloading anything.

Outputs (into --out directory, default: build/sample_data):
  raw/video_stats/trending_videos.csv
  raw/categories/US_category_id.json

Realistic imperfections included on purpose:
  - duplicate (video_id, trending_date) rows with refreshed view counts
    (the Lambda deduplicates, keeping the max-views snapshot)
  - one row with missing likes/dislikes (quarantined with a reason)
"""
import csv
import json
import os
import random

random.seed(7)

CATEGORIES = [
    ("1", "Film & Animation"), ("2", "Autos & Vehicles"), ("10", "Music"),
    ("15", "Pets & Animals"), ("17", "Sports"), ("19", "Travel & Events"),
    ("20", "Gaming"), ("22", "People & Blogs"), ("23", "Comedy"),
    ("24", "Entertainment"), ("25", "News & Politics"), ("26", "Howto & Style"),
    ("27", "Education"), ("28", "Science & Technology"),
]

CHANNELS = [
    ("Ch01", "TechDaily"), ("Ch02", "MusicNation"), ("Ch03", "CodeAcademy"),
    ("Ch04", "GameZone"), ("Ch05", "WorldExplorer"), ("Ch06", "FitnessLab"),
    ("Ch07", "ChefStudio"), ("Ch08", "ScienceNow"),
]

TITLES = [
    "Top 10 Gadgets of 2026", "Live Concert Highlights", "Learn SQL in 30 Minutes",
    "Speedrun World Record Attempt", "Street Food Tour: Bangkok", "20-Minute Full Body Workout",
    "Perfect Sourdough at Home", "How Neural Networks Really Work",
    "Airbus A350 Cockpit Tour", "Best Bass Drops of the Year", "Python Pandas Crash Course",
    "Open-World RPG Review", "Backpacking the Alps", "Yoga for Beginners",
    "One-Pot Pasta Recipes", "Quantum Computing Explained", "EV Road Trip 2000 km",
    "Festival Aftermovie 2026", "Daily News Briefing", "Interior Design Makeover",
    "Chess Traps Every Beginner Should Know", "Marathon Training Week 1",
    "Mechanical Keyboard Build", "Solar Panel Installation Guide",
    "Kayaking Hidden Rivers", "Standup Comedy Special", "Space Launch Recap",
    "Vintage Car Restoration", "DIY Smart Mirror", "Machine Learning Roadmap 2026",
]


def main():
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "..", "build", "sample_data"))
    args = parser.parse_args()

    out = args.out
    video_dir = os.path.join(out, "raw", "video_stats")
    cat_dir = os.path.join(out, "raw", "categories")
    os.makedirs(video_dir, exist_ok=True)
    os.makedirs(cat_dir, exist_ok=True)

    # ----------------------------------------------------------- category JSON
    category_doc = {
        "kind": "youtube#videoCategoryListResponse",
        "etag": '"sample-etag"',
        "items": [
            {
                "kind": "youtube#videoCategory",
                "etag": f'"cat-{cid}"',
                "id": cid,
                "snippet": {"channelId": "UCBR8-60-B28hp2BmDPdntcQ",
                            "title": title, "assignable": True},
            }
            for cid, title in CATEGORIES
        ],
    }
    with open(os.path.join(cat_dir, "US_category_id.json"), "w") as fh:
        json.dump(category_doc, fh, indent=2)

    # ------------------------------------------------------------- videos CSV
    days = [f"2026-11-{d:02d}" for d in range(23, 29)]  # six trending days
    rows = []
    for i, (title, (chid, chname)) in enumerate(zip(TITLES, CHANNELS * 4)):
        vid = f"vid{i:04d}"
        cat_id, _ = CATEGORIES[i % len(CATEGORIES)]
        views = random.randint(50_000, 4_000_000)
        likes = int(views * random.uniform(0.02, 0.09))
        dislikes = int(likes * random.uniform(0.02, 0.15))
        comments = int(likes * random.uniform(0.05, 0.3))
        publish = f"2026-1{random.randint(0, 1)}-{random.randint(10, 28)}T{random.randint(8, 22)}:00:00Z"
        for day in random.sample(days, random.randint(2, 5)):
            rows.append({
                "video_id": vid,
                "trending_date": day,
                "title": title,
                "channel_title": chname,
                "category_id": cat_id,
                "publish_time": publish,
                "tags": f'"{title.lower().replace(" ", "|")}"',
                "views": str(views),
                "likes": str(likes),
                "dislikes": str(dislikes),
                "comment_count": str(comments),
                "comments_disabled": "FALSE",
                "ratings_disabled": "FALSE",
            })
            # refresh the snapshot: views grow while trending
            views = int(views * random.uniform(1.05, 1.3))
            likes = int(likes * random.uniform(1.05, 1.2))

    # one malformed row: missing engagement numbers -> quarantined by the Lambda
    rows.append({
        "video_id": "vid9999", "trending_date": days[0], "title": "Broken Row",
        "channel_title": "GhostChannel", "category_id": "24",
        "publish_time": "2026-11-23T10:00:00Z", "tags": '""',
        "views": "123456", "likes": "", "dislikes": "", "comment_count": "",
        "comments_disabled": "FALSE", "ratings_disabled": "FALSE",
    })

    field_order = ["video_id", "trending_date", "title", "channel_title",
                   "category_id", "publish_time", "tags", "views", "likes",
                   "dislikes", "comment_count", "comments_disabled",
                   "ratings_disabled"]
    csv_path = os.path.join(video_dir, "trending_videos.csv")
    with open(csv_path, "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=field_order)
        writer.writeheader()
        writer.writerows(rows)

    print(f"videos CSV: {len(rows)} rows -> {csv_path}")
    print(f"categories JSON: {len(CATEGORIES)} categories")


if __name__ == "__main__":
    main()

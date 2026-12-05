"""Pure transformation helpers for the video-stats converter Lambda.

Kept free of boto3 so they can be unit-tested locally with pytest.
"""

import json

REQUIRED_FIELDS = ("video_id", "trending_date", "views")
NUMERIC_FIELDS = ("views", "likes", "dislikes", "comment_count")
BOOLEAN_FIELDS = ("comments_disabled", "ratings_disabled")


def to_int(value):
    """Coerce to int; unusable values become None (counted as a null check)."""
    if value is None:
        return None
    value = str(value).strip()
    if value == "":
        return None
    try:
        return int(float(value))
    except ValueError:
        return None


def to_bool(value):
    return str(value).strip().lower() in ("true", "1", "yes")


def normalize_row(row):
    """Type-cast one raw CSV row; returns None if a required field is missing."""
    clean = {field: row.get(field) for field in row}
    for field in REQUIRED_FIELDS:
        if clean.get(field) is None or str(clean[field]).strip() == "":
            return None
    for field in NUMERIC_FIELDS:
        clean[field] = to_int(clean[field])
    for field in BOOLEAN_FIELDS:
        clean[field] = to_bool(clean.get(field))
    clean["category_id"] = int(clean["category_id"])
    clean["title"] = str(clean["title"]).strip()
    clean["channel_title"] = str(clean["channel_title"]).strip()
    return clean


def clean_video_stats_rows(rows):
    """Validate, type-cast and deduplicate raw video rows.

    Deduplication key is (video_id, trending_date); the snapshot with the
    highest view count wins (later refreshes while trending).

    Returns:
        (clean_rows, rejected) where rejected is a list of
        {"reason": ..., "row": ...} entries for the quarantine file.
    """
    rejected = []
    best = {}

    for raw in rows:
        row = normalize_row(raw)
        if row is None:
            rejected.append({"reason": "missing required field or bad types",
                             "row": raw})
            continue
        key = (row["video_id"], row["trending_date"])
        current = best.get(key)
        if current is None or row["views"] > current["views"]:
            best[key] = row

    clean = sorted(best.values(),
                   key=lambda r: (r["trending_date"], r["video_id"]))
    return clean, rejected


def flatten_categories(category_doc):
    """Flatten the YouTube category_id JSON into one JSON-lines row per item."""
    lines = []
    for item in category_doc.get("items", []):
        snippet = item.get("snippet", {})
        lines.append(json.dumps({
            "category_id": int(item["id"]),
            "category_title": snippet.get("title"),
            "assignable": bool(snippet.get("assignable", False)),
        }))
    return lines

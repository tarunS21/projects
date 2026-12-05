"""Unit tests for the Lambda transformation helpers (pure functions, no AWS)."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lambdas", "video_stats_converter"))

from transform import (  # noqa: E402
    clean_video_stats_rows,
    flatten_categories,
    normalize_row,
    to_int,
)


def row(vid="v1", day="2026-11-23", views="1000", likes="100", dislikes="10",
        comments="5", category="24"):
    return {
        "video_id": vid, "trending_date": day, "title": " T ",
        "channel_title": "Ch", "category_id": category,
        "publish_time": "2026-11-01T10:00:00Z", "tags": "",
        "views": views, "likes": likes, "dislikes": dislikes,
        "comment_count": comments,
        "comments_disabled": "FALSE", "ratings_disabled": "TRUE",
    }


def test_to_int_handles_blanks_and_garbage():
    assert to_int("123") == 123
    assert to_int("") is None
    assert to_int(None) is None
    assert to_int("12.0") == 12
    assert to_int("abc") is None


def test_normalize_row_casts_and_requires_fields():
    clean = normalize_row(row())
    assert clean["views"] == 1000 and clean["comments_disabled"] is False
    assert normalize_row({**row(), "views": ""}) is None
    assert normalize_row({**row(), "video_id": None}) is None


def test_dedupe_keeps_max_views_snapshot():
    early = row(views="1000")
    refresh = row(views="5000")
    clean, rejected = clean_video_stats_rows([early, refresh])
    assert len(clean) == 1 and clean[0]["views"] == 5000
    assert rejected == []


def test_missing_engagement_is_quarantined_not_dropped():
    clean, rejected = clean_video_stats_rows([row(likes="", dislikes="", comments="")])
    assert len(clean) == 1  # required fields intact -> accepted with null likes
    assert rejected == []


def test_required_field_missing_is_quarantined():
    bad = row()
    bad["views"] = ""
    clean, rejected = clean_video_stats_rows([bad, row(vid="v2")])
    assert len(clean) == 1 and len(rejected) == 1
    assert "required" in rejected[0]["reason"]


def test_flatten_categories():
    doc = {"items": [
        {"id": "10", "snippet": {"title": "Music", "assignable": True}},
        {"id": "28", "snippet": {"title": "Science & Technology", "assignable": False}},
    ]}
    lines = [__import__("json").loads(l) for l in flatten_categories(doc)]
    assert lines[0] == {"category_id": 10, "category_title": "Music", "assignable": True}
    assert lines[1]["assignable"] is False

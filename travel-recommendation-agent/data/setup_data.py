"""Create or extend the sample tables: python data/setup_data.py"""
import sqlite3
from pathlib import Path

database = Path(__file__).resolve().parent / "data.sqlite"
destinations = [
    ("dest_coorg", "Coorg", "India", "Karnataka", "nature, coffee estates, quiet cottages", "relaxed"),
    ("dest_goa", "Goa", "India", "Goa", "beaches, food, nightlife", "flexible"),
    ("dest_jaipur", "Jaipur", "India", "Rajasthan", "culture, forts, food, shopping", "active"),
    ("dest_manali", "Manali", "India", "Himachal Pradesh", "mountains, nature, adventure", "flexible"),
    ("dest_pondicherry", "Pondicherry", "India", "Puducherry", "beaches, cafes, culture", "relaxed"),
    ("dest_rishikesh", "Rishikesh", "India", "Uttarakhand", "river, yoga, rafting, spirituality", "flexible"),
    ("dest_udaipur", "Udaipur", "India", "Rajasthan", "lakes, palaces, culture, romantic walks", "relaxed"),
    ("dest_munnar", "Munnar", "India", "Kerala", "tea estates, hills, nature, quiet stays", "relaxed"),
    ("dest_darjeeling", "Darjeeling", "India", "West Bengal", "mountains, tea, heritage railway", "relaxed"),
    ("dest_leh", "Leh", "India", "Ladakh", "high altitude, mountains, monasteries, adventure", "active"),
    ("dest_kathmandu", "Kathmandu", "Nepal", "Bagmati", "heritage, temples, food, city exploration", "active"),
    ("dest_pokhara", "Pokhara", "Nepal", "Gandaki", "lake, mountain views, nature, adventure", "flexible"),
    ("dest_bali", "Bali", "Indonesia", "Bali", "beaches, temples, rice terraces, wellness", "flexible"),
    ("dest_phuket", "Phuket", "Thailand", "Phuket", "beaches, island excursions, food, nightlife", "flexible"),
    ("dest_singapore", "Singapore", "Singapore", "Singapore", "city attractions, food, gardens, family activities", "active"),
    ("dest_ooty", "Ooty", "India", "Tamil Nadu", "nature, hills, tea gardens, quiet stays", "relaxed"),
    ("dest_shillong", "Shillong", "India", "Meghalaya", "nature, waterfalls, hills, music", "flexible"),
    ("dest_varkala", "Varkala", "India", "Kerala", "beaches, cliffs, cafes, wellness", "relaxed"),
    ("dest_alleppey", "Alleppey", "India", "Kerala", "backwaters, houseboats, nature, quiet stays", "relaxed"),
    ("dest_krabi", "Krabi", "Thailand", "Krabi", "beaches, islands, kayaking, nature", "flexible"),
]

with sqlite3.connect(database) as db:
    db.execute("PRAGMA foreign_keys = ON")
    db.execute("CREATE TABLE IF NOT EXISTS people (id TEXT PRIMARY KEY, name TEXT, home_city TEXT, interests TEXT)")
    db.executemany("INSERT OR IGNORE INTO people VALUES (?, ?, ?, ?)", [
        ("person_001", "Aarav Sharma", "Bengaluru", "nature, mountains, coffee, quiet stays"),
        ("person_002", "Meera Kapoor", "Mumbai", "beaches, food, culture, nightlife"),
        ("person_003", "Rohan Verma", "Delhi", "nature, mountains, coffee, quiet stays"),
        ("person_004", "Ananya Rao", "Hyderabad", "beaches, food, culture, nightlife"),
        ("person_005", "Kabir Singh", "Pune", "mountains, adventure, hiking, nature"),
        ("person_006", "Isha Patel", "Ahmedabad", "culture, history, food, shopping"),
        ("person_007", "Neha Menon", "Chennai", "nature, quiet stays, wellness, cafes"),
        ("person_008", "Arjun Das", "Kolkata", "beaches, nature, adventure, food"),
    ])
    db.execute("CREATE TABLE IF NOT EXISTS destinations (id TEXT PRIMARY KEY, name TEXT, highlights TEXT, country TEXT, region TEXT, pace TEXT)")
    columns = {row[1] for row in db.execute("PRAGMA table_info(destinations)")}
    for column in ("country", "region", "pace"):
        if column not in columns:
            db.execute(f"ALTER TABLE destinations ADD COLUMN {column} TEXT")
    db.executemany(
        "INSERT INTO destinations (id, name, country, region, highlights, pace) VALUES (?, ?, ?, ?, ?, ?) "
        "ON CONFLICT(id) DO UPDATE SET "
        "country=excluded.country, region=excluded.region, pace=excluded.pace",
        destinations,
    )
    db.execute("""CREATE TABLE IF NOT EXISTS travel_history (
        id TEXT PRIMARY KEY,
        person_id TEXT NOT NULL REFERENCES people(id),
        destination_id TEXT NOT NULL REFERENCES destinations(id),
        visited_on TEXT NOT NULL,
        rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5),
        feedback TEXT NOT NULL
    )""")
    db.executemany("INSERT OR IGNORE INTO travel_history VALUES (?, ?, ?, ?, ?, ?)", [
        ("trip_001", "person_003", "dest_pokhara", "2026-03-14", 5, "Loved the mountain views, lakeside walks and peaceful stay."),
        ("trip_002", "person_003", "dest_coorg", "2026-06-20", 5, "Coffee estates and a quiet cottage matched my interests perfectly."),
        ("trip_003", "person_004", "dest_goa", "2026-02-10", 5, "Enjoyed beaches, local food and nightlife."),
        ("trip_004", "person_004", "dest_phuket", "2026-07-18", 4, "Good beach and food trip, but some areas were crowded."),
        ("trip_005", "person_005", "dest_leh", "2026-08-12", 5, "Loved the mountain scenery and adventurous outings."),
        ("trip_006", "person_005", "dest_manali", "2026-04-22", 4, "Enjoyed hikes and mountain views; the town was busy."),
        ("trip_007", "person_006", "dest_jaipur", "2026-01-15", 5, "Enjoyed forts, local food and craft markets."),
        ("trip_008", "person_006", "dest_kathmandu", "2026-05-09", 4, "Loved heritage sites, temples and local food."),
        ("trip_009", "person_007", "dest_munnar", "2026-06-04", 5, "Tea gardens and a quiet stay made this a relaxing nature break."),
        ("trip_010", "person_007", "dest_goa", "2026-03-02", 2, "The nightlife area was too noisy for the peaceful trip I wanted."),
        ("trip_011", "person_008", "dest_krabi", "2026-07-05", 5, "Loved kayaking, beaches and the island scenery."),
        ("trip_012", "person_008", "dest_varkala", "2026-09-10", 4, "Enjoyed the beach, cliff walks and cafes."),
    ])
    counts = {table: db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
              for table in ("people", "destinations", "travel_history")}
print(f"Sample data ready: {counts}. Existing profiles and history preserved.")

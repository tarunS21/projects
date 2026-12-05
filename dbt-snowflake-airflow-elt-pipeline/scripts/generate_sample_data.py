"""Generate reproducible sample data for the dbt ELT pipeline.

Writes three seed CSVs into dbt/ecommerce_analytics/seeds/:
  raw_customers.csv, raw_orders.csv, raw_order_items.csv

The raw tables intentionally contain realistic imperfections that the
staging models clean up:
  - duplicate customer/order records with different `loaded_at` values
    (staging models deduplicate with ROW_NUMBER())
  - an email with mixed case / surrounding whitespace
  - NULL ship_ts for pending / cancelled orders
"""
import csv
import os
import random
import datetime as dt

random.seed(42)

HERE = os.path.dirname(os.path.abspath(__file__))
SEEDS = os.path.join(HERE, "..", "dbt", "ecommerce_analytics", "seeds")
os.makedirs(SEEDS, exist_ok=True)

REGIONS = ["NA", "EU", "APAC", "LATAM"]
FIRST = ["Ava", "Liam", "Noah", "Emma", "Sofia", "Mia", "Aarav", "Yuki", "Chen",
         "Isabella", "Lucas", "Elena", "Omar", "Priya", "Hana", "Mateo", "Zara",
         "Ethan", "Nina", "Diego", "Layla", "Kenji", "Fatima", "Hugo", "Anya",
         "Ravi", "Clara", "Jonas", "Mei", "Tara", "Leo", "Ines", "Kofi", "Sana", "Marta"]
LAST = ["Sharma", "Kim", "Silva", "Novak", "Okafor", "Tanaka", "Meyer", "Rossi",
        "Haddad", "Patel", "Nguyen", "Dubois", "Ivanov", "Garcia", "Cohen", "Osei",
        "Larsen", "Moreau", "Weber", "Vargas"]

PRODUCTS = [
    ("P-1001", "Wireless Mouse",       "electronics", 24.99),
    ("P-1002", "USB-C Hub",            "electronics", 39.99),
    ("P-1003", "Mechanical Keyboard",  "electronics", 89.00),
    ("P-1004", "Running Shoes",        "sports",      64.50),
    ("P-1005", "Yoga Mat",             "sports",      22.00),
    ("P-1006", "Cotton T-Shirt",       "apparel",     14.90),
    ("P-1007", "Denim Jacket",         "apparel",     58.00),
    ("P-1008", "Espresso Maker",       "home",       129.00),
    ("P-1009", "Desk Lamp",            "home",        34.00),
    ("P-1010", "Vitamin C Serum",      "beauty",      27.50),
    ("P-1011", "Data Engineering Book","books",       42.00),
    ("P-1012", "SQL Cookbook",         "books",       31.00),
]


def write_csv(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(header)
        writer.writerows(rows)


# ---------------------------------------------------------------- customers
customers = []
for i in range(1, 36):
    cid = f"C{i:04d}"
    fn = FIRST[i % len(FIRST)]
    ln = LAST[(i * 7) % len(LAST)]
    email = f"{fn.lower()}.{ln.lower()}@example.com"
    region = REGIONS[i % len(REGIONS)]
    signup = dt.date(2025, 1, 1) + dt.timedelta(days=random.randint(0, 400))
    loaded = dt.datetime(2026, 5, 1, 6, 0, 0) + dt.timedelta(minutes=i)
    customers.append([cid, fn, ln, email, region, signup.isoformat(),
                      loaded.strftime("%Y-%m-%d %H:%M:%S")])

# Duplicate records (stale copies loaded earlier) -> staging must deduplicate.
dup_customers = [["C0003", "Sofia", "Meyer", "Sofia.Meyer@Example.com ", "na",
                  "2025-02-11", "2026-04-30 18:00:00"],
                 ["C0011", "Lucas", "Patel", " lucas.patel@example.com", "eu",
                  "2025-03-02", "2026-04-29 12:00:00"]]
customers = customers + dup_customers

write_csv(os.path.join(SEEDS, "raw_customers.csv"),
          ["customer_id", "first_name", "last_name", "email", "region",
           "signup_date", "loaded_at"], customers)

# ------------------------------------------------------------------- orders
STATUS = (["completed"] * 72 + ["returned"] * 8 + ["cancelled"] * 12 + ["pending"] * 8)
orders = []
order_seq = 1000
for row in customers:
    if row[0] in ("C0003", "C0011"):
        continue  # only real (deduplicated) customers place orders
    n_orders = random.randint(2, 7)
    for _ in range(n_orders):
        order_seq += 1
        oid = f"O{order_seq}"
        placed = dt.datetime(2026, 5, 10) + dt.timedelta(
            minutes=random.randint(0, 170 * 24 * 60))
        status = random.choice(STATUS)
        ship = None
        if status == "completed":
            ship = placed + dt.timedelta(days=random.randint(1, 6))
        elif status == "returned":
            ship = placed + dt.timedelta(days=random.randint(1, 4))
        loaded = placed + dt.timedelta(hours=random.randint(1, 10))
        orders.append([oid, row[0], placed.strftime("%Y-%m-%d %H:%M:%S"),
                       status,
                       ship.strftime("%Y-%m-%d %H:%M:%S") if ship else "",
                       "USD",
                       loaded.strftime("%Y-%m-%d %H:%M:%S")])

# Late-arriving corrections: same order_id, newer loaded_at, corrected status.
corrected = []
for row in orders:
    if row[0] in ("O1005", "O1050"):
        new = list(row)
        new[3] = "completed" if row[3] == "pending" else row[3]
        new[6] = "2026-12-01 09:00:00"  # newer loaded_at wins after dedup
        if new[3] == "completed" and not new[4]:
            new[4] = (dt.datetime.strptime(row[2], "%Y-%m-%d %H:%M:%S")
                      + dt.timedelta(days=2)).strftime("%Y-%m-%d %H:%M:%S")
        corrected.append(new)
orders = orders + corrected

orders.sort(key=lambda r: r[2])
write_csv(os.path.join(SEEDS, "raw_orders.csv"),
          ["order_id", "customer_id", "order_ts", "status", "ship_ts",
           "currency", "loaded_at"], orders)

# ------------------------------------------------------------- order items
valid_orders = [r[0] for r in orders]
items = []
line_seq = 0
for oid in valid_orders:
    if oid in ("O1005", "O1050"):
        continue  # items were loaded once, against the earliest order copy
    for _ in range(random.randint(1, 4)):
        line_seq += 1
        pid, name, cat, price = random.choice(PRODUCTS)
        qty = random.randint(1, 3)
        loaded = dt.datetime(2026, 5, 2, 5, 0, 0) + dt.timedelta(minutes=line_seq)
        items.append([f"L{line_seq:06d}", oid, pid, name, cat, qty,
                      f"{price:.2f}", loaded.strftime("%Y-%m-%d %H:%M:%S")])

write_csv(os.path.join(SEEDS, "raw_order_items.csv"),
          ["line_id", "order_id", "product_id", "product_name",
           "product_category", "quantity", "unit_price", "loaded_at"], items)

print(f"customers: {len(customers)} rows (2 stale duplicates)")
print(f"orders:    {len(orders)} rows (2 late corrections)")
print(f"items:     {len(items)} rows")
print(f"seeds written to {os.path.abspath(SEEDS)}")

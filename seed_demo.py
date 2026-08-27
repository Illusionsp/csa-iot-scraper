"""
seed_demo.py
============
Seeds the database with realistic fake data so you can see the
dashboard working immediately — without running the full 72k-link scrape.

Run: python seed_demo.py
Then: python dashboard.py
"""

import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

DB_PATH = Path("data/products.db")

CATEGORIES = [
    "Zigbee 3.0", "Zigbee Smart Energy", "Zigbee Light Link",
    "Zigbee Home Automation", "Zigbee Building Automation",
    "Zigbee Retail Services", "Zigbee Telecom Services",
    "Green Power Device", "Manufacturer Specific",
    "Zigbee Health Care", "Zigbee Remote Control",
    "Zigbee Input Device", "Uncategorized",
]

MANUFACTURERS = [
    "Silicon Labs", "NXP Semiconductors", "Schneider Electric",
    "Toshiba Corporation", "Samsung Electronics", "Texas Instruments",
    "Legrand", "Bosch Security Systems", "Tuya Global Inc.",
    "Apple Inc.", "IKEA", "Signify", "Eaton", "Honeywell",
    "LG Electronics", "Panasonic", "Sony", "Philips", "Siemens",
    "ABB Ltd", "Cisco Systems", "Lutron Electronics", "Leviton",
]

DEVICE_TYPES = [
    "Smart Plug", "Smart Bulb", "Motion Sensor", "Door Lock",
    "Thermostat", "Gateway", "Remote Control", "Dimmer Switch",
    "Occupancy Sensor", "Temperature Sensor", "Smart Meter",
]


def seed(n: int = 4841):
    DB_PATH.parent.mkdir(exist_ok=True)
    c = sqlite3.connect(DB_PATH)
    c.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            name             TEXT,
            manufacturer     TEXT,
            category         TEXT,
            cert_number      TEXT UNIQUE,
            cert_date        TEXT,
            tls_tested       TEXT,
            device_type      TEXT,
            has_image        TEXT,
            amazon_cdn_image TEXT,
            product_url      TEXT,
            scraped_at       TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS scraped_pages (
            page_num INTEGER PRIMARY KEY,
            done     INTEGER DEFAULT 1
        )
    """)

    start = date(2010, 1, 1)
    end   = date(2023, 11, 30)
    span  = (end - start).days

    rows = []
    for i in range(n):
        mfr  = random.choice(MANUFACTURERS)
        cat  = random.choice(CATEGORIES)
        dev  = random.choice(DEVICE_TYPES)
        d    = start + timedelta(days=random.randint(0, span))
        tls  = random.choices(["Yes", "No"], weights=[15, 85])[0]
        img  = random.choices(["Yes", "No"], weights=[60, 40])[0]
        cdn  = "Yes" if img == "Yes" and random.random() > 0.4 else "No"

        rows.append((
            f"{mfr} {dev} {i:05d}",
            mfr, cat,
            f"CSA-{i:07d}",
            d.strftime("%Y-%m-%d"),
            tls, dev, img, cdn,
            f"https://csa-iot.org/csa-iot_products/product-{i}/",
        ))

    c.executemany("""
        INSERT OR IGNORE INTO products
        (name, manufacturer, category, cert_number, cert_date,
         tls_tested, device_type, has_image, amazon_cdn_image, product_url)
        VALUES (?,?,?,?,?,?,?,?,?,?)
    """, rows)
    c.commit()
    actual = c.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    c.close()
    print(f"✅ Seeded {actual:,} demo products → {DB_PATH}")
    print("   Now run: python dashboard.py")


if __name__ == "__main__":
    seed()

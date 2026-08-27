# db.py — all database logic, no Selenium dependency
import csv
import sqlite3
from dataclasses import dataclass
from pathlib import Path

DB_PATH  = Path("data/products.db")
CSV_PATH = Path("output/products.csv")


@dataclass
class Product:
    name:              str = ""
    manufacturer:      str = ""
    category:          str = ""
    cert_number:       str = ""
    cert_date:         str = ""
    tls_tested:        str = ""
    device_type:       str = ""
    has_image:         str = ""
    amazon_cdn_image:  str = ""
    product_url:       str = ""


def init_db(path: Path = None) -> sqlite3.Connection:
    p = path or DB_PATH
    p.parent.mkdir(exist_ok=True)
    c = sqlite3.connect(p)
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
    c.commit()
    return c


def save_product(c: sqlite3.Connection, p: Product):
    c.execute("""
        INSERT OR IGNORE INTO products
        (name, manufacturer, category, cert_number, cert_date,
         tls_tested, device_type, has_image, amazon_cdn_image, product_url)
        VALUES (?,?,?,?,?,?,?,?,?,?)
    """, (p.name, p.manufacturer, p.category, p.cert_number,
          p.cert_date, p.tls_tested, p.device_type,
          p.has_image, p.amazon_cdn_image, p.product_url))
    c.commit()


def mark_page_done(c: sqlite3.Connection, page_num: int):
    c.execute("INSERT OR IGNORE INTO scraped_pages (page_num) VALUES (?)", (page_num,))
    c.commit()


def already_scraped(c: sqlite3.Connection, page_num: int) -> bool:
    return c.execute(
        "SELECT 1 FROM scraped_pages WHERE page_num=?", (page_num,)
    ).fetchone() is not None


def count_products(c: sqlite3.Connection) -> int:
    return c.execute("SELECT COUNT(*) FROM products").fetchone()[0]


def export_csv(c: sqlite3.Connection, path: Path = None):
    out = path or CSV_PATH
    out.parent.mkdir(exist_ok=True)
    rows = c.execute("SELECT * FROM products ORDER BY id").fetchall()
    cols = [d[0] for d in c.execute("PRAGMA table_info(products)").fetchall()]
    # Use column names from PRAGMA
    cols = [row[1] for row in c.execute("PRAGMA table_info(products)").fetchall()]
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cols)
        w.writerows(rows)
    return len(rows)

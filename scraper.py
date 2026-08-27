"""
CSA IoT Product Database Scraper
=================================
Scrapes csa-iot.org/csa-iot_products — all pages and subpages.
- 430+ listing pages (12 products each)
- Expands each product link to get full detail
- Saves everything to SQLite + CSV
- Resumes from where it left off if interrupted

Stack: Selenium + Python
"""

import csv
import logging
import random
import sqlite3
import time
from dataclasses import dataclass, asdict, fields
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from selenium.common.exceptions import (
    NoSuchElementException,
    TimeoutException,
    WebDriverException,
)

# ── Config ────────────────────────────────────────────────

BASE_URL     = "https://csa-iot.org/csa-iot_products/"
DB_PATH      = Path("data/products.db")
CSV_PATH     = Path("output/products.csv")
LOG_PATH     = Path("logs/scraper.log")
MAX_PAGES    = 430     # set to None to scrape all
HEADLESS     = True    # set False to watch the browser
DELAY_MIN    = 1.0     # seconds between requests
DELAY_MAX    = 2.5

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-8s %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(LOG_PATH),
    ],
)
log = logging.getLogger(__name__)


# ── Data model ────────────────────────────────────────────

@dataclass
class Product:
    name:              str  = ""
    manufacturer:      str  = ""
    category:          str  = ""
    cert_number:       str  = ""
    cert_date:         str  = ""
    tls_tested:        str  = ""
    device_type:       str  = ""
    has_image:         str  = ""
    amazon_cdn_image:  str  = ""
    product_url:       str  = ""


# ── Database ──────────────────────────────────────────────

def init_db() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(exist_ok=True)
    c = sqlite3.connect(DB_PATH)
    c.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            name            TEXT,
            manufacturer    TEXT,
            category        TEXT,
            cert_number     TEXT UNIQUE,
            cert_date       TEXT,
            tls_tested      TEXT,
            device_type     TEXT,
            has_image       TEXT,
            amazon_cdn_image TEXT,
            product_url     TEXT,
            scraped_at      TEXT DEFAULT CURRENT_TIMESTAMP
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
    row = c.execute("SELECT 1 FROM scraped_pages WHERE page_num=?", (page_num,)).fetchone()
    return row is not None


def count_products(c: sqlite3.Connection) -> int:
    return c.execute("SELECT COUNT(*) FROM products").fetchone()[0]


# ── Browser ───────────────────────────────────────────────

def make_driver() -> webdriver.Chrome:
    opts = Options()
    if HEADLESS:
        opts.add_argument("--headless=new")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--disable-blink-features=AutomationControlled")
    opts.add_argument("--window-size=1280,800")
    opts.add_experimental_option("excludeSwitches", ["enable-automation"])
    opts.add_experimental_option("useAutomationExtension", False)
    opts.add_argument(
        "user-agent=Mozilla/5.0 (X11; Linux x86_64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
    driver = webdriver.Chrome(options=opts)
    driver.execute_script(
        "Object.defineProperty(navigator,'webdriver',{get:()=>undefined})"
    )
    return driver


def wait_for(driver, by, selector, timeout=10):
    return WebDriverWait(driver, timeout).until(
        EC.presence_of_element_located((by, selector))
    )


def delay():
    time.sleep(random.uniform(DELAY_MIN, DELAY_MAX))


# ── Scraping ──────────────────────────────────────────────

def get_listing_links(driver: webdriver.Chrome, page: int) -> list[str]:
    """Get all product URLs from one listing page."""
    url = f"{BASE_URL}?fwp_paged={page}" if page > 1 else BASE_URL
    try:
        driver.get(url)
        wait_for(driver, By.CSS_SELECTOR, ".facetwp-template", timeout=15)
        delay()

        links = driver.find_elements(By.CSS_SELECTOR, ".facetwp-template a[href*='csa-iot_products']")
        urls  = list({el.get_attribute("href") for el in links if el.get_attribute("href")})
        log.info(f"  Page {page}: {len(urls)} product links found")
        return urls

    except TimeoutException:
        log.warning(f"  Page {page}: timeout loading listing")
        return []
    except Exception as e:
        log.warning(f"  Page {page}: error — {e}")
        return []


def scrape_product(driver: webdriver.Chrome, url: str) -> Product:
    """Visit a product detail page and extract all fields."""
    p = Product(product_url=url)

    try:
        driver.get(url)
        wait_for(driver, By.CSS_SELECTOR, "h1, .product-title, article", timeout=12)
        delay()

        def get(selector: str, attr: str = "text") -> str:
            try:
                el = driver.find_element(By.CSS_SELECTOR, selector)
                return el.get_attribute(attr).strip() if attr != "text" else el.text.strip()
            except NoSuchElementException:
                return ""

        # Name
        p.name = (
            get("h1.entry-title") or
            get(".product-title") or
            get("h1")
        )

        # Try structured data rows (label: value pattern)
        rows = driver.find_elements(By.CSS_SELECTOR, ".field-group, .meta-item, tr")
        for row in rows:
            text = row.text.lower()
            val  = row.text.split(":")[-1].strip() if ":" in row.text else ""

            if "manufacturer" in text or "company" in text:
                p.manufacturer = val or p.manufacturer
            elif "category" in text:
                p.category = val or p.category
            elif "cert" in text and "number" in text:
                p.cert_number = val or p.cert_number
            elif "cert" in text and "date" in text:
                p.cert_date = val or p.cert_date
            elif "tls" in text:
                p.tls_tested = "Yes" if "yes" in text else ("No" if "no" in text else val)
            elif "device type" in text or "product type" in text:
                p.device_type = val or p.device_type

        # Image detection
        try:
            img = driver.find_element(By.CSS_SELECTOR, "img.product-image, .entry-content img")
            src = img.get_attribute("src") or ""
            p.has_image        = "Yes" if src else "No"
            p.amazon_cdn_image = "Yes" if "amazon" in src or "cloudfront" in src else "No"
        except NoSuchElementException:
            p.has_image        = "No"
            p.amazon_cdn_image = "No"

        # Fallback: use page title as name if still empty
        if not p.name:
            p.name = driver.title.split("|")[0].strip()

    except TimeoutException:
        log.warning(f"    Timeout on product: {url[:60]}")
    except Exception as e:
        log.warning(f"    Error on product: {e}")

    return p


# ── Export ────────────────────────────────────────────────

def export_csv(c: sqlite3.Connection):
    CSV_PATH.parent.mkdir(exist_ok=True)
    rows = c.execute("SELECT * FROM products ORDER BY id").fetchall()
    cols = [d[0] for d in c.execute("SELECT * FROM products LIMIT 0").description]

    with open(CSV_PATH, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cols)
        w.writerows(rows)

    log.info(f"Exported {len(rows)} rows to {CSV_PATH}")


# ── Main ──────────────────────────────────────────────────

def run():
    for p in [Path("data"), Path("output"), Path("logs")]:
        p.mkdir(exist_ok=True)

    db     = init_db()
    driver = make_driver()

    try:
        # Detect total pages if not set
        log.info("=== CSA IoT Scraper starting ===")
        driver.get(BASE_URL)
        time.sleep(3)

        total_pages = MAX_PAGES or 430
        log.info(f"Target: {total_pages} listing pages")

        for page in range(1, total_pages + 1):
            if already_scraped(db, page):
                log.info(f"Page {page}: already done — skipping")
                continue

            log.info(f"Page {page}/{total_pages}")
            links = get_listing_links(driver, page)

            for url in links:
                product = scrape_product(driver, url)
                save_product(db, product)
                log.info(f"    ✅ {product.name or url[:50]}")

            mark_page_done(db, page)
            total = count_products(db)
            log.info(f"  Done. Total products so far: {total}")

    except KeyboardInterrupt:
        log.info("Interrupted — progress saved. Run again to resume.")
    finally:
        driver.quit()
        export_csv(db)
        db.close()
        log.info(f"=== Done. Total: {count_products(sqlite3.connect(DB_PATH))} products ===")


if __name__ == "__main__":
    run()

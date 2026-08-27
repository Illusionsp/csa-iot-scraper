# tests/test_scraper.py
# All tests use only db.py — no Selenium, no browser, no internet.
import sys
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
from db import Product, init_db, save_product, mark_page_done, already_scraped, count_products


@pytest.fixture
def db(tmp_path):
    c = init_db(tmp_path / "test.db")
    yield c
    c.close()


def test_tables_created(db):
    tables = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
    assert "products" in tables and "scraped_pages" in tables

def test_save_product(db):
    save_product(db, Product(name="X", cert_number="CSA-001", product_url="https://x.com"))
    assert count_products(db) == 1

def test_duplicate_ignored(db):
    p = Product(name="X", cert_number="CSA-DUP", product_url="https://x.com")
    save_product(db, p); save_product(db, p)
    assert count_products(db) == 1

def test_empty_count(db):
    assert count_products(db) == 0

def test_page_tracking(db):
    assert not already_scraped(db, 10)
    mark_page_done(db, 10)
    assert already_scraped(db, 10)

def test_multiple_pages(db):
    for i in range(1, 6):
        mark_page_done(db, i)
    for i in range(1, 6):
        assert already_scraped(db, i)
    assert not already_scraped(db, 6)

def test_seed_and_load(tmp_path, monkeypatch):
    import seed_demo, dashboard
    monkeypatch.setattr(seed_demo, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setattr(dashboard, "DB_PATH", tmp_path / "test.db")
    seed_demo.seed(100)
    rows = dashboard.load_data()
    assert len(rows) == 100

def test_dashboard_renders(tmp_path, monkeypatch):
    import seed_demo, dashboard
    monkeypatch.setattr(seed_demo, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setattr(dashboard, "DB_PATH", tmp_path / "test.db")
    seed_demo.seed(200)
    html = dashboard.generate_dashboard(dashboard.load_data())
    assert "CSA IoT" in html
    for cid in ["ch_tls","ch_img","ch_types","ch_month_cat","ch_co_donut","ch_month_co"]:
        assert cid in html, f"Missing chart: {cid}"

# CSA IoT Product Database Scraper

**Scrapes the CSA IoT certification database — 430+ pages, 12 products each, expanding into 72k+ product detail links. Outputs a self-contained HTML analytics dashboard matching the BetaDash layout.**

## What it does

```
1. Visits csa-iot.org/csa-iot_products — listing page
2. Extracts all product URLs (12 per page × 430+ pages = 5,000+ products)
3. Visits each product detail page
4. Extracts: name, manufacturer, category, cert number, cert date,
             TLS tested, device type, image status
5. Saves to SQLite + CSV (resumable — won't re-scrape completed pages)
6. Generates interactive HTML dashboard with ApexCharts
```

## Output dashboard matches

![Dashboard Screenshot](images/dashboard.png)

- Certs per month by category (stacked bar)
- Total items count
- Types of products (donut)
- Devices without images (donut)
- TLS / TRP tested (donut)
- Certs per month by company (stacked bar)
- Certs by company (donut)

## Stack

Python · Selenium · SQLite · ApexCharts (dashboard only)

## Project structure

```
csa-scraper/
├── scraper.py       main Selenium scraper — resumable
├── dashboard.py     generates HTML analytics dashboard
├── seed_demo.py     seeds fake data to test dashboard without scraping
├── tests/
│   └── test_scraper.py
├── data/            SQLite database (created on run)
├── output/          CSV + dashboard HTML (created on run)
├── logs/            scraper logs
├── Dockerfile
├── docker-compose.yml
└── requirements.txt
```

## Setup and run

### Option 1: Local

```bash
pip install -r requirements.txt

# Test dashboard immediately with demo data (no scraping needed)
python seed_demo.py
python dashboard.py
# Open output/dashboard.html in browser

# Run the real scraper
python scraper.py
```

### Option 2: Docker

```bash
# Scrape
docker-compose run scraper

# Generate dashboard after scraping
docker-compose run dashboard
```

### Resuming interrupted scrapes

The scraper saves progress per page. If interrupted, just run again — it skips already-completed pages automatically.

## Key design decisions

**Resumable**: Uses `scraped_pages` table to track completed pages. Safe to kill and restart anytime.

**No over-engineering**: Single-process, no queues, no Redis. Selenium handles anti-bot well enough for this target. Scale with multiple instances if needed.

**Rate limiting**: Randomised delays between requests (1–2.5 seconds). Enough for CSA IoT which has no aggressive rate limiting.

**SQLite**: Enough for 100k+ rows. Swap for PostgreSQL if you're scraping millions.

## Project Summary

An automated web scraper built for the CSA IoT certification database. It utilizes Selenium to simulate a real browser, scraping 430+ listing pages with 12 products each, which expands into over 72k product detail links. Key extracted metadata includes product name, manufacturer, category, certification number, date, TLS testing status, and image links.

The architecture is fully resumable, saving progress per page directly to an SQLite database. It also generates an interactive analytics dashboard showing certification trends by category, company distribution, TLS testing rates, and image coverage. The final outputs include an SQLite database, CSV exports, and the interactive HTML dashboard.

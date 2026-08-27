"""
CSA IoT Analytics Dashboard
============================
Reads the scraped SQLite database and generates the BetaDash-style
analytics dashboard as a self-contained HTML file.

Matches the dashboard in the screenshot:
- Certs per month by category (stacked bar)
- Total items count
- Types of products (donut)
- Devices without images (donut)
- TLS / TRP tested (donut)
- Certs per month by company (stacked bar)
- Certs by company (donut)

Run: python dashboard.py
Output: output/dashboard.html
"""

import json
import sqlite3
from collections import defaultdict
from pathlib import Path

DB_PATH   = Path("data/products.db")
OUT_PATH  = Path("output/dashboard.html")


def load_data() -> list[dict]:
    if not DB_PATH.exists():
        print("No database found. Run scraper.py first.")
        return []
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute("SELECT * FROM products").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def count_by(rows: list[dict], field: str) -> dict:
    counts = defaultdict(int)
    for r in rows:
        counts[r.get(field) or "Unknown"] += 1
    return dict(sorted(counts.items(), key=lambda x: -x[1]))


def certs_by_month_and_field(rows: list[dict], field: str) -> dict:
    """Returns {month: {field_value: count}}"""
    data = defaultdict(lambda: defaultdict(int))
    for r in rows:
        date = r.get("cert_date") or ""
        val  = r.get(field) or "Unknown"
        if len(date) >= 7:
            month = date[:7]   # YYYY-MM
            data[month][val] += 1
    return {m: dict(v) for m, v in sorted(data.items())}


def generate_dashboard(rows: list[dict]) -> str:
    total = len(rows)

    # Aggregations
    by_category   = count_by(rows, "category")
    by_company    = count_by(rows, "manufacturer")
    by_device     = count_by(rows, "device_type")
    tls_counts    = count_by(rows, "tls_tested")
    image_counts  = count_by(rows, "has_image")
    cdn_counts    = count_by(rows, "amazon_cdn_image")

    by_month_cat  = certs_by_month_and_field(rows, "category")
    by_month_co   = certs_by_month_and_field(rows, "manufacturer")

    # Top 20 for readability
    top_companies = dict(list(by_company.items())[:20])
    top_cat       = dict(list(by_category.items())[:15])

    months        = sorted(by_month_cat.keys())
    all_cats      = list(by_category.keys())[:12]
    all_cos       = list(by_company.keys())[:15]

    # Build chart series
    def monthly_series(monthly_data, keys):
        series = []
        for k in keys:
            series.append({
                "name": k,
                "data": [monthly_data.get(m, {}).get(k, 0) for m in months],
            })
        return series

    cat_series  = monthly_series(by_month_cat, all_cats)
    co_series   = monthly_series(by_month_co, all_cos)

    j = json.dumps

    html = f"""<!DOCTYPE html>
<html lang="en"><head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>CSA IoT — BetaDash</title>
<script src="https://cdn.jsdelivr.net/npm/apexcharts@3.49.0/dist/apexcharts.min.js"></script>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:system-ui,sans-serif;background:#f4f5f7;color:#1e293b;font-size:13px}}
.header{{background:#1e293b;color:#fff;padding:14px 24px;display:flex;align-items:center;gap:12px}}
.header h1{{font-size:18px;font-weight:600}}
.header .sub{{font-size:12px;color:#94a3b8;margin-top:2px}}
.grid{{display:grid;grid-template-columns:repeat(12,1fr);gap:12px;padding:16px}}
.card{{background:#fff;border-radius:8px;box-shadow:0 1px 3px rgba(0,0,0,.08);padding:14px;overflow:hidden}}
.card-title{{font-size:12px;font-weight:600;color:#475569;margin-bottom:10px;text-transform:uppercase;letter-spacing:.04em}}
.big-num{{font-size:52px;font-weight:700;color:#1e293b;line-height:1}}
.big-sub{{font-size:12px;color:#94a3b8;margin-top:6px}}
.span-12{{grid-column:span 12}}
.span-8{{grid-column:span 8}}
.span-6{{grid-column:span 6}}
.span-4{{grid-column:span 4}}
.span-3{{grid-column:span 3}}
.span-2{{grid-column:span 2}}
@media(max-width:900px){{.span-8,.span-6,.span-4,.span-3{{grid-column:span 12}}}}
</style>
</head><body>

<div class="header">
  <div>
    <h1>🌐 CSA IoT — BetaDash</h1>
    <div class="sub">Certification Product Database · {total:,} total records scraped</div>
  </div>
</div>

<div class="grid">

  <!-- Total -->
  <div class="card span-2">
    <div class="card-title">Total Items</div>
    <div class="big-num">{total:,}</div>
    <div class="big-sub">products in database</div>
  </div>

  <!-- TLS Donut -->
  <div class="card span-2">
    <div class="card-title">TLS / TRP Tested?</div>
    <div id="ch_tls"></div>
  </div>

  <!-- Images Donut -->
  <div class="card span-2">
    <div class="card-title">Devices with Images</div>
    <div id="ch_img"></div>
  </div>

  <!-- Types of products -->
  <div class="card span-6">
    <div class="card-title">Types of Products</div>
    <div id="ch_types"></div>
  </div>

  <!-- Certs per month by category -->
  <div class="card span-8">
    <div class="card-title">Certs per Month by Category</div>
    <div id="ch_month_cat"></div>
  </div>

  <!-- Certs by company donut -->
  <div class="card span-4">
    <div class="card-title">Certs by Company (top 20)</div>
    <div id="ch_co_donut"></div>
  </div>

  <!-- Certs per month by company -->
  <div class="card span-12">
    <div class="card-title">Certs per Month by Company (top 15)</div>
    <div id="ch_month_co"></div>
  </div>

</div>

<script>
const MONTHS = {j(months)};

// Shared options
function donut(id, labels, series, h=200) {{
  new ApexCharts(document.getElementById(id), {{
    chart:{{type:'donut',height:h,toolbar:{{show:false}}}},
    labels, series,
    legend:{{position:'right',fontSize:'11px'}},
    dataLabels:{{enabled:false}},
    plotOptions:{{pie:{{donut:{{size:'65%'}}}}}},
  }}).render();
}}

function stacked_bar(id, cats, series, h=280) {{
  new ApexCharts(document.getElementById(id), {{
    chart:{{type:'bar',height:h,stacked:true,toolbar:{{show:false}},zoom:{{enabled:false}}}},
    series,
    xaxis:{{categories:cats,labels:{{rotate:-45,style:{{fontSize:'10px'}}}}}},
    legend:{{position:'right',fontSize:'10px',height:h}},
    dataLabels:{{enabled:false}},
    stroke:{{width:0}},
    fill:{{opacity:1}},
  }}).render();
}}

// TLS Donut
donut('ch_tls',
  {j(list(tls_counts.keys()))},
  {j(list(tls_counts.values()))}, 160);

// Images Donut
donut('ch_img',
  {j(list(image_counts.keys()))},
  {j(list(image_counts.values()))}, 160);

// Types of products Donut
donut('ch_types',
  {j(list(by_device.keys())[:15])},
  {j(list(by_device.values())[:15])}, 220);

// Certs per month by category
stacked_bar('ch_month_cat', MONTHS, {j(cat_series)}, 300);

// Certs by company donut
donut('ch_co_donut',
  {j(list(top_companies.keys()))},
  {j(list(top_companies.values()))}, 320);

// Certs per month by company
stacked_bar('ch_month_co', MONTHS, {j(co_series)}, 320);
</script>
</body></html>"""
    return html


def run():
    Path("output").mkdir(exist_ok=True)
    rows = load_data()

    if not rows:
        print("No data found. Run scraper.py first.")
        return

    html = generate_dashboard(rows)
    OUT_PATH.write_text(html, encoding="utf-8")
    print(f"✅ Dashboard saved to {OUT_PATH}")
    print(f"   Open in browser: file://{OUT_PATH.resolve()}")
    print(f"   Total products: {len(rows):,}")


if __name__ == "__main__":
    run()

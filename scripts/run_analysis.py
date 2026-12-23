from __future__ import annotations

import json
import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
OUT_DIR = BASE_DIR / "outputs"
CHARTS_DIR = OUT_DIR / "charts"
DB_PATH = DATA_DIR / "ecommerce.db"


def generate_and_load_database(seed: int = 42, num_customers: int = 4000, num_orders: int = 24000) -> None:
    rng = random.Random(seed)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(DB_PATH)
    schema_sql = (BASE_DIR / "sql" / "01_schema.sql").read_text(encoding="utf-8")
    conn.executescript(schema_sql)

    regions = ["North", "South", "West", "East"]
    channels = ["Organic Search", "Paid Ads", "Referral", "Email", "Social"]
    start_date = date(2025, 1, 1)

    customers = []
    for cid in range(1, num_customers + 1):
        signup = start_date + timedelta(days=rng.randint(0, 360))
        customers.append((cid, signup.isoformat(), rng.choice(regions), rng.choice(channels)))

    categories = [
        ("Electronics", 120, 210),
        ("Home & Kitchen", 35, 78),
        ("Apparel", 18, 48),
        ("Health & Wellness", 22, 65),
        ("Office Supplies", 12, 34),
        ("Accessories", 10, 32),
    ]
    products = []
    pid = 1
    for cat, min_c, max_p in categories:
        for i in range(1, 16):
            cost = round(rng.uniform(min_c, min_c * 1.6), 2)
            price = round(cost * rng.uniform(1.35, 2.25), 2)
            products.append((pid, f"{cat} SKU-{i:02d}", cat, cost, price))
            pid += 1

    orders = []
    order_items = []
    item_id = 1
    statuses = ["Completed", "Completed", "Completed", "Completed", "Cancelled", "Returned"]
    cust_signup = {c[0]: date.fromisoformat(c[1]) for c in customers}

    for oid in range(1, num_orders + 1):
        cid = rng.randint(1, num_customers)
        min_d = cust_signup[cid]
        max_days = max(1, (date(2026, 6, 30) - min_d).days)
        odate = min_d + timedelta(days=rng.randint(0, max_days))
        status = rng.choice(statuses)
        discount = rng.choices([0.0, 0.05, 0.10, 0.15, 0.20], weights=[0.5, 0.2, 0.15, 0.1, 0.05])[0]
        orders.append((oid, cid, odate.isoformat(), status, discount))

        for _ in range(rng.randint(1, 3)):
            prod = rng.choice(products)
            qty = rng.randint(1, 4)
            net_rev = round(prod[4] * qty * (1.0 - discount), 2)
            cogs = round(prod[3] * qty, 2)
            order_items.append((item_id, oid, prod[0], qty, net_rev, cogs))
            item_id += 1

    conn.executemany("INSERT INTO customers VALUES (?, ?, ?, ?)", customers)
    conn.executemany("INSERT INTO products VALUES (?, ?, ?, ?, ?)", products)
    conn.executemany("INSERT INTO orders VALUES (?, ?, ?, ?, ?)", orders)
    conn.executemany("INSERT INTO order_items VALUES (?, ?, ?, ?, ?, ?)", order_items)
    conn.commit()
    conn.close()
    print(f"[Project 1] Loaded {len(customers):,} customers, {len(orders):,} orders, {len(order_items):,} order_items into {DB_PATH.name}")


def run_analytics() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(DB_PATH)
    queries_raw = (BASE_DIR / "sql" / "02_analytics_queries.sql").read_text(encoding="utf-8")
    statements = [q.strip() for q in queries_raw.split(";") if q.strip() and "SELECT" in q.upper()]

    monthly_df = pd.read_sql_query(statements[0], conn)
    rfm_df = pd.read_sql_query(statements[1], conn)
    cat_df = pd.read_sql_query(statements[2], conn)

    # Cohort retention calculation
    cohort_sql = """
        WITH first_order AS (
            SELECT customer_id, MIN(SUBSTR(order_date, 1, 7)) AS cohort_month
            FROM orders WHERE status = 'Completed'
            GROUP BY customer_id
        ),
        activity AS (
            SELECT DISTINCT o.customer_id, f.cohort_month, SUBSTR(o.order_date, 1, 7) AS order_month
            FROM orders o
            JOIN first_order f ON o.customer_id = f.customer_id
            WHERE o.status = 'Completed'
        )
        SELECT cohort_month, order_month, COUNT(DISTINCT customer_id) AS active_users
        FROM activity
        GROUP BY cohort_month, order_month
        ORDER BY cohort_month, order_month;
    """
    cohort_raw = pd.read_sql_query(cohort_sql, conn)
    conn.close()

    # Export CSVs
    monthly_df.to_csv(OUT_DIR / "monthly_kpis.csv", index=False)
    rfm_df.to_csv(OUT_DIR / "rfm_segments.csv", index=False)
    cat_df.to_csv(OUT_DIR / "category_margin.csv", index=False)
    cohort_raw.to_csv(OUT_DIR / "cohort_retention.csv", index=False)

    # Chart 1: Monthly Revenue & Gross Margin %
    fig, ax1 = plt.subplots(figsize=(10, 4.8))
    ax1.bar(monthly_df["order_month"], monthly_df["total_revenue"] / 1000.0, color="#2563eb", alpha=0.85, label="Revenue ($K)")
    ax1.set_ylabel("Revenue ($ Thousands)", color="#1e3a8a", fontweight="bold")
    ax1.tick_params(axis="x", rotation=45)
    ax2 = ax1.twinx()
    ax2.plot(monthly_df["order_month"], monthly_df["gross_margin_pct"], color="#10b981", marker="o", linewidth=2.2, label="Gross Margin %")
    ax2.set_ylabel("Gross Margin (%)", color="#065f46", fontweight="bold")
    ax2.set_ylim(25, 60)
    plt.title("Monthly E-Commerce Revenue & Gross Margin Trend", fontsize=13, fontweight="bold")
    plt.tight_layout()
    plt.savefig(CHARTS_DIR / "monthly_revenue_margin.png", dpi=150)
    plt.close()

    # Chart 2: RFM Segment Revenue
    fig, ax = plt.subplots(figsize=(8.5, 4.5))
    ax.barh(rfm_df["rfm_segment"][::-1], rfm_df["segment_revenue"][::-1] / 1000.0, color="#0f766e")
    ax.set_xlabel("Total Revenue ($ Thousands)", fontweight="bold")
    ax.set_title("Customer Revenue by RFM Segment", fontsize=13, fontweight="bold")
    plt.tight_layout()
    plt.savefig(CHARTS_DIR / "rfm_segments.png", dpi=150)
    plt.close()

    # Interactive HTML Dashboard
    total_rev = float(monthly_df["total_revenue"].sum())
    total_margin = float(monthly_df["gross_margin"].sum())
    total_orders = int(monthly_df["total_orders"].sum())
    avg_margin_pct = round((total_margin / total_rev) * 100.0, 2) if total_rev else 0.0
    avg_aov = round(total_rev / total_orders, 2) if total_orders else 0.0

    html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>E-Commerce Revenue, Cohort & RFM Executive Dashboard</title>
  <style>
    body {{ font-family: system-ui, sans-serif; margin: 0; background: #f8fafc; color: #0f172a; padding: 28px; }}
    .wrap {{ max-width: 1100px; margin: 0 auto; }}
    h1 {{ margin: 0 0 6px; font-size: 26px; }}
    .sub {{ color: #475569; margin: 0 0 22px; }}
    .kpis {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin-bottom: 24px; }}
    .card {{ background: #fff; border: 1px solid #e2e8f0; border-radius: 12px; padding: 18px; }}
    .label {{ font-size: 12px; color: #64748b; text-transform: uppercase; letter-spacing: .04em; }}
    .val {{ font-size: 24px; font-weight: 700; margin-top: 6px; color: #0f172a; }}
    .grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 18px; margin-bottom: 22px; }}
    img {{ width: 100%; border-radius: 8px; border: 1px solid #e2e8f0; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
    th, td {{ text-align: left; padding: 10px 12px; border-bottom: 1px solid #f1f5f9; }}
    th {{ background: #f1f5f9; font-size: 12px; color: #475569; }}
  </style>
</head>
<body>
  <div class="wrap">
    <h1>E-Commerce Revenue, Cohort & RFM Executive Dashboard</h1>
    <p class="sub">SQL Analytics (CTEs, Window Functions, RFM Segmentation) + Automated KPI Reporting</p>
    <div class="kpis">
      <div class="card"><div class="label">Total Net Revenue</div><div class="val">${total_rev:,.0f}</div></div>
      <div class="card"><div class="label">Gross Margin</div><div class="val">${total_margin:,.0f} ({avg_margin_pct}%)</div></div>
      <div class="card"><div class="label">Completed Orders</div><div class="val">{total_orders:,}</div></div>
      <div class="card"><div class="label">Average Order Value</div><div class="val">${avg_aov:,.2f}</div></div>
    </div>
    <div class="grid">
      <div class="card"><h3>Monthly Revenue & Margin Trend</h3><img src="charts/monthly_revenue_margin.png" alt="Monthly Trend"/></div>
      <div class="card"><h3>RFM Customer Segment Value</h3><img src="charts/rfm_segments.png" alt="RFM Segments"/></div>
    </div>
    <div class="card">
      <h3>Category Performance & Margin Ranking</h3>
      <table>
        <thead><tr><th>Rank</th><th>Category</th><th>Orders</th><th>Units</th><th>Revenue</th><th>Gross Margin</th><th>Margin %</th></tr></thead>
        <tbody>
          {''.join(f"<tr><td>#{int(r.revenue_rank)}</td><td><strong>{r.category}</strong></td><td>{int(r.orders_count):,}</td><td>{int(r.units_sold):,}</td><td>${r.total_revenue:,.2f}</td><td>${r.gross_margin:,.2f}</td><td>{r.margin_pct}%</td></tr>" for r in cat_df.itertuples())}
        </tbody>
      </table>
    </div>
  </div>
</body>
</html>"""
    (OUT_DIR / "executive_dashboard.html").write_text(html, encoding="utf-8")

    summary = {
        "total_revenue": round(total_rev, 2),
        "total_margin": round(total_margin, 2),
        "avg_margin_pct": avg_margin_pct,
        "completed_orders": total_orders,
        "avg_aov": avg_aov,
        "top_category": str(cat_df.iloc[0]["category"]),
        "champions_count": int(rfm_df.loc[rfm_df["rfm_segment"] == "Champions", "customer_count"].sum()),
    }
    (OUT_DIR / "summary_metrics.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"[Project 1] Analysis complete! Summary: {summary}")


if __name__ == "__main__":
    generate_and_load_database()
    run_analytics()

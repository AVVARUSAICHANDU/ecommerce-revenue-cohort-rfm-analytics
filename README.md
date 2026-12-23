# E-Commerce Revenue, Cohort Retention & RFM Analytics

End-to-end **SQL + Python + Executive Dashboard** analytics project analyzing multi-table transactional e-commerce data (`customers`, `products`, `orders`, `order_items`) using advanced SQL **CTEs, Window Functions (`LAG`, `RANK`, `NTILE`), Cohort Retention**, and **RFM Customer Segmentation**.

## Business Problem
Leadership sees steady order volume but lacks visibility into which customer segments drive repeat revenue, which product categories carry the strongest gross margin, and how monthly revenue fluctuates over time.

## Tech Stack
- **SQL (PostgreSQL / SQLite):** Normalized 4-table schema, CTEs, `LAG()` MoM growth, `NTILE(4)` RFM scoring, `RANK()` category performance
- **Python:** Pandas, NumPy, Matplotlib for automated reporting & visual charts
- **BI / Reporting:** Interactive HTML Executive Dashboard + clean CSV exports ready for Power BI / Tableau

## Quick Start
```bash
pip install -r requirements.txt
python scripts/run_analysis.py
```
Then double-click `outputs/executive_dashboard.html` in your browser to view the interactive dashboard!

## Key Deliverables Generated
- `sql/01_schema.sql` & `sql/02_analytics_queries.sql` — Production analytical SQL queries
- `outputs/monthly_kpis.csv`, `outputs/rfm_segments.csv`, `outputs/category_margin.csv`, `outputs/cohort_retention.csv`
- `outputs/charts/monthly_revenue_margin.png` & `outputs/charts/rfm_segments.png`
- `outputs/executive_dashboard.html` — Executive visual report

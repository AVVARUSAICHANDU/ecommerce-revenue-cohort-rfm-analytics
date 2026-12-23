-- =============================================================================
-- 1. MONTHLY REVENUE, ORDERS, AOV, GROSS MARGIN % & MoM GROWTH (CTE + LAG)
-- =============================================================================
WITH monthly_base AS (
    SELECT
        SUBSTR(o.order_date, 1, 7) AS order_month,
        COUNT(DISTINCT o.order_id) AS total_orders,
        COUNT(DISTINCT o.customer_id) AS active_customers,
        ROUND(SUM(oi.net_revenue), 2) AS total_revenue,
        ROUND(SUM(oi.cogs), 2) AS total_cogs,
        ROUND(SUM(oi.net_revenue - oi.cogs), 2) AS gross_margin
    FROM orders o
    JOIN order_items oi ON o.order_id = oi.order_id
    WHERE o.status = 'Completed'
    GROUP BY SUBSTR(o.order_date, 1, 7)
)
SELECT
    order_month,
    total_orders,
    active_customers,
    total_revenue,
    gross_margin,
    ROUND((gross_margin * 100.0) / NULLIF(total_revenue, 0), 2) AS gross_margin_pct,
    ROUND(total_revenue / NULLIF(total_orders, 0), 2) AS aov,
    ROUND(
        ((total_revenue - LAG(total_revenue) OVER (ORDER BY order_month)) * 100.0)
        / NULLIF(LAG(total_revenue) OVER (ORDER BY order_month), 0),
        2
    ) AS mom_revenue_growth_pct
FROM monthly_base
ORDER BY order_month;

-- =============================================================================
-- 2. RFM (RECENCY, FREQUENCY, MONETARY) CUSTOMER SEGMENTATION (NTILE)
-- =============================================================================
WITH ref_date AS (
    SELECT MAX(order_date) AS max_date FROM orders WHERE status = 'Completed'
),
customer_metrics AS (
    SELECT
        o.customer_id,
        CAST(JULIANDAY((SELECT max_date FROM ref_date)) - JULIANDAY(MAX(o.order_date)) AS INTEGER) AS recency_days,
        COUNT(DISTINCT o.order_id) AS frequency,
        ROUND(SUM(oi.net_revenue), 2) AS monetary
    FROM orders o
    JOIN order_items oi ON o.order_id = oi.order_id
    WHERE o.status = 'Completed'
    GROUP BY o.customer_id
),
rfm_scores AS (
    SELECT
        customer_id,
        recency_days,
        frequency,
        monetary,
        NTILE(4) OVER (ORDER BY recency_days DESC) AS r_score,
        NTILE(4) OVER (ORDER BY frequency ASC) AS f_score,
        NTILE(4) OVER (ORDER BY monetary ASC) AS m_score
    FROM customer_metrics
),
segmented AS (
    SELECT
        *,
        CASE
            WHEN r_score >= 3 AND f_score >= 3 AND m_score >= 3 THEN 'Champions'
            WHEN r_score >= 3 AND f_score >= 2 THEN 'Loyal Customers'
            WHEN r_score <= 2 AND f_score >= 3 THEN 'At-Risk High Value'
            WHEN r_score = 1 AND f_score <= 2 THEN 'Hibernating / Churned'
            ELSE 'Potential Loyalists'
        END AS rfm_segment
    FROM rfm_scores
)
SELECT
    rfm_segment,
    COUNT(*) AS customer_count,
    ROUND(AVG(recency_days), 1) AS avg_recency_days,
    ROUND(AVG(frequency), 2) AS avg_orders,
    ROUND(SUM(monetary), 2) AS segment_revenue
FROM segmented
GROUP BY rfm_segment
ORDER BY segment_revenue DESC;

-- =============================================================================
-- 3. PRODUCT CATEGORY MARGIN & RANKING (WINDOW RANK)
-- =============================================================================
WITH cat_perf AS (
    SELECT
        p.category,
        COUNT(DISTINCT oi.order_id) AS orders_count,
        SUM(oi.quantity) AS units_sold,
        ROUND(SUM(oi.net_revenue), 2) AS total_revenue,
        ROUND(SUM(oi.net_revenue - oi.cogs), 2) AS gross_margin,
        ROUND((SUM(oi.net_revenue - oi.cogs) * 100.0) / NULLIF(SUM(oi.net_revenue), 0), 2) AS margin_pct
    FROM order_items oi
    JOIN orders o ON oi.order_id = o.order_id
    JOIN products p ON oi.product_id = p.product_id
    WHERE o.status = 'Completed'
    GROUP BY p.category
)
SELECT
    RANK() OVER (ORDER BY total_revenue DESC) AS revenue_rank,
    category,
    orders_count,
    units_sold,
    total_revenue,
    gross_margin,
    margin_pct
FROM cat_perf
ORDER BY revenue_rank;

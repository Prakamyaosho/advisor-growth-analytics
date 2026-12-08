-- KPI queries (run against advisor_analytics.db)

-- 1) Overall activation & conversion
SELECT
    COUNT(DISTINCT advisor_id) AS total_advisors,
    COUNT(DISTINCT CASE WHEN policies_sold > 0 THEN advisor_id END) AS active_advisors,
    ROUND(1.0 * COUNT(DISTINCT CASE WHEN policies_sold > 0 THEN advisor_id END) / COUNT(DISTINCT advisor_id), 4) AS activation_rate,
    SUM(policies_sold) AS total_policies,
    ROUND(SUM(premium_amount), 2) AS total_premium
FROM policies;

-- 2) Funnel drop-off by month (leads -> quotes -> policies)
SELECT
    a.month,
    SUM(a.leads_assigned) AS leads_assigned,
    SUM(a.quotes_shared) AS quotes_shared,
    SUM(a.followups) AS followups,
    SUM(p.policies_sold) AS policies_sold,
    ROUND(1.0 * SUM(a.quotes_shared) / NULLIF(SUM(a.leads_assigned), 0), 4) AS lead_to_quote_rate,
    ROUND(1.0 * SUM(p.policies_sold) / NULLIF(SUM(a.quotes_shared), 0), 4) AS quote_to_policy_rate
FROM activity_logs a
LEFT JOIN policies p
  ON a.advisor_id = p.advisor_id AND a.month = p.month
GROUP BY a.month
ORDER BY a.month;

-- 3) Revenue by region and city tier
SELECT
    ad.region,
    ad.city_tier,
    COUNT(DISTINCT ad.advisor_id) AS advisors,
    SUM(p.policies_sold) AS policies_sold,
    ROUND(SUM(p.premium_amount), 2) AS premium_amount,
    ROUND(AVG(p.premium_amount), 2) AS avg_premium_per_record
FROM advisors ad
JOIN policies p ON ad.advisor_id = p.advisor_id
GROUP BY ad.region, ad.city_tier
ORDER BY premium_amount DESC;

-- 4) Advisor performance segments (simple rule-based view)
WITH advisor_perf AS (
    SELECT
        advisor_id,
        SUM(policies_sold) AS policies_sold,
        SUM(premium_amount) AS premium_amount
    FROM policies
    GROUP BY advisor_id
)
SELECT
    CASE
        WHEN policies_sold >= 6 THEN 'Top performer'
        WHEN policies_sold BETWEEN 2 AND 5 THEN 'Growing'
        WHEN policies_sold = 1 THEN 'Low active'
        ELSE 'Dormant'
    END AS segment,
    COUNT(*) AS advisors,
    ROUND(SUM(premium_amount), 2) AS premium_amount,
    ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM advisor_perf), 2) AS pct_advisors
FROM advisor_perf
GROUP BY segment
ORDER BY premium_amount DESC;

-- 5) Campaign response vs conversion
SELECT
    c.campaign_type,
    SUM(c.touches) AS touches,
    SUM(c.responded) AS responses,
    ROUND(1.0 * SUM(c.responded) / NULLIF(SUM(c.touches), 0), 4) AS response_rate,
    ROUND(SUM(p.premium_amount), 2) AS premium_amount
FROM campaign_touches c
LEFT JOIN policies p
  ON c.advisor_id = p.advisor_id AND c.month = p.month
GROUP BY c.campaign_type
ORDER BY premium_amount DESC;

-- 6) High-potential but under-activated advisors (prioritization list)
WITH perf AS (
    SELECT
        a.advisor_id,
        ad.region,
        ad.city_tier,
        ad.tenure_months,
        SUM(a.logins) AS logins,
        SUM(a.training_hours) AS training_hours,
        SUM(a.leads_assigned) AS leads_assigned,
        SUM(a.quotes_shared) AS quotes_shared,
        SUM(a.followups) AS followups,
        SUM(p.policies_sold) AS policies_sold,
        SUM(p.premium_amount) AS premium_amount
    FROM activity_logs a
    JOIN advisors ad ON a.advisor_id = ad.advisor_id
    JOIN policies p ON p.advisor_id = a.advisor_id AND p.month = a.month
    GROUP BY a.advisor_id, ad.region, ad.city_tier, ad.tenure_months
)
SELECT *
FROM perf
WHERE leads_assigned >= 20 AND policies_sold <= 1 AND followups >= 10
ORDER BY leads_assigned DESC, quotes_shared DESC
LIMIT 50;

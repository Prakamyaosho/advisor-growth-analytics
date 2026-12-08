# Executive Summary — Advisor Growth Analytics

**Role-fit context:** Consulting-style Insights & Analytics case study (Python + SQL) demonstrating structured problem-solving, KPI design, segmentation, and interpretable propensity modeling.

## Business question
A distributor channel has 5,000+ advisors, but activation and premium conversion are uneven. Leadership asked:
1. Where is the funnel leaking?
2. Which advisors should be prioritized?
3. What actions can improve conversion and revenue?

## Data (synthetic)
- 5,200 advisors across regions/city tiers/channels (6 monthly snapshots, Jul–Dec 2025).
- Tables: `advisors`, `activity_logs`, `campaign_touches`, `policies` (see `sql/01_schema.sql`).
- *Synthetic data generated for demonstration; no proprietary/employer data.*

## Approach
- **SQL KPI layer:** activation, lead→quote→policy funnel, region/tier revenue, campaign response, prioritization list (`sql/02_kpi_queries.sql`).
- **Python analysis:** EDA + behavioral segmentation (KMeans) + interpretable conversion propensity (Logistic Regression) + decile lift (`src/run_analysis.py`).
- **Reproducible:** `python src/generate_synthetic_data.py && python src/run_analysis.py`.

## Key findings (from model run on synthetic data)
- **Funnel drop-off:** The largest leak occurs between quotes and policy conversion, indicating follow-up quality/targeting opportunity (see `reports/figures/funnel_trend.png`).
- **Segment concentration:** A small “Top Performers” segment contributes a disproportionate share of premium, while a “High Potential (Nurture)” segment shows strong activity/leads but lower conversion (see `reports/figures/revenue_by_segment.png`).
- **Conversion drivers:** Follow-ups, quotes shared, training hours, and campaign responses are positive drivers of conversion propensity; low engagement signals lower likelihood (see `reports/figures/propensity_drivers.png`).
- **Targeting lift:** Prioritizing the top 20% advisors by propensity score captures materially higher conversion than baseline (see `reports/figures/decile_lift.png` and `reports/model_metrics.json`).

## Recommendations
1. **Prioritize top-propensity, high-lead/low-conversion advisors** for RM outreach (use `reports/priority_advisors.csv` as the action list).
2. **Improve quote-to-policy conversion** with structured follow-up playbooks and nudges triggered after quote share (WhatsApp/RM call within 24–48 hrs).
3. **Targeted enablement:** assign training to “High Potential (Nurture)” segment; track weekly activation and conversion KPIs.
4. **Measure impact:** A/B test outreach on top-propensity deciles; track incremental conversion, premium, and cost per converted advisor.

## Assumptions & limitations
- Original/real company data could not be used due to existing company policies and confidentiality constraints; this analysis uses fully synthetic, patterned data for demonstration only.
- Logistic regression used for interpretability (client-friendly). Production would require time-based validation, leakage checks, calibration, and CRM integration.

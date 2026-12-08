# Advisor Growth Analytics (Python + SQL)

A consulting-style commercial analytics case study: **segment advisors, identify conversion drivers, and prioritize outreach** to improve activation and revenue.

> **Note:** Uses fully synthetic data. No proprietary/employer data.

## Business problem
A health-insurance distributor channel has 5,000+ advisors, but activation and revenue are uneven. Leadership needs to answer:
- Which advisors should we prioritize?
- What behaviors drive policy conversion?
- Where are funnel drop-offs happening?
- What is the expected impact of focusing on high-propensity advisors?

## Approach
1. **Data (SQL + Python):** synthetic advisor, activity, campaign-touch, and policy/revenue tables.
2. **KPI layer (SQL):** activation rate, funnel drop-off, segment revenue, monthly trend, cohort view.
3. **Analysis (Python):**
   - Exploratory data analysis (EDA)
   - RFM-style / behavioral segmentation (KMeans)
   - Interpretable propensity model (Logistic Regression) to score conversion likelihood
   - Lift/targeting view: "top 20% by propensity" vs baseline
4. **Recommendation:** client-ready executive summary with actions and expected impact.

## Key outputs
- `sql/01_schema.sql` — schema definition
- `sql/02_kpi_queries.sql` — business KPI queries
- `src/generate_synthetic_data.py` — generates reproducible synthetic data
- `src/run_analysis.py` — end-to-end analysis (KPIs + segmentation + propensity + charts)
- `reports/executive_summary.md` — insight-to-action summary
- `reports/figures/` — charts exported by the analysis script

## Repo structure
```text
advisor-growth-analytics/
├── README.md
├── requirements.txt
├── .gitignore
├── data/
│   └── sample/                 # optional sample CSVs
├── sql/
│   ├── 01_schema.sql
│   └── 02_kpi_queries.sql
├── src/
│   ├── generate_synthetic_data.py
│   └── run_analysis.py
└── reports/
    ├── executive_summary.md
    └── figures/
```

## How to run
```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 1) Generate synthetic data
python src/generate_synthetic_data.py

# 2) Run analysis (creates SQLite DB, runs SQL KPIs, trains model, exports charts)
python src/run_analysis.py
```

Outputs:
- `data/generated/*.csv`
- `data/advisor_analytics.db`
- `reports/figures/*.png`
- `reports/model_metrics.json`

## Methods (why these choices)
- **Logistic Regression** for propensity: interpretable coefficients for client decision-making.
- **KMeans segmentation**: simple, explainable behavioral groups for prioritization.
- **SQL KPIs**: transparent metric definitions that business teams can audit.

## Assumptions & limitations
- Original/real company data could not be used due to existing company policies and confidentiality constraints; this project uses fully synthetic, patterned data for demonstration only.
- Propensity model is illustrative (not production-grade).
- Real deployment would require leakage checks, time-based validation, and CRM/ops integration.

## Next steps
- Add time-based train/test split and calibration.
- Add uplift modeling / treatment-control experiment design.
- Build a small Streamlit dashboard for segment drill-down.
- Add cost/ROI scenario for outreach budget allocation.

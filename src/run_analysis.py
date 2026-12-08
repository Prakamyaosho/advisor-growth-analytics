"""End-to-end analysis for advisor growth case study.

- Loads generated CSVs into SQLite
- Runs KPI SQL queries
- Builds segmentation + propensity model
- Exports charts and metrics

Synthetic data only.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.cluster import KMeans
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data" / "generated"
DB_PATH = ROOT / "data" / "advisor_analytics.db"
REPORTS = ROOT / "reports"
FIGS = REPORTS / "figures"
SQL_DIR = ROOT / "sql"


def load_to_sqlite() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()
    conn = sqlite3.connect(DB_PATH)
    for name in ["advisors", "activity_logs", "campaign_touches", "policies"]:
        df = pd.read_csv(DATA_DIR / f"{name}.csv")
        df.to_sql(name, conn, index=False)
    return conn


def run_sql_kpis(conn: sqlite3.Connection) -> dict:
    # read and split queries by semicolon (simple), ignoring leading comment lines
    sql_text = (SQL_DIR / "02_kpi_queries.sql").read_text()
    raw_blocks = [b.strip() for b in sql_text.split(";") if b.strip()]
    blocks = []
    for b in raw_blocks:
        lines = [line for line in b.splitlines() if not line.strip().startswith("--")]
        stmt = "\n".join(lines).strip()
        if stmt.lower().startswith(("select", "with")):
            blocks.append(stmt)
    results = {}
    names = [
        "overall",
        "funnel_monthly",
        "region_tier",
        "rule_segments",
        "campaign_perf",
        "priority_list",
    ]
    for name, q in zip(names, blocks):
        results[name] = pd.read_sql_query(q, conn)
    if len(results) != len(names):
        raise RuntimeError(f"Expected {len(names)} KPI queries, parsed {len(results)}")
    return results


def build_features(conn: sqlite3.Connection) -> pd.DataFrame:
    q = """
    WITH act AS (
        SELECT
            advisor_id,
            SUM(logins) AS logins,
            SUM(training_hours) AS training_hours,
            SUM(leads_assigned) AS leads_assigned,
            SUM(quotes_shared) AS quotes_shared,
            SUM(followups) AS followups
        FROM activity_logs
        GROUP BY advisor_id
    ),
    camp AS (
        SELECT
            advisor_id,
            SUM(touches) AS campaign_touches,
            SUM(responded) AS campaign_responses
        FROM campaign_touches
        GROUP BY advisor_id
    ),
    pol AS (
        SELECT
            advisor_id,
            SUM(policies_sold) AS policies_sold,
            SUM(premium_amount) AS premium_amount,
            MAX(converted) AS ever_converted,
            SUM(converted) AS converted_months
        FROM policies
        GROUP BY advisor_id
    )
    SELECT
        a.advisor_id, a.region, a.city_tier, a.tenure_months, a.certification_level, a.channel,
        COALESCE(act.logins,0) AS logins,
        COALESCE(act.training_hours,0) AS training_hours,
        COALESCE(act.leads_assigned,0) AS leads_assigned,
        COALESCE(act.quotes_shared,0) AS quotes_shared,
        COALESCE(act.followups,0) AS followups,
        COALESCE(camp.campaign_touches,0) AS campaign_touches,
        COALESCE(camp.campaign_responses,0) AS campaign_responses,
        COALESCE(pol.policies_sold,0) AS policies_sold,
        COALESCE(pol.premium_amount,0) AS premium_amount,
        COALESCE(pol.ever_converted,0) AS ever_converted,
        COALESCE(pol.converted_months,0) AS converted_months
    FROM advisors a
    LEFT JOIN act ON a.advisor_id = act.advisor_id
    LEFT JOIN camp ON a.advisor_id = camp.advisor_id
    LEFT JOIN pol ON a.advisor_id = pol.advisor_id
    """
    df = pd.read_sql_query(q, conn)
    # derived rates
    df["quote_rate"] = df["quotes_shared"] / df["leads_assigned"].replace(0, np.nan)
    df["followup_rate"] = df["followups"] / df["leads_assigned"].replace(0, np.nan)
    df["campaign_response_rate"] = df["campaign_responses"] / df["campaign_touches"].replace(0, np.nan)
    df = df.fillna(0)
    return df


def segment_advisors(df: pd.DataFrame) -> pd.DataFrame:
    feat_cols = ["logins", "training_hours", "leads_assigned", "quotes_shared", "followups", "premium_amount", "policies_sold"]
    X = df[feat_cols].copy()
    scaler = StandardScaler()
    Xs = scaler.fit_transform(X)
    km = KMeans(n_clusters=4, random_state=42, n_init=10)
    df = df.copy()
    df["segment_id"] = km.fit_predict(Xs)

    # label segments by business meaning (based on mean performance)
    profile = df.groupby("segment_id")[["policies_sold", "premium_amount", "leads_assigned", "followups"]].mean()
    # rank by premium
    order = profile["premium_amount"].sort_values(ascending=False).index.tolist()
    labels = {}
    for rank, seg in enumerate(order):
        if rank == 0:
            labels[seg] = "Top Performers"
        elif rank == 1:
            labels[seg] = "High Potential (Nurture)"
        elif rank == 2:
            labels[seg] = "Emerging / Low Activity"
        else:
            labels[seg] = "Dormant"
    df["segment"] = df["segment_id"].map(labels)
    return df


def train_propensity(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    df = df.copy()
    y = df["ever_converted"].astype(int)
    feature_cols = [
        "tenure_months", "logins", "training_hours", "leads_assigned", "quotes_shared",
        "followups", "campaign_touches", "campaign_responses", "quote_rate", "followup_rate", "campaign_response_rate"
    ]
    # one-hot categoricals
    X = pd.get_dummies(df[feature_cols + ["region", "city_tier", "certification_level", "channel"]], drop_first=True)
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.25, random_state=42, stratify=y)

    scaler = StandardScaler()
    X_train_s = scaler.fit_transform(X_train)
    X_test_s = scaler.transform(X_test)

    model = LogisticRegression(max_iter=1000, class_weight="balanced")
    model.fit(X_train_s, y_train)

    proba = model.predict_proba(X_test_s)[:, 1]
    pred = (proba >= 0.5).astype(int)

    # full scoring
    X_all_s = scaler.transform(X)
    df["propensity_score"] = model.predict_proba(X_all_s)[:, 1]

    fpr, tpr, _ = roc_curve(y_test, proba)
    auc = roc_auc_score(y_test, proba)

    # lift: top 20%
    scored = df[["advisor_id", "ever_converted", "propensity_score", "premium_amount", "policies_sold"]].copy()
    scored = scored.sort_values("propensity_score", ascending=False)
    top_n = max(1, int(len(scored) * 0.2))
    top = scored.head(top_n)
    base_rate = scored["ever_converted"].mean()
    top_rate = top["ever_converted"].mean()
    lift = (top_rate / base_rate) if base_rate > 0 else None

    metrics = {
        "auc": float(auc),
        "baseline_conversion_rate": float(base_rate),
        "top20_conversion_rate": float(top_rate),
        "top20_lift_vs_baseline": float(lift) if lift else None,
        "test_size": int(len(y_test)),
        "classification_report": classification_report(y_test, pred, output_dict=True),
        "confusion_matrix": confusion_matrix(y_test, pred).tolist(),
        "feature_importance": (
            pd.DataFrame({"feature": X.columns, "coefficient": model.coef_[0]})
            .assign(abs_coef=lambda d: d["coefficient"].abs())
            .sort_values("abs_coef", ascending=False)
            .head(15)
            .drop(columns=["abs_coef"])
            .to_dict(orient="records")
        ),
        "roc_curve": {"fpr": fpr[:200].tolist(), "tpr": tpr[:200].tolist()},
    }
    return df, metrics


def make_charts(kpis: dict, df: pd.DataFrame, metrics: dict) -> None:
    FIGS.mkdir(parents=True, exist_ok=True)
    sns.set_theme(style="whitegrid")

    # 1. Funnel
    f = kpis["funnel_monthly"].copy()
    plt.figure(figsize=(9, 5))
    plt.plot(f["month"], f["leads_assigned"], marker="o", label="Leads")
    plt.plot(f["month"], f["quotes_shared"], marker="o", label="Quotes")
    plt.plot(f["month"], f["policies_sold"], marker="o", label="Policies")
    plt.title("Monthly Funnel: Leads → Quotes → Policies")
    plt.xticks(rotation=30)
    plt.legend()
    plt.tight_layout()
    plt.savefig(FIGS / "funnel_trend.png", dpi=160)
    plt.close()

    # 2. Revenue by segment
    seg = df.groupby("segment", as_index=False)["premium_amount"].sum().sort_values("premium_amount", ascending=False)
    plt.figure(figsize=(8, 4.5))
    sns.barplot(data=seg, x="premium_amount", y="segment", color="#2a6f97")
    plt.title("Total Premium by Advisor Segment")
    plt.xlabel("Premium Amount (INR)")
    plt.ylabel("")
    plt.tight_layout()
    plt.savefig(FIGS / "revenue_by_segment.png", dpi=160)
    plt.close()

    # 3. Feature importance
    fi = pd.DataFrame(metrics["feature_importance"]).head(10).sort_values("coefficient")
    plt.figure(figsize=(8, 5))
    colors = ["#c0392b" if v < 0 else "#2e7d32" for v in fi["coefficient"]]
    plt.barh(fi["feature"], fi["coefficient"], color=colors)
    plt.title("Top Drivers of Conversion Propensity (LogReg Coefficients)")
    plt.xlabel("Coefficient (directional impact)")
    plt.tight_layout()
    plt.savefig(FIGS / "propensity_drivers.png", dpi=160)
    plt.close()

    # 4. ROC
    roc = metrics["roc_curve"]
    plt.figure(figsize=(5.5, 5))
    plt.plot(roc["fpr"], roc["tpr"], label=f"AUC = {metrics['auc']:.3f}")
    plt.plot([0, 1], [0, 1], "--", color="gray")
    plt.title("Propensity Model ROC Curve")
    plt.xlabel("False Positive Rate")
    plt.ylabel("True Positive Rate")
    plt.legend()
    plt.tight_layout()
    plt.savefig(FIGS / "roc_curve.png", dpi=160)
    plt.close()

    # 5. Decile lift
    scored = df[["ever_converted", "propensity_score"]].copy().sort_values("propensity_score", ascending=False)
    scored["decile"] = pd.qcut(scored["propensity_score"], 10, labels=False, duplicates="drop")
    lift = scored.groupby("decile", as_index=False)["ever_converted"].mean()
    lift["decile"] = lift["decile"] + 1
    plt.figure(figsize=(8, 4.5))
    sns.barplot(data=lift, x="decile", y="ever_converted", color="#6a4c93")
    plt.axhline(scored["ever_converted"].mean(), color="red", linestyle="--", label="Baseline rate")
    plt.title("Conversion Rate by Propensity Decile")
    plt.xlabel("Decile (1 = lowest propensity, 10 = highest)")
    plt.ylabel("Conversion Rate")
    plt.legend()
    plt.tight_layout()
    plt.savefig(FIGS / "decile_lift.png", dpi=160)
    plt.close()


def main() -> None:
    if not DATA_DIR.exists() or not (DATA_DIR / "advisors.csv").exists():
        raise SystemExit("Missing generated data. Run: python src/generate_synthetic_data.py")

    FIGS.mkdir(parents=True, exist_ok=True)
    conn = load_to_sqlite()
    kpis = run_sql_kpis(conn)
    df = build_features(conn)
    df = segment_advisors(df)
    df, metrics = train_propensity(df)

    # Save outputs
    df.to_csv(REPORTS / "advisor_scored.csv", index=False)
    kpis["priority_list"].head(100).to_csv(REPORTS / "priority_advisors.csv", index=False)
    (REPORTS / "model_metrics.json").write_text(json.dumps(metrics, indent=2))
    make_charts(kpis, df, metrics)

    # print summary
    overall = kpis["overall"].iloc[0].to_dict()
    print("=== Overall ===")
    print(overall)
    print("=== Model ===")
    print({k: metrics[k] for k in ["auc", "baseline_conversion_rate", "top20_conversion_rate", "top20_lift_vs_baseline"]})
    print(f"Outputs saved to {REPORTS}")


if __name__ == "__main__":
    main()

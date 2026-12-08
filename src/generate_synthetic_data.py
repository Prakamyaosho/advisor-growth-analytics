"""Generate synthetic advisor/channel data for the analytics case study.

No real or proprietary data is used.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from pathlib import Path

RANDOM_SEED = 42
N_ADVISORS = 5200
MONTHS = pd.period_range("2025-07", "2025-12", freq="M").astype(str).tolist()
REGIONS = ["North", "South", "East", "West", "Central"]
CITY_TIERS = ["Tier-1", "Tier-2", "Tier-3"]
CHANNELS = ["Agency", "Online", "Partner"]
CERTS = ["Bronze", "Silver", "Gold"]
CAMPAIGNS = ["WhatsApp Nudge", "Email Drip", "RM Call", "Expo/Workshop"]


def main() -> None:
    rng = np.random.default_rng(RANDOM_SEED)
    out = Path(__file__).resolve().parents[1] / "data" / "generated"
    out.mkdir(parents=True, exist_ok=True)

    advisors = pd.DataFrame({
        "advisor_id": np.arange(1, N_ADVISORS + 1),
        "region": rng.choice(REGIONS, size=N_ADVISORS, p=[0.26, 0.24, 0.16, 0.22, 0.12]),
        "city_tier": rng.choice(CITY_TIERS, size=N_ADVISORS, p=[0.35, 0.45, 0.20]),
        "tenure_months": rng.integers(1, 72, size=N_ADVISORS),
        "certification_level": rng.choice(CERTS, size=N_ADVISORS, p=[0.45, 0.35, 0.20]),
        "channel": rng.choice(CHANNELS, size=N_ADVISORS, p=[0.5, 0.2, 0.3]),
        "onboarded_month": rng.choice(pd.period_range("2024-01", "2025-06", freq="M").astype(str), size=N_ADVISORS),
    })

    # latent advisor quality/engagement score
    cert_bonus = advisors["certification_level"].map({"Bronze": 0.0, "Silver": 0.4, "Gold": 0.8}).to_numpy()
    tier_bonus = advisors["city_tier"].map({"Tier-3": -0.1, "Tier-2": 0.05, "Tier-1": 0.15}).to_numpy()
    tenure_bonus = np.clip(advisors["tenure_months"].to_numpy() / 60, 0, 1) * 0.4
    base_skill = 0.6 + cert_bonus + tier_bonus + tenure_bonus + rng.normal(0, 0.25, size=N_ADVISORS)
    advisors["latent_skill"] = base_skill

    activity_rows = []
    campaign_rows = []
    policy_rows = []
    activity_id = 1
    touch_id = 1
    policy_id = 1

    for m_idx, month in enumerate(MONTHS):
        month_factor = 0.85 + 0.07 * m_idx  # slight improvement over time
        for a in advisors.itertuples(index=False):
            engagement = np.clip((a.latent_skill / 2.2) * month_factor + rng.normal(0, 0.12), 0.05, 0.99)
            logins = int(np.clip(rng.poisson(2 + engagement * 10), 0, 40))
            training_hours = float(np.round(np.clip(rng.normal(0.5 + engagement * 3, 0.8), 0, 12), 1))
            leads_assigned = int(np.clip(rng.poisson(4 + engagement * 12), 0, 45))
            quotes_shared = int(np.clip(rng.binomial(leads_assigned, np.clip(0.15 + engagement * 0.35, 0.05, 0.85)), 0, leads_assigned))
            followups = int(np.clip(rng.binomial(leads_assigned, np.clip(0.20 + engagement * 0.45, 0.05, 0.95)), 0, leads_assigned))

            activity_rows.append({
                "activity_id": activity_id,
                "advisor_id": a.advisor_id,
                "month": month,
                "logins": logins,
                "training_hours": training_hours,
                "leads_assigned": leads_assigned,
                "quotes_shared": quotes_shared,
                "followups": followups,
            })
            activity_id += 1

            # campaign touches (not every advisor every month)
            n_campaigns = rng.integers(0, 3)  # 0-2 campaigns
            for _ in range(n_campaigns):
                ctype = rng.choice(CAMPAIGNS)
                touches = int(rng.integers(1, 5))
                resp_p = np.clip(0.08 + engagement * 0.25 + (0.05 if ctype == "RM Call" else 0), 0.02, 0.95)
                responded = int(rng.random() < resp_p)
                campaign_rows.append({
                    "touch_id": touch_id,
                    "advisor_id": a.advisor_id,
                    "month": month,
                    "campaign_type": ctype,
                    "touches": touches,
                    "responded": responded,
                })
                touch_id += 1

            # conversion / revenue
            conv_base = -2.2 + 1.8 * engagement + 0.08 * quotes_shared + 0.05 * followups + 0.02 * training_hours
            conv_p = 1 / (1 + np.exp(-conv_base))
            converted = int(rng.random() < conv_p)
            if converted:
                policies_sold = int(np.clip(1 + rng.poisson(0.3 + engagement * 1.5), 1, 6))
                premium_amount = float(np.round(policies_sold * rng.uniform(9000, 26000) * (0.9 + engagement * 0.3), 2))
            else:
                policies_sold = 0
                premium_amount = 0.0

            policy_rows.append({
                "policy_id": policy_id,
                "advisor_id": a.advisor_id,
                "month": month,
                "policies_sold": policies_sold,
                "premium_amount": premium_amount,
                "converted": converted,
            })
            policy_id += 1

    activity = pd.DataFrame(activity_rows)
    campaigns = pd.DataFrame(campaign_rows)
    policies = pd.DataFrame(policy_rows)

    advisors.drop(columns=["latent_skill"]).to_csv(out / "advisors.csv", index=False)
    activity.to_csv(out / "activity_logs.csv", index=False)
    campaigns.to_csv(out / "campaign_touches.csv", index=False)
    policies.to_csv(out / "policies.csv", index=False)

    print(f"Generated: {len(advisors)} advisors, {len(activity)} activity rows, {len(campaigns)} campaign rows, {len(policies)} policy rows")
    print(f"Output: {out}")


if __name__ == "__main__":
    main()

-- Schema for advisor growth analytics (SQLite/Postgres compatible)

CREATE TABLE IF NOT EXISTS advisors (
    advisor_id INTEGER PRIMARY KEY,
    region TEXT NOT NULL,
    city_tier TEXT NOT NULL,
    tenure_months INTEGER NOT NULL,
    certification_level TEXT NOT NULL,
    channel TEXT NOT NULL,
    onboarded_month TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS activity_logs (
    activity_id INTEGER PRIMARY KEY,
    advisor_id INTEGER NOT NULL,
    month TEXT NOT NULL,
    logins INTEGER NOT NULL,
    training_hours REAL NOT NULL,
    leads_assigned INTEGER NOT NULL,
    quotes_shared INTEGER NOT NULL,
    followups INTEGER NOT NULL,
    FOREIGN KEY (advisor_id) REFERENCES advisors(advisor_id)
);

CREATE TABLE IF NOT EXISTS campaign_touches (
    touch_id INTEGER PRIMARY KEY,
    advisor_id INTEGER NOT NULL,
    month TEXT NOT NULL,
    campaign_type TEXT NOT NULL,
    touches INTEGER NOT NULL,
    responded INTEGER NOT NULL, -- 0/1
    FOREIGN KEY (advisor_id) REFERENCES advisors(advisor_id)
);

CREATE TABLE IF NOT EXISTS policies (
    policy_id INTEGER PRIMARY KEY,
    advisor_id INTEGER NOT NULL,
    month TEXT NOT NULL,
    policies_sold INTEGER NOT NULL,
    premium_amount REAL NOT NULL,
    converted INTEGER NOT NULL, -- 0/1 at advisor-month level
    FOREIGN KEY (advisor_id) REFERENCES advisors(advisor_id)
);

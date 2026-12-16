-- Planning: what should happen. Plans are never overwritten; every publication is a version.

CREATE TABLE plan_version (
    version_id          VARCHAR PRIMARY KEY,
    version_type        VARCHAR NOT NULL CHECK (version_type IN ('Budget', 'Reforecast', 'Backtest')),
    published_on        DATE    NOT NULL,
    first_month         DATE    NOT NULL,
    last_month          DATE    NOT NULL,
    enrollment_method   VARCHAR NOT NULL CHECK (enrollment_method IN ('Contract pace', 'Run rate')),
    assumed_price_growth DECIMAL(4, 3) NOT NULL,
    is_current          BOOLEAN NOT NULL,
    description         VARCHAR NOT NULL
);
COMMENT ON TABLE plan_version IS 'Budgets and reforecasts, with the assumptions behind them';
COMMENT ON COLUMN plan_version.version_id IS 'Short code of the plan';
COMMENT ON COLUMN plan_version.version_type IS 'Budget, Reforecast, or Backtest (a past budget made again with another method)';
COMMENT ON COLUMN plan_version.published_on IS 'Day it was published; it only knows what had happened by then';
COMMENT ON COLUMN plan_version.first_month IS 'First month it covers';
COMMENT ON COLUMN plan_version.last_month IS 'Last month it covers';
COMMENT ON COLUMN plan_version.description IS 'What is special about it';
COMMENT ON COLUMN plan_version.enrollment_method IS 'Contract pace: every study catches up by its closing date. Run rate: it keeps its real pace';
COMMENT ON COLUMN plan_version.assumed_price_growth IS 'Yearly price increase assumed over the prices in force at publication';
COMMENT ON COLUMN plan_version.is_current IS 'The plan in force. Exactly one version';

CREATE TABLE plan_activity (
    version_id  VARCHAR NOT NULL REFERENCES plan_version (version_id),
    scenario    VARCHAR NOT NULL REFERENCES scenario (scenario),
    site_code   VARCHAR NOT NULL REFERENCES site (site_code),
    activity_id INTEGER NOT NULL REFERENCES activity (activity_id),
    month       DATE    NOT NULL CHECK (day(month) = 1),
    quantity    DECIMAL(9, 2) NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (version_id, scenario, site_code, activity_id, month)
);
COMMENT ON TABLE plan_activity IS 'Planned quantity of each activity, by version, scenario, site and month';
COMMENT ON COLUMN plan_activity.month IS 'First day of the month';
COMMENT ON COLUMN plan_activity.quantity IS 'Expected value, so it has decimals';

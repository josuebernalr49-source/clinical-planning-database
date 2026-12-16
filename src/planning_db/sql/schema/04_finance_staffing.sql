-- Finance and staffing: what each activity is worth, how long it takes and who is available.
-- Money and quantities are decimals, never floats, so a total is the same in any order of the rows.

CREATE TABLE activity_price (
    activity_id       INTEGER NOT NULL REFERENCES activity (activity_id),
    site_code         VARCHAR NOT NULL REFERENCES site (site_code),
    valid_from        DATE    NOT NULL,
    valid_to          DATE    NOT NULL,
    price_usd         DECIMAL(9, 2) NOT NULL CHECK (price_usd >= 0),
    variable_cost_usd DECIMAL(9, 2) NOT NULL CHECK (variable_cost_usd >= 0),
    PRIMARY KEY (activity_id, site_code, valid_from),
    CHECK (valid_to >= valid_from)
);
COMMENT ON TABLE activity_price IS 'Contract price list with yearly validity. A missing row is a missing price, not a free activity';
COMMENT ON COLUMN activity_price.valid_from IS 'First day of validity';
COMMENT ON COLUMN activity_price.valid_to IS 'Last day of validity';
COMMENT ON COLUMN activity_price.price_usd IS 'What the sponsor pays. Zero means not billable by contract';
COMMENT ON COLUMN activity_price.variable_cost_usd IS 'Supplies, lab kits and stipends of one activity';

CREATE TABLE time_standard (
    activity_id INTEGER NOT NULL REFERENCES activity (activity_id),
    site_code   VARCHAR NOT NULL REFERENCES site (site_code),
    role_id     VARCHAR NOT NULL REFERENCES role (role_id),
    minutes     INTEGER NOT NULL CHECK (minutes > 0),
    PRIMARY KEY (activity_id, site_code, role_id)
);
COMMENT ON TABLE time_standard IS 'Minutes each job spends on one activity';
COMMENT ON COLUMN time_standard.minutes IS 'Minutes of that job for one activity';

CREATE TABLE role_cost (
    site_code        VARCHAR NOT NULL REFERENCES site (site_code),
    role_id          VARCHAR NOT NULL REFERENCES role (role_id),
    valid_from       DATE    NOT NULL,
    valid_to         DATE    NOT NULL,
    monthly_cost_usd DECIMAL(9, 2) NOT NULL CHECK (monthly_cost_usd > 0),
    PRIMARY KEY (site_code, role_id, valid_from)
);
COMMENT ON TABLE role_cost IS 'Monthly cost of one full-time person, benefits included';
COMMENT ON COLUMN role_cost.valid_from IS 'First day of validity';
COMMENT ON COLUMN role_cost.valid_to IS 'Last day of validity';
COMMENT ON COLUMN role_cost.monthly_cost_usd IS 'Cost of one full-time month';

CREATE TABLE headcount (
    site_code VARCHAR NOT NULL REFERENCES site (site_code),
    role_id   VARCHAR NOT NULL REFERENCES role (role_id),
    month     DATE    NOT NULL CHECK (day(month) = 1),
    fte       DECIMAL(7, 3) NOT NULL CHECK (fte > 0),
    status    VARCHAR NOT NULL CHECK (status IN ('Actual', 'Approved')),
    PRIMARY KEY (site_code, role_id, month)
);
COMMENT ON TABLE headcount IS 'People on the payroll, in full-time equivalents';
COMMENT ON COLUMN headcount.month IS 'First day of the month';
COMMENT ON COLUMN headcount.fte IS 'Full-time equivalents: 0.5 is half a person';
COMMENT ON COLUMN headcount.status IS 'Actual until the last complete month; Approved positions after it';

-- Reference data: who, where, what. Business vocabularies are tables too, so a rule such as
-- "which states count as executed" is data that can be joined, not a list repeated in every query.

CREATE TABLE settings (
    as_of_date        DATE    NOT NULL,
    cutoff_month      DATE    NOT NULL,
    horizon_end       DATE    NOT NULL,
    scale             DOUBLE  NOT NULL,
    seed              INTEGER NOT NULL,
    generator_version VARCHAR NOT NULL
);
COMMENT ON TABLE settings IS 'One row: extraction date, last complete month and how the database was generated';
COMMENT ON COLUMN settings.as_of_date IS 'Day the data was extracted; later appointments are still in the agenda';
COMMENT ON COLUMN settings.cutoff_month IS 'Last complete month. Actuals stop here: the current month is never complete';
COMMENT ON COLUMN settings.horizon_end IS 'Last day of the five-year plan';
COMMENT ON COLUMN settings.scale IS 'Size of the network (1.0 = full database)';
COMMENT ON COLUMN settings.seed IS 'Random seed';
COMMENT ON COLUMN settings.generator_version IS 'Version of planning-db that built the file';

CREATE TABLE site (
    site_code              VARCHAR  PRIMARY KEY,
    site_name              VARCHAR  NOT NULL,
    country_code           VARCHAR  NOT NULL,
    country_name           VARCHAR  NOT NULL,
    opened_on              DATE     NOT NULL,
    status                 VARCHAR  NOT NULL CHECK (status IN ('Active', 'New')),
    workday_hours          DECIMAL(4, 2) NOT NULL CHECK (workday_hours > 0),
    exit_report_lag_months INTEGER  NOT NULL CHECK (exit_report_lag_months >= 0)
);
COMMENT ON TABLE site IS 'Research sites of the network';
COMMENT ON COLUMN site.site_code IS 'Three-letter code of the site';
COMMENT ON COLUMN site.site_name IS 'Name of the site';
COMMENT ON COLUMN site.country_name IS 'Country';
COMMENT ON COLUMN site.country_code IS 'ISO country; decides the public holidays';
COMMENT ON COLUMN site.opened_on IS 'First day of operation';
COMMENT ON COLUMN site.status IS 'Active, or New when it has a plan and no history';
COMMENT ON COLUMN site.workday_hours IS 'Hours in a working day, used to turn hours into FTE';
COMMENT ON COLUMN site.exit_report_lag_months IS 'Months a site takes to report that a subject left (ALB closes its files one month later)';

CREATE TABLE location (
    location_id   VARCHAR PRIMARY KEY,
    site_code     VARCHAR NOT NULL REFERENCES site (site_code),
    location_name VARCHAR NOT NULL,
    location_type VARCHAR NOT NULL CHECK (location_type IN ('Clinic', 'Mobile unit'))
);
COMMENT ON TABLE location IS 'Physical locations of a site';
COMMENT ON COLUMN location.location_id IS 'Site and location number';
COMMENT ON COLUMN location.location_name IS 'Name of the location';
COMMENT ON COLUMN location.location_type IS 'Clinic or mobile unit';

CREATE TABLE calendar (
    site_code       VARCHAR NOT NULL REFERENCES site (site_code),
    calendar_date   DATE    NOT NULL,
    month           DATE    NOT NULL,
    is_business_day BOOLEAN NOT NULL,
    note            VARCHAR,
    PRIMARY KEY (site_code, calendar_date)
);
COMMENT ON TABLE calendar IS 'Every day of every site from 2021 to 2031, with holidays and closures';
COMMENT ON COLUMN calendar.calendar_date IS 'Day';
COMMENT ON COLUMN calendar.month IS 'First day of the month, the join key of every monthly table';
COMMENT ON COLUMN calendar.is_business_day IS 'Monday to Friday, not a public holiday, not a site closure';
COMMENT ON COLUMN calendar.note IS 'Holiday name or reason of the closure';

CREATE TABLE sponsor (
    sponsor_id   VARCHAR PRIMARY KEY,
    sponsor_name VARCHAR NOT NULL UNIQUE,
    sponsor_type VARCHAR NOT NULL
);
COMMENT ON TABLE sponsor IS 'Organizations that pay for the studies (classic fictional company names)';
COMMENT ON COLUMN sponsor.sponsor_id IS 'Short code of the sponsor';
COMMENT ON COLUMN sponsor.sponsor_name IS 'Name of the sponsor';
COMMENT ON COLUMN sponsor.sponsor_type IS 'Kind of organization';

CREATE TABLE study (
    study_code       VARCHAR PRIMARY KEY,
    protocol_code    VARCHAR NOT NULL UNIQUE,
    sponsor_id       VARCHAR NOT NULL REFERENCES sponsor (sponsor_id),
    design           VARCHAR NOT NULL,
    phase            VARCHAR NOT NULL,
    therapeutic_area VARCHAR NOT NULL,
    status           VARCHAR NOT NULL CHECK (status IN ('Backlog', 'Pipeline', 'Finished', 'Paused', 'Cancelled')),
    enrollment_unit  VARCHAR NOT NULL CHECK (enrollment_unit IN ('Subject', 'Mother-infant pair')),
    parent_study     VARCHAR REFERENCES study (study_code)
);
COMMENT ON TABLE study IS 'Clinical studies';
COMMENT ON COLUMN study.study_code IS 'Short name of the study';
COMMENT ON COLUMN study.protocol_code IS 'Code of the protocol';
COMMENT ON COLUMN study.design IS 'Population and duration of the study';
COMMENT ON COLUMN study.phase IS 'Clinical phase; decides how long a visit takes';
COMMENT ON COLUMN study.therapeutic_area IS 'What the study is about';
COMMENT ON COLUMN study.status IS 'Backlog (signed and running), Pipeline (not started), Finished, Paused or Cancelled';
COMMENT ON COLUMN study.enrollment_unit IS 'What the contract counts. In mother-infant studies only the infant is a subject';
COMMENT ON COLUMN study.parent_study IS 'Main study of a sub-study. They share subjects, so the sub-study never adds people';

CREATE TABLE study_site (
    study_code           VARCHAR NOT NULL REFERENCES study (study_code),
    site_code            VARCHAR NOT NULL REFERENCES site (site_code),
    contracted_subjects  INTEGER NOT NULL CHECK (contracted_subjects > 0),
    activated_on         DATE    NOT NULL,
    enrollment_closes_on DATE    NOT NULL,
    PRIMARY KEY (study_code, site_code),
    CHECK (enrollment_closes_on > activated_on)
);
COMMENT ON TABLE study_site IS 'Contract of a study at a site';
COMMENT ON COLUMN study_site.activated_on IS 'First day the site can enroll';
COMMENT ON COLUMN study_site.contracted_subjects IS 'Subjects the site promised to enroll';
COMMENT ON COLUMN study_site.enrollment_closes_on IS 'Contractual end of enrollment';

CREATE TABLE cohort (
    study_code VARCHAR NOT NULL REFERENCES study (study_code),
    cohort     VARCHAR NOT NULL,
    PRIMARY KEY (study_code, cohort)
);
COMMENT ON TABLE cohort IS 'Groups of subjects inside a study';
COMMENT ON COLUMN cohort.cohort IS 'Name of the group';

CREATE TABLE activity_type (
    activity_type   VARCHAR PRIMARY KEY,
    defines_subject BOOLEAN NOT NULL,
    description     VARCHAR NOT NULL
);
COMMENT ON TABLE activity_type IS 'Kinds of work';
COMMENT ON COLUMN activity_type.activity_type IS 'Kind of work';
COMMENT ON COLUMN activity_type.description IS 'What it includes';
COMMENT ON COLUMN activity_type.defines_subject IS 'Does this work prove that a person is in a study? Adverse events and data queries do not';

CREATE TABLE activity (
    activity_id       INTEGER PRIMARY KEY,
    study_code        VARCHAR NOT NULL REFERENCES study (study_code),
    activity_name     VARCHAR NOT NULL,
    activity_type     VARCHAR NOT NULL REFERENCES activity_type (activity_type),
    milestone         VARCHAR NOT NULL CHECK (milestone IN ('First Activity', 'Follow-up', 'Last Activity', 'Early Termination')),
    cohort            VARCHAR,
    day_offset        INTEGER,
    window_days       INTEGER,
    repeat_every_days INTEGER,
    repeat_count      INTEGER NOT NULL,
    UNIQUE (study_code, activity_name)
);
COMMENT ON TABLE activity IS 'Schedule of activities: the protocol of each study turned into rows';
COMMENT ON COLUMN activity.activity_id IS 'Number of the activity';
COMMENT ON COLUMN activity.activity_name IS 'Name of the visit, call or event in the protocol';
COMMENT ON COLUMN activity.milestone IS 'First Activity marks the entry of a subject; Last Activity and Early Termination mark the exit';
COMMENT ON COLUMN activity.cohort IS 'Cohort the activity belongs to; empty when it applies to everyone';
COMMENT ON COLUMN activity.day_offset IS 'Protocol day counted from Day 0; empty for work that has no planned day';
COMMENT ON COLUMN activity.window_days IS 'Days of tolerance before and after the protocol day';
COMMENT ON COLUMN activity.repeat_every_days IS 'Interval of a repeated contact';
COMMENT ON COLUMN activity.repeat_count IS 'How many times it happens';

CREATE TABLE appointment_status (
    status       VARCHAR PRIMARY KEY,
    is_executed  BOOLEAN NOT NULL,
    is_future    BOOLEAN NOT NULL,
    source_label VARCHAR NOT NULL,
    description  VARCHAR NOT NULL
);
COMMENT ON TABLE appointment_status IS 'States of an appointment and which ones count as executed work';
COMMENT ON COLUMN appointment_status.status IS 'State of the appointment';
COMMENT ON COLUMN appointment_status.is_executed IS 'Does it count as executed work?';
COMMENT ON COLUMN appointment_status.is_future IS 'Is it still ahead, in the agenda?';
COMMENT ON COLUMN appointment_status.description IS 'Meaning';
COMMENT ON COLUMN appointment_status.source_label IS 'Label in the Spanish-language source system';

CREATE TABLE subject_state (
    state            VARCHAR PRIMARY KEY,
    counts_as_active BOOLEAN NOT NULL,
    source_label     VARCHAR NOT NULL,
    description      VARCHAR NOT NULL
);
COMMENT ON TABLE subject_state IS 'States of a person and which ones count as a subject of the study';
COMMENT ON COLUMN subject_state.state IS 'State of the person';
COMMENT ON COLUMN subject_state.source_label IS 'Label in the Spanish-language source system';
COMMENT ON COLUMN subject_state.description IS 'Meaning';
COMMENT ON COLUMN subject_state.counts_as_active IS 'Counted between entry and exit. People who only reached screening are not';

CREATE TABLE scenario (
    scenario    VARCHAR PRIMARY KEY,
    sort_order  INTEGER NOT NULL,
    is_base     BOOLEAN NOT NULL,
    description VARCHAR NOT NULL
);
COMMENT ON TABLE scenario IS 'Planning scenarios';
COMMENT ON COLUMN scenario.scenario IS 'Name of the scenario';
COMMENT ON COLUMN scenario.sort_order IS 'Order in reports';
COMMENT ON COLUMN scenario.is_base IS 'The scenario that becomes the budget';
COMMENT ON COLUMN scenario.description IS 'Assumptions';

CREATE TABLE role (
    role_id        VARCHAR PRIMARY KEY,
    role_name      VARCHAR NOT NULL UNIQUE,
    role_group     VARCHAR NOT NULL,
    works_remotely BOOLEAN NOT NULL,
    sort_order     INTEGER NOT NULL
);
COMMENT ON TABLE role IS 'Jobs that perform the activities';
COMMENT ON COLUMN role.role_id IS 'Short code of the job';
COMMENT ON COLUMN role.role_name IS 'Job';
COMMENT ON COLUMN role.role_group IS 'Team';
COMMENT ON COLUMN role.works_remotely IS 'True when one site can do this job for another one';
COMMENT ON COLUMN role.sort_order IS 'Order in reports';

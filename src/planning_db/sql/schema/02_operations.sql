-- Operations: what happened. One row per person and one row per appointment.

CREATE TABLE subject (
    subject_id        VARCHAR PRIMARY KEY,
    study_code        VARCHAR NOT NULL,
    site_code         VARCHAR NOT NULL,
    location_id       VARCHAR NOT NULL REFERENCES location (location_id),
    cohort            VARCHAR NOT NULL,
    sex               VARCHAR NOT NULL CHECK (sex IN ('F', 'M')),
    age_group         VARCHAR NOT NULL,
    state             VARCHAR NOT NULL REFERENCES subject_state (state),
    mother_subject_id VARCHAR REFERENCES subject (subject_id),
    registered_on     DATE    NOT NULL,
    FOREIGN KEY (study_code, site_code) REFERENCES study_site (study_code, site_code),
    FOREIGN KEY (study_code, cohort) REFERENCES cohort (study_code, cohort)
);
COMMENT ON TABLE subject IS 'Everyone who was contacted for a study, as the source system shows them today';
COMMENT ON COLUMN subject.subject_id IS 'Study, site and number. Infants carry their mother''s ID plus -I';
COMMENT ON COLUMN subject.sex IS 'F or M';
COMMENT ON COLUMN subject.age_group IS 'Age band at entry';
COMMENT ON COLUMN subject.state IS 'Current state. It has no date: entry and exit must be derived from the appointments';
COMMENT ON COLUMN subject.mother_subject_id IS 'Mother of an infant in mother-infant studies';
COMMENT ON COLUMN subject.registered_on IS 'First contact (birth date for infants)';

CREATE TABLE appointment (
    appointment_id INTEGER PRIMARY KEY,
    subject_id     VARCHAR NOT NULL REFERENCES subject (subject_id),
    activity_id    INTEGER NOT NULL REFERENCES activity (activity_id),
    location_id    VARCHAR NOT NULL REFERENCES location (location_id),
    target_on      DATE,
    scheduled_on   DATE    NOT NULL,
    performed_on   DATE,
    crf_entered_on DATE,
    status         VARCHAR NOT NULL REFERENCES appointment_status (status),
    CHECK (performed_on IS NULL OR performed_on >= scheduled_on),
    CHECK (crf_entered_on IS NULL OR crf_entered_on >= performed_on)
);
COMMENT ON TABLE appointment IS 'Appointment log: every visit, call, adverse event and data query, executed or not';
COMMENT ON COLUMN appointment.appointment_id IS 'Number of the appointment, in booking order';
COMMENT ON COLUMN appointment.activity_id IS 'What was done. Its study can be a sub-study of the subject''s study';
COMMENT ON COLUMN appointment.target_on IS 'Exact protocol day; empty for unplanned work';
COMMENT ON COLUMN appointment.scheduled_on IS 'Booked day';
COMMENT ON COLUMN appointment.performed_on IS 'Day the work was done; empty when it was missed, cancelled or is still ahead';
COMMENT ON COLUMN appointment.crf_entered_on IS 'Day the case report form was typed in; empty while it is pending';

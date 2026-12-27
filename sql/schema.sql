-- One wide CSV (50 columns) becomes six tables.
PRAGMA foreign_keys = ON;

CREATE TABLE patients (
    patient_id INTEGER PRIMARY KEY
);

CREATE TABLE discharge_groups (
    discharge_code INTEGER PRIMARY KEY,
    destination    TEXT NOT NULL CHECK (destination IN ('home', 'home care', 'facility', 'died or hospice', 'other'))
);

CREATE TABLE encounters (
    encounter_id     INTEGER PRIMARY KEY,
    patient_id       INTEGER NOT NULL REFERENCES patients (patient_id),
    race             TEXT,              -- used only to check the model, never as an input
    gender           TEXT,
    age_from         INTEGER NOT NULL CHECK (age_from BETWEEN 0 AND 90),
    discharge_code   INTEGER NOT NULL REFERENCES discharge_groups (discharge_code),
    admission_source INTEGER NOT NULL,
    days_in_hospital INTEGER NOT NULL CHECK (days_in_hospital BETWEEN 1 AND 14),
    lab_tests        INTEGER NOT NULL,
    procedures       INTEGER NOT NULL,
    medications      INTEGER NOT NULL,
    prior_outpatient INTEGER NOT NULL,  -- visits in the year before this stay
    prior_emergency  INTEGER NOT NULL,
    prior_inpatient  INTEGER NOT NULL,
    a1c_result       TEXT,              -- NULL means the test was not done
    readmitted       TEXT NOT NULL CHECK (readmitted IN ('<30', '>30', 'NO'))
);

CREATE TABLE icd9_groups (
    low      REAL NOT NULL,
    high     REAL NOT NULL,             -- a code belongs when low <= code < high
    category TEXT NOT NULL,
    CHECK (low < high)
);

CREATE TABLE diagnoses (
    encounter_id INTEGER NOT NULL REFERENCES encounters (encounter_id),
    position     INTEGER NOT NULL CHECK (position BETWEEN 1 AND 3),  -- 1 is the main diagnosis
    icd9         TEXT NOT NULL,
    PRIMARY KEY (encounter_id, position)
) WITHOUT ROWID;

CREATE TABLE prescriptions (
    encounter_id INTEGER NOT NULL REFERENCES encounters (encounter_id),
    drug         TEXT NOT NULL,
    dose_change  TEXT NOT NULL CHECK (dose_change IN ('Up', 'Down', 'Steady')),
    PRIMARY KEY (encounter_id, drug)
) WITHOUT ROWID;

CREATE INDEX encounters_by_patient ON encounters (patient_id);

-- Discharge codes, grouped from the dataset's IDS_mapping file.
INSERT INTO discharge_groups VALUES
    (1, 'home'), (6, 'home care'), (8, 'home care'),
    (2, 'facility'), (3, 'facility'), (4, 'facility'), (5, 'facility'), (10, 'facility'), (15, 'facility'),
    (22, 'facility'), (23, 'facility'), (24, 'facility'), (27, 'facility'), (28, 'facility'), (29, 'facility'), (30, 'facility'),
    (11, 'died or hospice'), (13, 'died or hospice'), (14, 'died or hospice'),
    (19, 'died or hospice'), (20, 'died or hospice'), (21, 'died or hospice'),
    (7, 'other'), (9, 'other'), (12, 'other'), (16, 'other'), (17, 'other'), (18, 'other'), (25, 'other'), (26, 'other');

-- Diagnosis groups from Table 2 of Strack et al. (2014).
INSERT INTO icd9_groups VALUES
    (250, 251, 'diabetes'),
    (390, 460, 'circulatory'), (785, 786, 'circulatory'),
    (460, 520, 'respiratory'), (786, 787, 'respiratory'),
    (520, 580, 'digestive'),   (787, 788, 'digestive'),
    (580, 630, 'genitourinary'), (788, 789, 'genitourinary'),
    (140, 240, 'cancer'),
    (710, 740, 'musculoskeletal'),
    (800, 1000, 'injury');

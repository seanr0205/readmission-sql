-- One row per hospital stay, ready for the model.
-- Stays that ended in death or hospice are left out: not coming back is not a good result there.
DROP TABLE IF EXISTS features;

CREATE TABLE features AS
WITH eligible AS (
    SELECT e.*, d.destination
    FROM encounters AS e
    JOIN discharge_groups AS d USING (discharge_code)
    WHERE d.destination <> 'died or hospice'
),
main_diagnosis AS (
    -- LEFT JOIN keeps codes that fall in no group, such as V57 (rehabilitation).
    SELECT dx.encounter_id, COALESCE(g.category, 'other') AS category
    FROM diagnoses AS dx
    LEFT JOIN icd9_groups AS g
           ON dx.icd9 GLOB '[0-9]*'
          AND CAST(dx.icd9 AS REAL) >= g.low
          AND CAST(dx.icd9 AS REAL) <  g.high
    WHERE dx.position = 1
),
drug_summary AS (
    SELECT encounter_id,
           COUNT(*)                                     AS diabetes_drugs,
           SUM(dose_change IN ('Up', 'Down'))           AS dose_changes,
           MAX(drug = 'insulin')                        AS on_insulin
    FROM prescriptions
    GROUP BY encounter_id
)
SELECT e.encounter_id,
       e.patient_id,
       e.age_from,
       e.days_in_hospital,
       e.lab_tests,
       e.procedures,
       e.medications,
       e.prior_outpatient,
       e.prior_emergency,
       e.prior_inpatient,
       e.a1c_result IS NOT NULL                AS a1c_tested,
       e.admission_source = 7                  AS came_through_er,
       e.destination,
       COALESCE(m.category, 'other')           AS main_diagnosis,
       COALESCE(r.diabetes_drugs, 0)           AS diabetes_drugs,
       COALESCE(r.dose_changes, 0)             AS dose_changes,
       COALESCE(r.on_insulin, 0)               AS on_insulin,
       e.readmitted = '<30'                    AS back_within_30_days
FROM eligible AS e
LEFT JOIN main_diagnosis AS m USING (encounter_id)
LEFT JOIN drug_summary   AS r USING (encounter_id);

CREATE UNIQUE INDEX features_by_encounter ON features (encounter_id);

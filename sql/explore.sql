-- name: rate_by_prior_stays
-- How much does a recent history of hospital stays matter?
SELECT CASE WHEN prior_inpatient >= 4 THEN '4 or more' ELSE CAST(prior_inpatient AS TEXT) END AS stays_in_past_year,
       COUNT(*)                                   AS stays,
       ROUND(100.0 * AVG(back_within_30_days), 1) AS percent_back_within_30_days
FROM features
GROUP BY stays_in_past_year
ORDER BY stays_in_past_year;

-- name: rate_by_destination
SELECT destination,
       COUNT(*)                                   AS stays,
       ROUND(100.0 * AVG(back_within_30_days), 1) AS percent_back_within_30_days
FROM features
GROUP BY destination
ORDER BY percent_back_within_30_days DESC;

-- name: rate_by_diagnosis
SELECT main_diagnosis,
       COUNT(*)                                   AS stays,
       ROUND(100.0 * AVG(back_within_30_days), 1) AS percent_back_within_30_days
FROM features
GROUP BY main_diagnosis
ORDER BY percent_back_within_30_days DESC;

-- name: repeat_patients
-- A few patients account for many of the stays.
WITH per_patient AS (
    SELECT patient_id, COUNT(*) AS stays
    FROM features
    GROUP BY patient_id
)
SELECT CASE WHEN stays >= 4 THEN '4 or more' ELSE CAST(stays AS TEXT) END AS stays_per_patient,
       COUNT(*)                                                           AS patients,
       SUM(stays)                                                         AS total_stays,
       ROUND(100.0 * SUM(stays) / SUM(SUM(stays)) OVER (), 1)             AS percent_of_all_stays
FROM per_patient
GROUP BY stays_per_patient
ORDER BY stays_per_patient;

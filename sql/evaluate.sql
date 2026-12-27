-- The model's scores are written to the predictions table, and these queries grade them.

-- name: by_risk_group
-- Split test stays into ten equal groups, highest score first.
WITH ranked AS (
    SELECT p.score, f.back_within_30_days AS came_back,
           NTILE(10) OVER (ORDER BY p.score DESC, p.encounter_id) AS risk_group
    FROM predictions AS p
    JOIN features AS f USING (encounter_id)
)
SELECT risk_group,
       COUNT(*)                                                                  AS stays,
       ROUND(100.0 * AVG(score), 1)                                              AS predicted_percent,
       ROUND(100.0 * AVG(came_back), 1)                                          AS actual_percent,
       ROUND(100.0 * SUM(SUM(came_back)) OVER (ORDER BY risk_group)
                   / SUM(SUM(came_back)) OVER (), 1)                             AS percent_of_returns_found
FROM ranked
GROUP BY risk_group
ORDER BY risk_group;

-- name: by_race
-- If a care team called the top 20% of scores, would it miss some groups more than others?
WITH ranked AS (
    SELECT COALESCE(e.race, 'Not recorded') AS race, p.score, f.back_within_30_days AS came_back,
           NTILE(5) OVER (ORDER BY p.score DESC, p.encounter_id) = 1 AS called
    FROM predictions AS p
    JOIN features   AS f USING (encounter_id)
    JOIN encounters AS e USING (encounter_id)
)
SELECT race,
       COUNT(*)                                                      AS stays,
       SUM(came_back)                                                AS came_back,
       ROUND(100.0 * AVG(came_back), 1)                              AS actual_percent,
       ROUND(100.0 * AVG(score), 1)                                  AS predicted_percent,
       ROUND(100.0 * SUM(came_back * called) / SUM(came_back), 1)    AS percent_of_returns_found
FROM ranked
GROUP BY race
HAVING SUM(came_back) >= 30
ORDER BY stays DESC;

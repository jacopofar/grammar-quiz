SELECT
    substr(rl.review_time, 1, 10) AS day,
    SUM(CASE WHEN rl.correct THEN 1 ELSE 0 END) AS correct,
    COUNT(1) AS total
FROM revlog rl
WHERE
    account_id = :account_id
GROUP BY
    substr(rl.review_time, 1, 10)
ORDER BY
    day

-- Engagement rate by category (videos with a meaningful sample of views)
SELECT
    category_title,
    ROUND(AVG(engagement_rate), 4) AS avg_engagement_rate,
    COUNT(*)                       AS videos
FROM curated_video_stats
WHERE views > 100000
GROUP BY category_title
HAVING COUNT(*) >= 3
ORDER BY avg_engagement_rate DESC;

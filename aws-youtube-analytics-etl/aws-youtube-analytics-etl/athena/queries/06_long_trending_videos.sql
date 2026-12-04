-- Persistence: videos that stayed trending for 3 or more days
SELECT
    video_id,
    title,
    channel_title,
    COUNT(DISTINCT trending_date) AS days_trending,
    SUM(views)                    AS cumulative_views
FROM curated_video_stats
GROUP BY video_id, title, channel_title
HAVING COUNT(DISTINCT trending_date) >= 3
ORDER BY days_trending DESC, cumulative_views DESC;

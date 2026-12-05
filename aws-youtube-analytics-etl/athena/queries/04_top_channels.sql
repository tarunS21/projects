-- Channels with the largest cumulative audience
SELECT
    channel_title,
    COUNT(DISTINCT video_id) AS videos,
    SUM(views)               AS total_views,
    ROUND(AVG(engagement_rate), 4) AS avg_engagement_rate
FROM curated_video_stats
GROUP BY channel_title
ORDER BY total_views DESC
LIMIT 15;

-- Daily trending volume
SELECT
    trending_date,
    COUNT(DISTINCT video_id) AS trending_videos,
    SUM(views)               AS daily_views
FROM curated_video_stats
GROUP BY trending_date
ORDER BY trending_date;

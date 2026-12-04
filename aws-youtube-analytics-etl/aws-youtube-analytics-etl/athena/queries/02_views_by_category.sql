-- Total views and likes per category
SELECT
    category_title,
    COUNT(*)          AS trending_videos,
    SUM(views)        AS total_views,
    SUM(likes)        AS total_likes
FROM curated_video_stats
GROUP BY category_title
ORDER BY total_views DESC;

-- Top 10 trending videos by total views
SELECT
    video_id,
    title,
    channel_title,
    category_title,
    views,
    likes
FROM curated_video_stats
ORDER BY views DESC
LIMIT 10;

-- One row per booking in orders. The interval uses the cinema's local date.
WITH selected AS (
  SELECT o.id, o.status, o.created_at::date AS day, m.id AS film, m.title,
         CASE WHEN o.status='confirmed' THEN o.total ELSE 0 END AS revenue,
         CASE WHEN o.status='confirmed' THEN o.tickets ELSE 0 END AS sold
  FROM orders o JOIN sessions s ON o.session_id=s.id JOIN movies m ON s.movie_id=m.id
  WHERE o.created_at >= current_date-(%(days)s-1) AND o.created_at < current_date+1
    AND (%(film)s IS NULL OR m.id=%(film)s)
), daily AS (
  SELECT to_char(current_date-i,'MM-DD') AS label, coalesce(sum(revenue),0)::bigint AS amount, i
  FROM generate_series(0,%(days)s-1) i LEFT JOIN selected ON day=current_date-i
  GROUP BY i
), grouped AS (
  SELECT film,title AS name,count(*) AS count,sum(sold) AS sold,sum(revenue) AS sum,
         round(avg(revenue) FILTER (WHERE status='confirmed')) AS average,
         min(revenue) FILTER (WHERE status='confirmed') AS minimum,
         max(revenue) FILTER (WHERE status='confirmed') AS maximum
  FROM selected GROUP BY film,title HAVING count(*)>0
)
SELECT count(*) AS count, coalesce(sum(sold),0) AS sold, coalesce(sum(revenue),0)::bigint AS sum,
       ARRAY[count(*) FILTER (WHERE status='confirmed'),count(*) FILTER (WHERE status='pending'),
             count(*) FILTER (WHERE status='cancelled')] AS statuses,
       (SELECT json_agg(daily ORDER BY i DESC) FROM daily) AS daily,
       coalesce((SELECT json_agg(grouped ORDER BY sum DESC,name) FROM grouped),'[]') AS groups
FROM selected;

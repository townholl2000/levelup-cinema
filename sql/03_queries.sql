-- Cinny. Примеры рассчитаны на чистой учебной базе после 01 → 02 → 04 → 05.
-- Снимок от 2026-12-13 13:11 по времени Алматы. Статусы зависят от момента запуска.
-- При повторном создании базы даты сдвигаются относительно CURRENT_DATE.
SET search_path=cinema,public;
SET TIME ZONE 5; -- UTC+05:00

-- Базовые выборки (7)

-- 01. Какие пять фильмов с рейтингом от 8 идут не дольше 170 минут?
SELECT title, duration, rating FROM movies
WHERE rating>=8 AND duration<=170 ORDER BY rating DESC,title LIMIT 5;
-- Результат
-- title | duration | rating
-- Interstellar | 169 | 8.7
-- Spider-Man: Across the Spider-Verse | 140 | 8.6
-- Dune: Part Two | 166 | 8.5
-- The Grand Budapest Hotel | 100 | 8.1
-- Blade Runner 2049 | 164 | 8.0

-- 02. Какие фильмы снял режиссёр, в фамилии которого есть Nolan?
SELECT title,upper(trim(director)) AS director,year FROM movies
WHERE director ILIKE '%nolan%' ORDER BY year;
-- Результат
-- title | director | year
-- Interstellar | CHRISTOPHER NOLAN | 2014
-- Tenet | CHRISTOPHER NOLAN | 2020
-- Oppenheimer | CHRISTOPHER NOLAN | 2023

-- 03. Какие разные возрастные категории есть у фильмов 2018–2024 годов?
SELECT DISTINCT age FROM movies WHERE year BETWEEN 2018 AND 2024 ORDER BY age;
-- Результат
-- age
-- 12+
-- 16+
-- 6+

-- 04. Какие фильмы подходят для подборки коротких или семейных показов?
SELECT title,age,duration FROM movies WHERE duration<100 OR age IN ('0+','6+') ORDER BY duration,title;
-- Результат
-- title | age | duration
-- Flow | 6+ | 85
-- Inside Out 2 | 6+ | 96
-- Soul | 6+ | 100

-- 05. Для каких тестовых профилей отключён вход по паролю?
SELECT id,name FROM users WHERE password_hash IS NULL ORDER BY id;
-- Результат
-- id | name
-- 3 | Dana Kim
-- 4 | Amir Ospan
-- 5 | Sara Park

-- 06. Какие шесть ближайших сеансов VIP запланированы на завтра?
SELECT id, to_char(starts_at,'HH24:MI') AS time, price FROM sessions
WHERE hall_id=(SELECT id FROM halls WHERE name='VIP')
AND sales='open' AND starts_at::date=current_date+1 ORDER BY starts_at LIMIT 6;
-- Результат
-- id | time | price
-- 1836 | 09:30 | 4800
-- 1837 | 13:00 | 4800
-- 1838 | 16:30 | 4800
-- 1839 | 20:00 | 4800
-- 1840 | 23:15 | 4800

-- 07. Как выглядят короткие подписи к трём последним новостям?
SELECT id,concat(to_char(published_at,'DD.MM'),' / ',replace(title,'Spider-Verse','Spiderverse')) AS label
FROM news ORDER BY published_at DESC LIMIT 3;
-- Результат
-- id | label
-- 1 | 13.12 / Soul returns for a family weekend
-- 2 | 11.12 / Interstellar is back on the big screen
-- 3 | 09.12 / Inside the art of the Spiderverse

-- JOIN и агрегаты (9)

-- 08. Сколько мест в каждом зале?
SELECT h.name,count(s.id) AS capacity FROM halls h LEFT JOIN seats s ON s.hall_id=h.id
GROUP BY h.id ORDER BY capacity DESC,h.name;
-- Результат
-- name | capacity
-- Classic | 60
-- Dolby Atmos | 60
-- IMAX | 60
-- VIP | 24

-- 09. Какие фильмы представлены в каждом жанре, включая пустые жанры?
SELECT g.name,coalesce(string_agg(m.title,', ' ORDER BY m.title),'—') AS films
FROM genres g LEFT JOIN movies m ON m.genre_id=g.id GROUP BY g.id ORDER BY g.name;
-- Результат
-- name | films
-- Action | —
-- Adventure | —
-- Animation | Flow, Inside Out 2, Soul, Spider-Man: Across the Spider-Verse
-- Comedy | The Grand Budapest Hotel
-- Drama | Oppenheimer
-- Sci-fi | Blade Runner 2049, Dune: Part Two, Interstellar
-- Thriller | Tenet, The Batman

-- 10. Какие фильмы получили минимум два отзыва и какова их средняя зрительская оценка?
SELECT m.title,count(*) AS reviews,round(avg(r.rating),2) AS mean_score
FROM movies m JOIN reviews r ON r.movie_id=m.id GROUP BY m.id HAVING count(*)>=2 ORDER BY mean_score DESC;
-- Результат
-- title | reviews | mean_score
-- Interstellar | 2 | 9.50

-- 11. Сколько билетов продано и какова выручка по каждому залу?
SELECT h.name,sum(o.tickets) AS sold,sum(o.total) AS revenue FROM orders o
JOIN sessions s ON s.id=o.session_id JOIN halls h ON h.id=s.hall_id
WHERE o.status='confirmed' GROUP BY h.id ORDER BY revenue DESC,h.name;
-- Результат
-- name | sold | revenue
-- VIP | 820 | 3936000
-- IMAX | 986 | 3451000
-- Dolby Atmos | 1066 | 2984800
-- Classic | 1232 | 2710400

-- 12. Какой минимальный, средний и максимальный тариф у каждого фильма?
SELECT m.title,min(s.price) AS cheapest, round(avg(s.price)) AS typical,max(s.price) AS highest
FROM sessions s JOIN movies m ON s.movie_id=m.id WHERE s.sales<>'cancelled' GROUP BY m.id ORDER BY m.title;
-- Результат
-- title | cheapest | typical | highest
-- Blade Runner 2049 | 2200 | 3326 | 4800
-- Dune: Part Two | 2200 | 3320 | 4800
-- Flow | 2200 | 3330 | 4800
-- Inside Out 2 | 2200 | 3311 | 4800
-- Interstellar | 2200 | 3335 | 4800
-- Oppenheimer | 2200 | 3326 | 4800
-- Soul | 2200 | 2200 | 2200
-- Spider-Man: Across the Spider-Verse | 2200 | 3335 | 4800
-- Tenet | 2200 | 3335 | 4800
-- The Batman | 2200 | 3326 | 4800
-- The Grand Budapest Hotel | 2200 | 3344 | 4800

-- 13. В какие часы завтра начинается больше всего показов?
SELECT extract(hour FROM starts_at) AS hour,count(*) AS shows FROM sessions
WHERE sales='open' AND starts_at::date=current_date+1 GROUP BY 1 ORDER BY shows DESC,hour;
-- Результат
-- hour | shows
-- 9 | 4
-- 13 | 4
-- 16 | 4
-- 20 | 4
-- 23 | 4

-- 14. У каких зрителей больше одной подтверждённой брони?
SELECT u.name,count(*) AS orders,sum(o.total) AS spent FROM users u JOIN orders o ON o.user_id=u.id
WHERE o.status='confirmed' GROUP BY u.id HAVING count(*)>1 ORDER BY spent DESC,u.name;
-- Результат
-- name | orders | spent
-- Amir Ospan | 930 | 4941400
-- Sara Park | 930 | 4941400
-- Dana Kim | 602 | 3199400

-- 15. Какую выручку принесли заказы по месяцам оформления?
SELECT to_char(date_trunc('month',created_at),'YYYY-MM') AS month,sum(total) AS revenue
FROM orders WHERE status='confirmed' GROUP BY date_trunc('month',created_at) ORDER BY month;
-- Результат
-- month | revenue
-- 2026-09 | 2874300
-- 2026-10 | 4400700
-- 2026-11 | 4244900
-- 2026-12 | 1562300

-- 16. Какие места выбраны в пяти последних подтверждённых заказах?
SELECT o.id,m.title,h.name,array_to_string(o.seats,', ') AS seats,o.total FROM orders o
JOIN sessions s ON o.session_id=s.id JOIN movies m ON m.id=s.movie_id JOIN halls h ON h.id=s.hall_id
WHERE o.status='confirmed' ORDER BY o.created_at DESC,o.id DESC LIMIT 5;
-- Результат
-- id | title | name | seats | total
-- 2773 | Oppenheimer | Dolby Atmos | B3, B4 | 5600
-- 2767 | Dune: Part Two | IMAX | B3, B4 | 7000
-- 2785 | Oppenheimer | VIP | B3, B4 | 9600
-- 2775 | Interstellar | Dolby Atmos | C3 | 2800
-- 2737 | Flow | IMAX | B3, B4 | 7000

-- Аналитические запросы (7)

-- 17. Какие фильмы длиннее средней продолжительности в каталоге?
SELECT title,duration FROM movies WHERE duration>(SELECT avg(duration) FROM movies) ORDER BY duration DESC,title;
-- Результат
-- title | duration
-- Oppenheimer | 180
-- The Batman | 176
-- Interstellar | 169
-- Dune: Part Two | 166
-- Blade Runner 2049 | 164
-- Tenet | 150
-- Spider-Man: Across the Spider-Verse | 140

-- 18. Как распределяются брони по сумме заказа?
WITH amounts AS (
 SELECT CASE WHEN total<3000 THEN '1. <3000' WHEN total<7000 THEN '2. 3000–6999' ELSE '3. 7000+' END AS band
 FROM orders WHERE status='confirmed')
SELECT band,count(*) AS orders FROM amounts GROUP BY band ORDER BY band;
-- Результат
-- band | orders
-- 1. <3000 | 492
-- 2. 3000–6999 | 1231
-- 3. 7000+ | 739

-- 19. Какова доля отменённых и истёкших броней по каждому фильму с заказами?
SELECT m.title,round(100.0*count(*) FILTER(WHERE b.status='cancelled')/nullif(count(*),0),2) AS cancellation_pct
FROM booking_state b JOIN sessions s ON s.id=b.session_id JOIN movies m ON s.movie_id=m.id
GROUP BY m.id ORDER BY cancellation_pct DESC,m.title;
-- Результат
-- title | cancellation_pct
-- The Grand Budapest Hotel | 12.37
-- Interstellar | 12.28
-- Spider-Man: Across the Spider-Verse | 12.06
-- Oppenheimer | 11.83
-- The Batman | 11.66
-- Dune: Part Two | 11.64
-- Blade Runner 2049 | 11.59
-- Tenet | 11.55
-- Inside Out 2 | 11.36
-- Flow | 11.19

-- 20. Какие фильмы принесли больше средней выручки на фильм, если учитывать нулевые продажи?
WITH sales AS (
 SELECT m.id,m.title,coalesce(sum(o.total),0) AS revenue FROM movies m LEFT JOIN sessions s ON s.movie_id=m.id
 LEFT JOIN orders o ON o.session_id=s.id AND o.status='confirmed' GROUP BY m.id)
SELECT title,revenue FROM sales WHERE revenue>(SELECT avg(revenue) FROM sales) ORDER BY revenue DESC,title;
-- Результат
-- title | revenue
-- Interstellar | 1327500
-- Spider-Man: Across the Spider-Verse | 1324100
-- The Grand Budapest Hotel | 1322100
-- The Batman | 1321800
-- Oppenheimer | 1308400
-- Tenet | 1306400
-- Flow | 1303700
-- Dune: Part Two | 1291400
-- Blade Runner 2049 | 1290200
-- Inside Out 2 | 1286600

-- 21. Какие фильмы запланированы, но пока не имеют ни одного проданного билета?
SELECT title FROM movies m WHERE EXISTS (SELECT 1 FROM sessions s WHERE s.movie_id=m.id AND s.sales='open' AND s.starts_at>localtimestamp)
AND NOT EXISTS (SELECT 1 FROM sessions s JOIN bookings b ON s.id=b.session_id
 WHERE s.movie_id=m.id AND b.status='confirmed') ORDER BY title;
-- Результат
-- title
-- Soul

-- 22. Какой фильм лидирует по продажам в каждом зале с учётом равенства результатов?
WITH sales AS (
 SELECT h.name,m.title,sum(o.tickets) AS sold FROM orders o JOIN sessions s ON s.id=o.session_id
 JOIN halls h ON h.id=s.hall_id JOIN movies m ON m.id=s.movie_id WHERE o.status='confirmed' GROUP BY h.id,m.id),
ranking AS (SELECT *,dense_rank() OVER (PARTITION BY name ORDER BY sold DESC) AS pos FROM sales)
SELECT name,title,sold FROM ranking WHERE pos=1 ORDER BY name,title;
-- Результат
-- name | title | sold
-- Classic | Flow | 125
-- Classic | Oppenheimer | 125
-- Classic | The Batman | 125
-- Dolby Atmos | Tenet | 110
-- Dolby Atmos | The Batman | 110
-- IMAX | Flow | 101
-- VIP | Interstellar | 85
-- VIP | Spider-Man: Across the Spider-Verse | 85

-- 23. Сколько свободных мест осталось на пяти самых загруженных сеансах завтра?
WITH occupied AS (
 SELECT s.id,h.name,s.starts_at,h.row_count*h.col_count AS capacity,coalesce(sum(o.tickets),0) AS taken
 FROM sessions s JOIN halls h ON h.id=s.hall_id LEFT JOIN orders o ON o.session_id=s.id AND o.status<>'cancelled'
 WHERE s.sales='open' AND s.starts_at::date=current_date+1 GROUP BY s.id,h.id)
SELECT id,name,starts_at,capacity-taken AS free,round(taken*100.0/nullif(capacity,0),1) AS load_pct
FROM occupied ORDER BY load_pct DESC,id LIMIT 5;
-- Результат
-- id | name | starts_at | free | load_pct
-- 1839 | VIP | 2026-12-14 20:00:00 | 20 | 16.7
-- 1837 | VIP | 2026-12-14 13:00:00 | 22 | 8.3
-- 1827 | Dolby Atmos | 2026-12-14 13:00:00 | 56 | 6.7
-- 1823 | IMAX | 2026-12-14 16:30:00 | 57 | 5.0
-- 1830 | Dolby Atmos | 2026-12-14 23:15:00 | 57 | 5.0

-- Расширенная группировка (7)

-- 24. Сколько заказов у каждого зала по статусам с итогами по залу и кинотеатру?
SELECT CASE WHEN grouping(h.name)=1 THEN 'All halls' ELSE h.name END AS hall,
 CASE WHEN grouping(b.status)=1 THEN 'All statuses' ELSE b.status END AS status,count(*) AS orders
FROM booking_state b JOIN sessions s ON s.id=b.session_id JOIN halls h ON h.id=s.hall_id
GROUP BY ROLLUP(h.name,b.status) ORDER BY grouping(h.name),h.name,grouping(b.status),b.status;
-- Результат
-- hall | status | orders
-- Classic | cancelled | 98
-- Classic | confirmed | 739
-- Classic | All statuses | 837
-- Dolby Atmos | cancelled | 88
-- Dolby Atmos | confirmed | 656
-- Dolby Atmos | All statuses | 744
-- IMAX | cancelled | 76
-- IMAX | confirmed | 575
-- IMAX | All statuses | 651
-- VIP | cancelled | 66
-- VIP | confirmed | 492
-- VIP | All statuses | 558
-- All halls | All statuses | 2790

-- 25. Как распределяются продажи по залам и времени суток с итогами по обоим измерениям?
WITH sold AS (SELECT h.name,CASE WHEN extract(hour FROM s.starts_at)<18 THEN 'Day' ELSE 'Evening' END AS period,o.tickets
 FROM orders o JOIN sessions s ON s.id=o.session_id JOIN halls h ON h.id=s.hall_id WHERE o.status='confirmed')
SELECT coalesce(name,'All halls') AS hall,coalesce(period,'All times') AS period,sum(tickets) AS tickets
FROM sold GROUP BY CUBE(name,period) ORDER BY grouping(name),name,grouping(period),period;
-- Результат
-- hall | period | tickets
-- Classic | Day | 576
-- Classic | Evening | 656
-- Classic | All times | 1232
-- Dolby Atmos | Day | 656
-- Dolby Atmos | Evening | 410
-- Dolby Atmos | All times | 1066
-- IMAX | Day | 822
-- IMAX | Evening | 164
-- IMAX | All times | 986
-- VIP | Day | 410
-- VIP | Evening | 410
-- VIP | All times | 820
-- All halls | Day | 2464
-- All halls | Evening | 1640
-- All halls | All times | 4104

-- 26. Сколько фильмов по жанрам и возрастным ограничениям, а также во всём каталоге?
SELECT coalesce(g.name,'All genres') AS genre,coalesce(m.age,'All ages') AS age,count(*) AS films
FROM movies m JOIN genres g ON g.id=m.genre_id GROUP BY GROUPING SETS ((g.name),(m.age),())
ORDER BY grouping(g.name,m.age),genre,age;
-- Результат
-- genre | age | films
-- Animation | All ages | 4
-- Comedy | All ages | 1
-- Drama | All ages | 1
-- Sci-fi | All ages | 3
-- Thriller | All ages | 2
-- All genres | 12+ | 2
-- All genres | 16+ | 5
-- All genres | 18+ | 1
-- All genres | 6+ | 3
-- All genres | All ages | 11

-- 27. Какова выручка по месяцу оформления и типу дня сеанса (будни или выходные)?
WITH revenue AS (SELECT to_char(o.created_at,'YYYY-MM') AS month,
 CASE WHEN extract(isodow FROM s.starts_at)>=6 THEN 'Weekend' ELSE 'Weekday' END AS day_type,o.total
 FROM orders o JOIN sessions s ON s.id=o.session_id WHERE o.status='confirmed')
SELECT coalesce(month,'All months') AS month,coalesce(day_type,'All days') AS day_type,sum(total) AS revenue
FROM revenue GROUP BY ROLLUP(month,day_type) ORDER BY grouping(month),month,grouping(day_type),day_type;
-- Результат
-- month | day_type | revenue
-- 2026-09 | Weekday | 2124300
-- 2026-09 | Weekend | 750000
-- 2026-09 | All days | 2874300
-- 2026-10 | Weekday | 3161600
-- 2026-10 | Weekend | 1239100
-- 2026-10 | All days | 4400700
-- 2026-11 | Weekday | 3115500
-- 2026-11 | Weekend | 1129400
-- 2026-11 | All days | 4244900
-- 2026-12 | Weekday | 1022200
-- 2026-12 | Weekend | 540100
-- 2026-12 | All days | 1562300
-- All months | All days | 13082200

-- 28. Как меняется средняя сумма брони по залам и размеру заказа?
WITH sales AS (SELECT h.name,o.tickets,o.total FROM orders o JOIN sessions s ON s.id=o.session_id
 JOIN halls h ON h.id=s.hall_id WHERE o.status='confirmed')
SELECT coalesce(name,'All halls') AS hall,coalesce(tickets::text,'All sizes') AS size,round(avg(total),2) AS average
FROM sales GROUP BY CUBE(name,tickets) ORDER BY grouping(name,tickets),hall,size;
-- Результат
-- hall | size | average
-- Classic | 1 | 2200.00
-- Classic | 2 | 4400.00
-- Dolby Atmos | 1 | 2800.00
-- Dolby Atmos | 2 | 5600.00
-- IMAX | 1 | 3500.00
-- IMAX | 2 | 7000.00
-- VIP | 1 | 4800.00
-- VIP | 2 | 9600.00
-- Classic | All sizes | 3667.66
-- Dolby Atmos | All sizes | 4550.00
-- IMAX | All sizes | 6001.74
-- VIP | All sizes | 8000.00
-- All halls | 1 | 3160.00
-- All halls | 2 | 6389.16
-- All halls | All sizes | 5313.65

-- 29. Каковы минимальные и максимальные цены завтра по залам, часам и всему расписанию?
SELECT coalesce(h.name,'All halls') AS hall,coalesce(to_char(s.starts_at,'HH24:MI'),'All times') AS start_time,
 min(s.price) AS minimum,max(s.price) AS maximum
FROM sessions s JOIN halls h ON h.id=s.hall_id WHERE s.sales='open' AND s.starts_at::date=current_date+1
GROUP BY GROUPING SETS ((h.name),(to_char(s.starts_at,'HH24:MI')),()) ORDER BY hall,start_time;
-- Результат
-- hall | start_time | minimum | maximum
-- All halls | 09:30 | 2200 | 4800
-- All halls | 13:00 | 2200 | 4800
-- All halls | 16:30 | 2200 | 4800
-- All halls | 20:00 | 2200 | 4800
-- All halls | 23:15 | 2200 | 4800
-- All halls | All times | 2200 | 4800
-- Classic | All times | 2200 | 2200
-- Dolby Atmos | All times | 2800 | 2800
-- IMAX | All times | 3500 | 3500
-- VIP | All times | 4800 | 4800

-- 30. Каковы средние оценки зрителей по фильмам, жанрам и всему кинотеатру?
SELECT coalesce(g.name,'All genres') AS genre,coalesce(m.title,'All films') AS film,
 grouping(g.name,m.title) AS level,count(*) AS reviews,round(avg(r.rating),2) AS average
FROM reviews r JOIN movies m ON m.id=r.movie_id JOIN genres g ON g.id=m.genre_id
GROUP BY ROLLUP(g.name,m.title) ORDER BY grouping(g.name),genre,grouping(m.title),film;
-- Результат
-- genre | film | level | reviews | average
-- Animation | Spider-Man: Across the Spider-Verse | 0 | 1 | 10.00
-- Animation | All films | 1 | 1 | 10.00
-- Sci-fi | Dune: Part Two | 0 | 1 | 9.00
-- Sci-fi | Interstellar | 0 | 2 | 9.50
-- Sci-fi | All films | 1 | 3 | 9.33
-- Thriller | The Batman | 0 | 1 | 8.00
-- Thriller | All films | 1 | 1 | 8.00
-- All genres | All films | 3 | 5 | 9.20

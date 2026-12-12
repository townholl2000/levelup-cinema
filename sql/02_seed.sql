SET search_path = cinema, public;
SET TIME ZONE 5; -- UTC+05:00
INSERT INTO roles VALUES ('admin','Administrator'),('customer','Viewer');
INSERT INTO users(name,email,role) VALUES
 ('Cinema Manager','admin@levelup.test','admin'),('Alex Miller','viewer@levelup.test','customer'),
 ('Dana Kim','dana@example.test','customer'),('Amir Ospan','amir@example.test','customer'),
 ('Sara Park','sara@example.test','customer');
INSERT INTO genres(name) VALUES ('Sci-fi'),('Animation'),('Thriller'),('Drama'),('Comedy'),('Adventure'),('Action');
INSERT INTO halls(name,row_count,col_count) VALUES ('IMAX',6,10),('Dolby Atmos',6,10),('Classic',6,10),('VIP',4,6);
INSERT INTO movies(art,title,year,genre_id,duration,rating,age,director,description,release_date) VALUES
('dune','Dune: Part Two',2024,1,166,8.5,'16+','Denis Villeneuve','Paul joins Chani and the Fremen on Arrakis. To avenge his family, he must risk making the future he fears come true.',CURRENT_DATE-100),
('spider','Spider-Man: Across the Spider-Verse',2023,2,140,8.6,'12+','Joaquim Dos Santos, Kemp Powers & Justin K. Thompson','Miles Morales meets a whole society of Spider-People. When they disagree on who can be saved, Miles sets his own course across the multiverse.',CURRENT_DATE-100),
('batman','The Batman',2022,3,176,7.8,'16+','Matt Reeves','A string of cryptic clues draws Batman into Gotham’s underworld and forces him to reckon with his family’s past.',CURRENT_DATE-100),
('inside','Inside Out 2',2024,2,96,7.6,'6+','Kelsey Mann','Riley is off to hockey camp. Back at headquarters, Joy and the gang face an unfamiliar feeling called Anxiety.',CURRENT_DATE-100),
('oppenheimer','Oppenheimer',2023,4,180,8.3,'16+','Christopher Nolan','A physicist leads a secret wartime project. Years later, a hearing forces him to revisit the choices that changed his life.',CURRENT_DATE-100),
('interstellar','Interstellar',2014,1,169,8.7,'12+','Christopher Nolan','As Earth becomes uninhabitable, a pilot leaves his family behind to search for a new home beyond the stars.',CURRENT_DATE-100),
('blade','Blade Runner 2049',2017,1,164,8,'18+','Denis Villeneuve','Officer K uncovers a buried secret that sends him across a fading Los Angeles in search of a missing blade runner.',CURRENT_DATE-100),
('flow','Flow',2024,2,85,7.9,'6+','Gints Zilbalodis','As the waters rise, a solitary cat finds refuge on a sailboat with a curious crew of animals.',CURRENT_DATE-100),
('grand','The Grand Budapest Hotel',2014,5,100,8.1,'16+','Wes Anderson','A concierge and his loyal lobby boy become unlikely suspects in an adventure involving a missing painting and a vast inheritance.',CURRENT_DATE-100),
('tenet','Tenet',2020,3,150,7.3,'16+','Christopher Nolan','An agent tracks a trail of objects moving backwards through time and discovers a threat from the future.',CURRENT_DATE-100),
('soul','Soul',2020,2,100,8,'6+','Pete Docter & Kemp Powers','A jazz pianist gets his big break, only to find himself guiding a reluctant soul on a journey through life’s small pleasures.',CURRENT_DATE+8);
-- Schedule relative to the first run, with three months of sales history.
INSERT INTO sessions(movie_id,hall_id,starts_at,price)
SELECT CASE WHEN d>=8 AND h=3 AND k=0 THEN 11
            ELSE 1+mod((h-1)*5+mod(k+2*((h-1)/2),5)+d*3+400,10) END,
       h,current_date+d+(ARRAY[time '09:30','13:00','16:30','20:00','23:15'])[k+1],
       (ARRAY[3500,2800,2200,4800])[h]
FROM generate_series(-90,14) d CROSS JOIN generate_series(1,4) h CROSS JOIN generate_series(0,4) k
ORDER BY d,h,k;
INSERT INTO bookings(user_id,session_id,status,created_at)
SELECT 3+(s.id+i)%3,s.id,
       CASE WHEN (s.id+i)%9=0 THEN 'cancelled'
            WHEN s.starts_at>localtimestamp AND (s.id+i)%3=0 THEN 'pending' ELSE 'confirmed' END,
       least(localtimestamp, s.starts_at - (s.id%4+1)*interval '1 day')
FROM sessions s CROSS JOIN LATERAL generate_series(1,s.id%4) i
WHERE s.starts_at::date <= current_date+2 ORDER BY s.id,i;
WITH ranked AS (
  SELECT *,row_number() OVER (PARTITION BY session_id ORDER BY id) AS rn FROM bookings
)
INSERT INTO booking_seats(booking_id,seat_id,unit_price)
SELECT b.id,st.id,s.price FROM ranked b JOIN sessions s ON s.id=b.session_id
JOIN seats st ON st.hall_id=s.hall_id AND st.label IN
(chr(65+b.rn::int)||'3', CASE WHEN b.id%3<>0 THEN chr(65+b.rn::int)||'4' END);

INSERT INTO reviews(user_id,movie_id,rating,text) VALUES
(3,6,10,'The organ score filled the entire room. I stayed through the credits.'),
(4,6,9,'The messages from home still get me every time.'),
(5,1,9,'The sound of the desert alone was worth the IMAX ticket.'),
(3,2,10,'I kept spotting new details in every world.'),
(4,3,8,'A great rainy detective story.');
INSERT INTO news(movie_id,title,text,published_at) VALUES
(11,'Soul returns for a family weekend','Join us for a family matinee in our Classic hall.',now()),
(6,'Interstellar is back on the big screen','Watch our Christopher Nolan retrospective in IMAX and Dolby Atmos.',now()-interval '2 days'),
(2,'Inside the art of the Spider-Verse','See the watercolor backgrounds and cut-paper edges of a comic book world in motion.',now()-interval '4 days');

UPDATE users SET password_hash='scrypt:32768:8:1$0HWhHKnRqX1Rb1NK$2fa614e6d87c30d4949a6a2dd8af4079f6e539e68427f73052856d72c96cfa231ec3020c300ecd792f680e66dbdab574a52d3178cf22364cb85afcaea28f0a79' WHERE email='viewer@levelup.test';

UPDATE users SET password_hash='scrypt:32768:8:1$m7i89pQwqjpvgmF2$c163abfd3d13985affe025dcafc7673f7f9f3deb14ed7ec6eb61c225ff9cf60fb9903e941e388bf05039d090bf1f5da879b051905fa72702ebf5be03fe4c9047' WHERE email='admin@levelup.test';

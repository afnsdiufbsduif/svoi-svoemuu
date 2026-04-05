import aiosqlite

DB_PATH = "bot.db"

async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript("""
        CREATE TABLE IF NOT EXISTS masters (
            user_id     INTEGER PRIMARY KEY,
            name        TEXT NOT NULL,
            category    TEXT NOT NULL,
            about       TEXT DEFAULT '',
            phone       TEXT DEFAULT '',
            payment     TEXT DEFAULT 'Наличными',
            photo_id    TEXT DEFAULT '',
            is_active   INTEGER DEFAULT 1,
            created_at  TEXT DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS services (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            master_id   INTEGER NOT NULL,
            title       TEXT NOT NULL,
            duration    INTEGER NOT NULL,
            price       INTEGER NOT NULL,
            FOREIGN KEY (master_id) REFERENCES masters(user_id)
        );
        CREATE TABLE IF NOT EXISTS schedule (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            master_id   INTEGER NOT NULL,
            weekday     TEXT NOT NULL,
            time_from   TEXT NOT NULL,
            time_to     TEXT NOT NULL,
            UNIQUE(master_id, weekday),
            FOREIGN KEY (master_id) REFERENCES masters(user_id)
        );
        CREATE TABLE IF NOT EXISTS bookings (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            client_id    INTEGER NOT NULL,
            client_name  TEXT NOT NULL,
            client_phone TEXT DEFAULT '',
            master_id    INTEGER NOT NULL,
            service_id   INTEGER NOT NULL,
            date         TEXT NOT NULL,
            time         TEXT NOT NULL,
            payment      TEXT DEFAULT '',
            status       TEXT DEFAULT 'pending',
            reminded     INTEGER DEFAULT 0,
            created_at   TEXT DEFAULT (datetime('now')),
            FOREIGN KEY (master_id) REFERENCES masters(user_id),
            FOREIGN KEY (service_id) REFERENCES services(id)
        );
        CREATE TABLE IF NOT EXISTS reviews (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            booking_id  INTEGER NOT NULL UNIQUE,
            client_id   INTEGER NOT NULL,
            master_id   INTEGER NOT NULL,
            rating      INTEGER NOT NULL,
            comment     TEXT DEFAULT '',
            created_at  TEXT DEFAULT (datetime('now')),
            FOREIGN KEY (booking_id) REFERENCES bookings(id)
        );
        """)
        await db.commit()

async def get_master(user_id):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM masters WHERE user_id=?", (user_id,)) as c:
            return await c.fetchone()

async def upsert_master(user_id, name, category, about="", phone="", payment="Наличными", photo_id=""):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            INSERT INTO masters (user_id,name,category,about,phone,payment,photo_id)
            VALUES (?,?,?,?,?,?,?)
            ON CONFLICT(user_id) DO UPDATE SET
              name=excluded.name, category=excluded.category, about=excluded.about,
              phone=excluded.phone, payment=excluded.payment, photo_id=excluded.photo_id
        """, (user_id, name, category, about, phone, payment, photo_id))
        await db.commit()

async def set_master_active(user_id, active):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE masters SET is_active=? WHERE user_id=?", (int(active), user_id))
        await db.commit()

async def get_masters_by_category(category):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT m.*, ROUND(AVG(r.rating),1) as avg_rating, COUNT(r.id) as review_count
            FROM masters m LEFT JOIN reviews r ON r.master_id=m.user_id
            WHERE m.category=? AND m.is_active=1
            GROUP BY m.user_id ORDER BY avg_rating DESC
        """, (category,)) as c:
            return await c.fetchall()

async def get_all_masters():
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT m.*, ROUND(AVG(r.rating),1) as avg_rating, COUNT(r.id) as review_count
            FROM masters m LEFT JOIN reviews r ON r.master_id=m.user_id
            WHERE m.is_active=1
            GROUP BY m.user_id
        """) as c:
            return await c.fetchall()

async def get_services(master_id):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM services WHERE master_id=?", (master_id,)) as c:
            return await c.fetchall()

async def add_service(master_id, title, duration, price):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT INTO services (master_id,title,duration,price) VALUES (?,?,?,?)",
                         (master_id, title, duration, price))
        await db.commit()

async def delete_service(svc_id, master_id):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM services WHERE id=? AND master_id=?", (svc_id, master_id))
        await db.commit()

async def get_schedule(master_id):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM schedule WHERE master_id=?", (master_id,)) as c:
            return await c.fetchall()

async def set_schedule_day(master_id, weekday, time_from, time_to):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            INSERT INTO schedule (master_id,weekday,time_from,time_to) VALUES (?,?,?,?)
            ON CONFLICT(master_id,weekday) DO UPDATE SET time_from=excluded.time_from, time_to=excluded.time_to
        """, (master_id, weekday, time_from, time_to))
        await db.commit()

async def delete_schedule_day(master_id, weekday):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM schedule WHERE master_id=? AND weekday=?", (master_id, weekday))
        await db.commit()

async def get_booked_times(master_id, date):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT b.time, s.duration FROM bookings b
            JOIN services s ON s.id=b.service_id
            WHERE b.master_id=? AND b.date=? AND b.status NOT IN ('cancelled')
        """, (master_id, date)) as c:
            return await c.fetchall()

async def create_booking(client_id, client_name, client_phone, master_id, service_id, date, time, payment=""):
    async with aiosqlite.connect(DB_PATH) as db:
        c = await db.execute("""
            INSERT INTO bookings (client_id,client_name,client_phone,master_id,service_id,date,time,payment)
            VALUES (?,?,?,?,?,?,?,?)
        """, (client_id, client_name, client_phone, master_id, service_id, date, time, payment))
        await db.commit()
        return c.lastrowid

async def get_booking(bid):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM bookings WHERE id=?", (bid,)) as c:
            return await c.fetchone()

async def update_booking_status(bid, status):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE bookings SET status=? WHERE id=?", (status, bid))
        await db.commit()

async def get_master_bookings(master_id, status_filter=None):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        if status_filter:
            q = "SELECT b.*,s.title,s.price,s.duration FROM bookings b JOIN services s ON s.id=b.service_id WHERE b.master_id=? AND b.status=? ORDER BY b.date,b.time"
            async with db.execute(q, (master_id, status_filter)) as c:
                return await c.fetchall()
        else:
            q = "SELECT b.*,s.title,s.price,s.duration FROM bookings b JOIN services s ON s.id=b.service_id WHERE b.master_id=? AND b.status IN ('pending','confirmed') ORDER BY b.date,b.time"
            async with db.execute(q, (master_id,)) as c:
                return await c.fetchall()

async def get_client_bookings(client_id):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT b.*,s.title,s.price,m.name as master_name,m.phone as master_phone,m.category
            FROM bookings b JOIN services s ON s.id=b.service_id JOIN masters m ON m.user_id=b.master_id
            WHERE b.client_id=? ORDER BY b.date DESC,b.time DESC LIMIT 30
        """, (client_id,)) as c:
            return await c.fetchall()

async def get_upcoming_unreminded(hours_before):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT b.*,s.title,m.name as master_name,m.phone as master_phone
            FROM bookings b JOIN services s ON s.id=b.service_id JOIN masters m ON m.user_id=b.master_id
            WHERE b.status='confirmed' AND b.reminded=0
              AND datetime(b.date||' '||b.time) <= datetime('now',? || ' hours')
              AND datetime(b.date||' '||b.time) > datetime('now')
        """, (str(hours_before),)) as c:
            return await c.fetchall()

async def mark_reminded(bid):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE bookings SET reminded=1 WHERE id=?", (bid,))
        await db.commit()

async def add_review(booking_id, client_id, master_id, rating, comment=""):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            INSERT OR IGNORE INTO reviews (booking_id,client_id,master_id,rating,comment)
            VALUES (?,?,?,?,?)
        """, (booking_id, client_id, master_id, rating, comment))
        await db.commit()

async def get_master_reviews(master_id, limit=5):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT r.*,b.client_name FROM reviews r JOIN bookings b ON b.id=r.booking_id
            WHERE r.master_id=? ORDER BY r.created_at DESC LIMIT ?
        """, (master_id, limit)) as c:
            return await c.fetchall()

async def get_master_stats(master_id):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT
              COUNT(CASE WHEN status='done' THEN 1 END) as done_count,
              COALESCE(SUM(CASE WHEN status='done' THEN s.price ELSE 0 END),0) as total_earned,
              COUNT(CASE WHEN status IN ('pending','confirmed') THEN 1 END) as upcoming_count
            FROM bookings b LEFT JOIN services s ON s.id=b.service_id
            WHERE b.master_id=?
        """, (master_id,)) as c:
            return await c.fetchone()

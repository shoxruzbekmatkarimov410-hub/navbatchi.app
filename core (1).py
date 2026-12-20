"""Navbatchi: asosiy mantiq (baza, parol, token, navbat qoidalari).
Faqat Python standart kutubxonasi. Web qatlami main.py da."""
import base64, hashlib, hmac, json, os, secrets, sqlite3, time
from contextlib import contextmanager
from datetime import datetime

DB = os.getenv("KNT_DB", "navbatchi.db")
AVG_MIN = 12  # bitta bemorga o'rtacha daqiqa (keyin real ma'lumotdan hisoblanadi)


def _secret():
    s = os.getenv("KNT_SECRET")
    if s:
        return s.encode()
    f = ".secret_key"
    if not os.path.exists(f):
        fd = os.open(f, os.O_WRONLY | os.O_CREAT, 0o600)
        with os.fdopen(fd, "w") as fh:
            fh.write(secrets.token_hex(32))
    return open(f).read().strip().encode()


SECRET = _secret()


@contextmanager
def db():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    try:
        yield con
        con.commit()
    finally:
        con.close()


SCHEMA = """
CREATE TABLE IF NOT EXISTS doctors(
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, specialty TEXT NOT NULL,
  experience INTEGER DEFAULT 0, room INTEGER, languages TEXT DEFAULT 'uz',
  status TEXT NOT NULL DEFAULT 'free' CHECK(status IN('free','busy','break')));
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, pw_hash TEXT NOT NULL,
  role TEXT NOT NULL CHECK(role IN('owner','reception','doctor')),
  doctor_id INTEGER REFERENCES doctors(id));
CREATE TABLE IF NOT EXISTS tickets(
  id INTEGER PRIMARY KEY, no INTEGER NOT NULL, code TEXT UNIQUE NOT NULL,
  patient_name TEXT NOT NULL, phone TEXT, doctor_id INTEGER NOT NULL REFERENCES doctors(id),
  status TEXT NOT NULL DEFAULT 'wait' CHECK(status IN('wait','in','done','miss','cancel')),
  priority INTEGER NOT NULL DEFAULT 0, booked_time TEXT,
  created_at TEXT NOT NULL, called_at TEXT, done_at TEXT, rating INTEGER);
CREATE INDEX IF NOT EXISTS ix_t ON tickets(doctor_id, status);
CREATE TABLE IF NOT EXISTS audit(
  id INTEGER PRIMARY KEY, ts TEXT NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL, detail TEXT);
CREATE TABLE IF NOT EXISTS tg_links(
  code TEXT PRIMARY KEY REFERENCES tickets(code), chat_id INTEGER NOT NULL,
  lang TEXT NOT NULL DEFAULT 'uz', sent TEXT NOT NULL DEFAULT '');
CREATE INDEX IF NOT EXISTS ix_tg_chat ON tg_links(chat_id);
"""

SEED = [("Dr. Aziza Karimova", "Stomatolog", 12, 1, "uz, ru"),
        ("Dr. Jasur Rahimov", "Urolog", 9, 2, "uz, ru, en"),
        ("Dr. Malika Yusupova", "Ginekolog", 15, 3, "uz, ru"),
        ("Dr. Sherzod Ortiqov", "Terapevt", 7, 4, "uz, ru"),
        ("Dr. Dilnoza Aliyeva", "Nevrolog", 11, 5, "uz, ru, en")]


def now():
    return datetime.now().isoformat(timespec="seconds")


# ---------- parol va token ----------
def hash_pw(pw, salt=None):
    salt = salt or secrets.token_bytes(16)
    h = hashlib.scrypt(pw.encode(), salt=salt, n=2**14, r=8, p=1)
    return salt.hex() + ":" + h.hex()


def check_pw(pw, stored):
    salt = bytes.fromhex(stored.split(":")[0])
    return hmac.compare_digest(hash_pw(pw, salt), stored)


def make_token(user, ttl=8 * 3600):
    body = json.dumps({"u": user["username"], "r": user["role"], "d": user["doctor_id"],
                       "exp": int(time.time()) + ttl}).encode()
    b = base64.urlsafe_b64encode(body).decode()
    sig = hmac.new(SECRET, b.encode(), hashlib.sha256).hexdigest()
    return b + "." + sig


def read_token(tok):
    """Yaroqli bo'lsa {'u','r','d'} qaytaradi, aks holda None."""
    try:
        b, sig = tok.split(".")
        good = hmac.new(SECRET, b.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, good):
            return None
        p = json.loads(base64.urlsafe_b64decode(b))
        return p if p["exp"] > time.time() else None
    except Exception:
        return None


# ---------- boshlang'ich holat ----------
def init_db():
    """Birinchi ishga tushirishda jadval, shifokorlar va owner/reception yaratadi.
    Parollar tasodifiy, faqat bir marta chiqariladi. Yangi yaratilgan parollarni qaytaradi."""
    created = {}
    with db() as c:
        c.executescript(SCHEMA)
        if not c.execute("SELECT 1 FROM users").fetchone():
            for role in ("owner", "reception"):
                pw = secrets.token_urlsafe(9)
                c.execute("INSERT INTO users(username,pw_hash,role) VALUES(?,?,?)", (role, hash_pw(pw), role))
                created[role] = pw
        if not c.execute("SELECT 1 FROM doctors").fetchone():
            c.executemany("INSERT INTO doctors(name,specialty,experience,room,languages) VALUES(?,?,?,?,?)", SEED)
    return created


def audit(c, actor, action, detail=""):
    c.execute("INSERT INTO audit(ts,actor,action,detail) VALUES(?,?,?,?)", (now(), actor, action, detail))


# ---------- navbat qoidalari ----------
def create_ticket(c, name, doctor_id, phone=None, priority=0, booked_time=None):
    if not c.execute("SELECT 1 FROM doctors WHERE id=?", (doctor_id,)).fetchone():
        raise ValueError("Shifokor topilmadi")
    today = datetime.now().strftime("%Y-%m-%d")
    no = c.execute("SELECT COALESCE(MAX(no),0)+1 FROM tickets WHERE substr(created_at,1,10)=?", (today,)).fetchone()[0]
    code = secrets.token_urlsafe(8)
    c.execute("INSERT INTO tickets(no,code,patient_name,phone,doctor_id,priority,booked_time,created_at)"
              " VALUES(?,?,?,?,?,?,?,?)", (no, code, name.strip(), phone, doctor_id, int(bool(priority)), booked_time, now()))
    return no, code


def advance(c, doctor_id):
    """Shifokor 'Keyingi bemor' bosdi: joriy bemor tugaydi, navbatdagisi chaqiriladi."""
    t = now()
    c.execute("UPDATE tickets SET status='done', done_at=? WHERE doctor_id=? AND status='in'", (t, doctor_id))
    nxt = c.execute("SELECT id,no FROM tickets WHERE doctor_id=? AND status='wait'"
                    " ORDER BY priority DESC, no ASC LIMIT 1", (doctor_id,)).fetchone()
    if nxt:
        c.execute("UPDATE tickets SET status='in', called_at=? WHERE id=?", (t, nxt["id"]))
        c.execute("UPDATE doctors SET status='busy' WHERE id=?", (doctor_id,))
        return nxt["no"]
    c.execute("UPDATE doctors SET status='free' WHERE id=? AND status!='break'", (doctor_id,))
    return None


def miss_next(c, doctor_id):
    nxt = c.execute("SELECT id,no FROM tickets WHERE doctor_id=? AND status='wait'"
                    " ORDER BY priority DESC, no ASC LIMIT 1", (doctor_id,)).fetchone()
    if nxt:
        c.execute("UPDATE tickets SET status='miss' WHERE id=?", (nxt["id"],))
        return nxt["no"]
    return None


def public_ticket(c, code):
    """Bemorga ko'rinadigan ma'lumot: faqat o'z navbati, ortiqcha shaxsiy ma'lumotsiz."""
    t = c.execute("SELECT t.*, d.name dname, d.room, d.specialty FROM tickets t"
                  " JOIN doctors d ON d.id=t.doctor_id WHERE t.code=?", (code,)).fetchone()
    if not t:
        return None
    ahead = 0
    if t["status"] == "wait":
        ahead = c.execute("SELECT COUNT(*) FROM tickets WHERE doctor_id=? AND status='wait' AND"
                          " (priority>? OR (priority=? AND no<?))",
                          (t["doctor_id"], t["priority"], t["priority"], t["no"])).fetchone()[0]
        ahead += c.execute("SELECT COUNT(*) FROM tickets WHERE doctor_id=? AND status='in'", (t["doctor_id"],)).fetchone()[0]
    return {"no": t["no"], "status": t["status"], "doctor": t["dname"], "specialty": t["specialty"],
            "room": t["room"], "ahead": ahead, "wait_minutes": ahead * AVG_MIN, "booked_time": t["booked_time"]}


def stats(c):
    today = datetime.now().strftime("%Y-%m-%d")
    rows = c.execute("SELECT d.id, d.name, COUNT(t.id) served FROM doctors d LEFT JOIN tickets t"
                     " ON t.doctor_id=d.id AND t.status='done' AND substr(t.created_at,1,10)=? GROUP BY d.id", (today,)).fetchall()
    waits = [(datetime.fromisoformat(r["called_at"]) - datetime.fromisoformat(r["created_at"])).total_seconds() / 60
             for r in c.execute("SELECT created_at,called_at FROM tickets WHERE called_at IS NOT NULL"
                                " AND substr(created_at,1,10)=?", (today,))]
    hours = {r[0]: r[1] for r in c.execute("SELECT substr(created_at,12,2), COUNT(*) FROM tickets"
                                            " WHERE substr(created_at,1,10)=? GROUP BY 1", (today,))}
    return {"served_total": sum(r["served"] for r in rows),
            "per_doctor": [{"doctor": r["name"], "served": r["served"]} for r in rows],
            "avg_wait_minutes": round(sum(waits) / len(waits), 1) if waits else 0,
            "missed": c.execute("SELECT COUNT(*) FROM tickets WHERE status='miss' AND substr(created_at,1,10)=?", (today,)).fetchone()[0],
            "waiting_now": c.execute("SELECT COUNT(*) FROM tickets WHERE status='wait'").fetchone()[0],
            "tickets_by_hour": hours}


# ---------- Telegram eslatmalar (SMS o'rniga) ----------
def tg_link(c, code, chat_id, lang="uz"):
    """Bemor botni navbat havolasi orqali ochganda, navbatni uning Telegram chatiga bog'laydi."""
    if not c.execute("SELECT 1 FROM tickets WHERE code=?", (code,)).fetchone():
        return None
    info = public_ticket(c, code)
    sent = "near" if info["status"] == "wait" and info["ahead"] <= 1 else ""
    c.execute("INSERT INTO tg_links(code,chat_id,lang,sent) VALUES(?,?,?,?) ON CONFLICT(code) DO UPDATE"
              " SET chat_id=excluded.chat_id, lang=excluded.lang", (code, chat_id, lang, sent))
    return info


def tg_set_lang(c, chat_id, lang):
    c.execute("UPDATE tg_links SET lang=? WHERE chat_id=?", (lang, chat_id))


def tg_unlink(c, chat_id):
    c.execute("DELETE FROM tg_links WHERE chat_id=?", (chat_id,))


def tg_current(c, chat_id):
    """Chatning oxirgi faol navbati: (kod, til, ma'lumot) yoki None."""
    r = c.execute("SELECT l.code, l.lang FROM tg_links l JOIN tickets t ON t.code=l.code"
                  " WHERE l.chat_id=? ORDER BY t.id DESC LIMIT 1", (chat_id,)).fetchone()
    return (r["code"], r["lang"], public_ticket(c, r["code"])) if r else None


def tg_due(c):
    """Hozir yuborilishi kerak xabarlar. Har hodisa (near/in/done/miss) bir marta yuboriladi."""
    c.execute("DELETE FROM tg_links WHERE code IN (SELECT code FROM tickets WHERE status='cancel')")
    out = []
    for r in c.execute("SELECT code, chat_id, lang, sent FROM tg_links").fetchall():
        info = public_ticket(c, r["code"])
        if not info:
            continue
        ev = {"in": "in", "done": "done", "miss": "miss"}.get(info["status"]) or \
             ("near" if info["status"] == "wait" and info["ahead"] <= 1 else None)
        sent = set(filter(None, r["sent"].split(",")))
        if ev and ev not in sent:
            out.append({"chat_id": r["chat_id"], "lang": r["lang"], "event": ev, "info": info})
            if ev in ("done", "miss"):
                c.execute("DELETE FROM tg_links WHERE code=?", (r["code"],))
            else:
                sent.add(ev)
                c.execute("UPDATE tg_links SET sent=? WHERE code=?", (",".join(sorted(sent)), r["code"]))
    return out

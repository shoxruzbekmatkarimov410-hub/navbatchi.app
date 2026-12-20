"""Navbatchi web API (FastAPI).
Ishga tushirish:  uvicorn main:app --reload
Hujjat/sinash:    http://127.0.0.1:8000/docs
"""
import os
import time
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel, Field

import core

# ---------- yordamchilar ----------
hits = {}


def limit(key, n, per):
    """Oddiy tezlik chegarasi (parol topishga va spamga qarshi)."""
    t = time.time()
    h = [x for x in hits.get(key, []) if t - x < per]
    if len(h) >= n:
        raise HTTPException(429, "Juda ko'p urinish, biroz kuting")
    h.append(t)
    hits[key] = h


clients = set()


async def notify():
    """Ekranlar (admin, TV, bemor) 'changed' xabarini olib, ma'lumotni qayta so'raydi."""
    for ws in list(clients):
        try:
            await ws.send_text("changed")
        except Exception:
            clients.discard(ws)


@asynccontextmanager
async def lifespan(app):
    for role, pw in core.init_db().items():
        print(f"[BIRINCHI ISHGA TUSHIRISH] login: {role}   parol: {pw}   (faqat bir marta ko'rsatiladi, saqlab qo'ying)")
    yield


app = FastAPI(title="Navbatchi API", lifespan=lifespan)
oauth = OAuth2PasswordBearer(tokenUrl="auth/login")


def current(tok: str = Depends(oauth)):
    u = core.read_token(tok)
    if not u:
        raise HTTPException(401, "Token yaroqsiz yoki muddati tugagan")
    return u


def need(*roles):
    def dep(u=Depends(current)):
        if u["r"] not in roles:
            raise HTTPException(403, "Ruxsat yo'q")
        return u
    return dep


STAFF = ("owner", "reception")


# ---------- modellar ----------
class TicketIn(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    phone: Optional[str] = Field(default=None, max_length=20)
    doctor_id: int
    booked_time: Optional[str] = Field(default=None, max_length=5)


class StaffTicketIn(TicketIn):
    priority: bool = False


class RatingIn(BaseModel):
    rating: int = Field(ge=1, le=5)


class DoctorIn(BaseModel):
    name: str = Field(min_length=2, max_length=60)
    specialty: str = Field(min_length=2, max_length=30)
    experience: int = Field(ge=0, le=60, default=0)
    room: int
    languages: str = "uz"
    username: Optional[str] = Field(default=None, min_length=3, max_length=30)
    password: Optional[str] = Field(default=None, min_length=8, max_length=100)


# ---------- kirish ----------
@app.post("/auth/login")
async def login(request: Request, f: OAuth2PasswordRequestForm = Depends()):
    limit(("login", request.client.host, f.username), 5, 300)
    with core.db() as c:
        u = c.execute("SELECT * FROM users WHERE username=?", (f.username,)).fetchone()
        ok = bool(u) and core.check_pw(f.password, u["pw_hash"])
        core.audit(c, f.username[:30], "login_ok" if ok else "login_fail", request.client.host)
    if not ok:
        raise HTTPException(401, "Login yoki parol xato")
    return {"access_token": core.make_token(u), "token_type": "bearer", "role": u["role"], "doctor_id": u["doctor_id"]}


# ---------- bemor (kirish shart emas) ----------
@app.get("/public/doctors")
async def public_doctors(specialty: Optional[str] = None):
    with core.db() as c:
        sql = "SELECT id,name,specialty,experience,room,languages,status FROM doctors"
        rows = c.execute(sql + (" WHERE specialty=?" if specialty else ""), (specialty,) if specialty else ()).fetchall()
        out = []
        for r in rows:
            w = c.execute("SELECT COUNT(*) FROM tickets WHERE doctor_id=? AND status='wait'", (r["id"],)).fetchone()[0]
            out.append({**dict(r), "waiting": w, "wait_minutes": w * core.AVG_MIN})
        return out


@app.post("/public/tickets")
async def public_book(body: TicketIn, request: Request):
    limit(("book", request.client.host), 10, 60)
    try:
        with core.db() as c:
            no, code = core.create_ticket(c, body.name, body.doctor_id, body.phone, 0, body.booked_time)
    except ValueError as e:
        raise HTTPException(404, str(e))
    await notify()
    return {"no": no, "code": code}


@app.get("/public/tickets/{code}")
async def public_status(code: str, request: Request):
    limit(("status", request.client.host), 60, 60)
    with core.db() as c:
        t = core.public_ticket(c, code)
    if not t:
        raise HTTPException(404, "Navbat topilmadi")
    bot = os.getenv("TELEGRAM_BOT_USERNAME")
    if bot:  # bemor shu havola orqali Telegram eslatmasini yoqadi
        t["tg_link"] = f"https://t.me/{bot}?start={code}"
    return t


@app.post("/public/tickets/{code}/rating")
async def public_rate(code: str, body: RatingIn, request: Request):
    limit(("rate", request.client.host), 10, 60)
    with core.db() as c:
        cur = c.execute("UPDATE tickets SET rating=? WHERE code=? AND status='done'", (body.rating, code))
    if not cur.rowcount:
        raise HTTPException(409, "Baho faqat qabul tugagach beriladi")
    return {"ok": True}


# ---------- resepshn / egasi ----------
@app.get("/queue")
async def queue(u=Depends(need(*STAFF))):
    with core.db() as c:
        rows = c.execute("SELECT t.id,t.no,t.patient_name,t.phone,t.status,t.priority,t.booked_time,"
                         "t.doctor_id,d.name doctor FROM tickets t JOIN doctors d ON d.id=t.doctor_id"
                         " WHERE t.status IN('wait','in') ORDER BY t.doctor_id, t.status DESC, t.priority DESC, t.no").fetchall()
        return [dict(r) for r in rows]


@app.post("/queue")
async def queue_add(body: StaffTicketIn, u=Depends(need(*STAFF))):
    try:
        with core.db() as c:
            no, code = core.create_ticket(c, body.name, body.doctor_id, body.phone, body.priority, body.booked_time)
            core.audit(c, u["u"], "ticket_add", f"no={no} doctor={body.doctor_id} priority={body.priority}")
    except ValueError as e:
        raise HTTPException(404, str(e))
    await notify()
    return {"no": no, "code": code}


@app.delete("/queue/{ticket_id}")
async def queue_cancel(ticket_id: int, u=Depends(need(*STAFF))):
    with core.db() as c:
        cur = c.execute("UPDATE tickets SET status='cancel' WHERE id=? AND status='wait'", (ticket_id,))
        core.audit(c, u["u"], "ticket_cancel", str(ticket_id))
    if not cur.rowcount:
        raise HTTPException(404, "Kutayotgan navbat topilmadi")
    await notify()
    return {"ok": True}


@app.post("/doctors/{doctor_id}/break")
async def toggle_break(doctor_id: int, u=Depends(need(*STAFF))):
    with core.db() as c:
        d = c.execute("SELECT status FROM doctors WHERE id=?", (doctor_id,)).fetchone()
        if not d:
            raise HTTPException(404, "Shifokor topilmadi")
        if d["status"] == "busy":
            raise HTTPException(409, "Shifokor bemor bilan band")
        new = "free" if d["status"] == "break" else "break"
        c.execute("UPDATE doctors SET status=? WHERE id=?", (new, doctor_id))
        core.audit(c, u["u"], "doctor_status", f"{doctor_id}->{new}")
    await notify()
    return {"status": new}


# ---------- shifokor ----------
@app.get("/me/queue")
async def my_queue(u=Depends(need("doctor"))):
    with core.db() as c:
        rows = c.execute("SELECT id,no,patient_name,status,priority,booked_time FROM tickets WHERE doctor_id=?"
                         " AND status IN('wait','in') ORDER BY status DESC, priority DESC, no", (u["d"],)).fetchall()
        return [dict(r) for r in rows]


@app.post("/me/next")
async def my_next(u=Depends(need("doctor"))):
    with core.db() as c:
        no = core.advance(c, u["d"])
        core.audit(c, u["u"], "next", f"called={no}")
    await notify()
    return {"called": no}


@app.post("/me/miss")
async def my_miss(u=Depends(need("doctor"))):
    with core.db() as c:
        no = core.miss_next(c, u["d"])
        core.audit(c, u["u"], "miss", f"no={no}")
    await notify()
    return {"missed": no}


# ---------- egasi ----------
@app.post("/doctors")
async def add_doctor(body: DoctorIn, u=Depends(need("owner"))):
    with core.db() as c:
        cur = c.execute("INSERT INTO doctors(name,specialty,experience,room,languages) VALUES(?,?,?,?,?)",
                        (body.name, body.specialty, body.experience, body.room, body.languages))
        did = cur.lastrowid
        if body.username and body.password:
            try:
                c.execute("INSERT INTO users(username,pw_hash,role,doctor_id) VALUES(?,?,?,?)",
                          (body.username, core.hash_pw(body.password), "doctor", did))
            except Exception:
                raise HTTPException(409, "Bu login band")
        core.audit(c, u["u"], "doctor_add", f"{did} {body.name}")
    await notify()
    return {"id": did}


@app.get("/stats")
async def stats(u=Depends(need("owner"))):
    with core.db() as c:
        return core.stats(c)


@app.get("/audit")
async def audit_log(u=Depends(need("owner"))):
    with core.db() as c:
        return [dict(r) for r in c.execute("SELECT ts,actor,action,detail FROM audit ORDER BY id DESC LIMIT 200")]


# ---------- jonli yangilanish ----------
@app.websocket("/ws")
async def ws(sock: WebSocket):
    await sock.accept()
    clients.add(sock)
    try:
        while True:
            await sock.receive_text()
    except WebSocketDisconnect:
        clients.discard(sock)

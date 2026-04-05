"""
FastAPI сервер: отдаёт Mini App и предоставляет /api/* для бота и фронтенда.
"""
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse
import database as db
from config import CATEGORIES

app = FastAPI()
app.mount("/app", StaticFiles(directory="webapp", html=True), name="webapp")

@app.on_event("startup")
async def startup():
    await db.init_db()

# ─── Masters ──────────────────────────────────────────────

@app.get("/api/masters")
async def get_masters(category: str = None):
    if category:
        rows = await db.get_masters_by_category(category)
    else:
        rows = await db.get_all_masters()
    return [dict(r) for r in rows]

@app.get("/api/master/{user_id}")
async def get_master(user_id: int):
    m = await db.get_master(user_id)
    if not m: return JSONResponse({"error": "not found"}, 404)
    services = await db.get_services(user_id)
    reviews = await db.get_master_reviews(user_id)
    return {"master": dict(m), "services": [dict(s) for s in services], "reviews": [dict(r) for r in reviews]}

@app.post("/api/master/register")
async def register_master(req: Request):
    d = await req.json()
    await db.upsert_master(
        user_id=d["user_id"], name=d["name"], category=d["category"],
        about=d.get("about",""), phone=d.get("phone",""),
        payment=d.get("payment","Наличными"), photo_id=d.get("photo_id","")
    )
    return {"ok": True}

@app.post("/api/master/toggle")
async def toggle_master(req: Request):
    d = await req.json()
    await db.set_master_active(d["user_id"], d["active"])
    return {"ok": True}

# ─── Services ─────────────────────────────────────────────

@app.post("/api/service/add")
async def add_service(req: Request):
    d = await req.json()
    await db.add_service(d["master_id"], d["title"], d["duration"], d["price"])
    return {"ok": True}

@app.post("/api/service/delete")
async def del_service(req: Request):
    d = await req.json()
    await db.delete_service(d["service_id"], d["master_id"])
    return {"ok": True}

# ─── Schedule ─────────────────────────────────────────────

@app.get("/api/schedule/{master_id}")
async def get_schedule(master_id: int):
    rows = await db.get_schedule(master_id)
    return [dict(r) for r in rows]

@app.post("/api/schedule/set")
async def set_schedule(req: Request):
    d = await req.json()
    await db.set_schedule_day(d["master_id"], d["weekday"], d["time_from"], d["time_to"])
    return {"ok": True}

@app.post("/api/schedule/delete")
async def del_schedule(req: Request):
    d = await req.json()
    await db.delete_schedule_day(d["master_id"], d["weekday"])
    return {"ok": True}

# ─── Bookings ─────────────────────────────────────────────

@app.get("/api/slots/{master_id}/{date}")
async def get_slots(master_id: int, date: str):
    booked = await db.get_booked_times(master_id, date)
    return [{"time": dict(b)["time"], "duration": dict(b)["duration"]} for b in booked]

@app.post("/api/booking/create")
async def create_booking(req: Request):
    d = await req.json()
    bid = await db.create_booking(
        client_id=d["client_id"], client_name=d["client_name"],
        client_phone=d.get("client_phone",""), master_id=d["master_id"],
        service_id=d["service_id"], date=d["date"], time=d["time"],
        payment=d.get("payment","")
    )
    return {"booking_id": bid}

@app.post("/api/booking/status")
async def update_status(req: Request):
    d = await req.json()
    await db.update_booking_status(d["booking_id"], d["status"])
    return {"ok": True}

@app.get("/api/bookings/client/{client_id}")
async def client_bookings(client_id: int):
    rows = await db.get_client_bookings(client_id)
    return [dict(r) for r in rows]

@app.get("/api/bookings/master/{master_id}")
async def master_bookings(master_id: int, status: str = None):
    rows = await db.get_master_bookings(master_id, status_filter=status)
    return [dict(r) for r in rows]

@app.get("/api/stats/master/{master_id}")
async def master_stats(master_id: int):
    row = await db.get_master_stats(master_id)
    return dict(row) if row else {}

# ─── Reviews ──────────────────────────────────────────────

@app.post("/api/review/add")
async def add_review(req: Request):
    d = await req.json()
    await db.add_review(d["booking_id"], d["client_id"], d["master_id"], d["rating"], d.get("comment",""))
    return {"ok": True}

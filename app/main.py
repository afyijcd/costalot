"""Costalot: samen boodschappen doen op vakantie en de kosten eerlijk delen."""
import asyncio
import calendar
import datetime as dt
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import threading
import time
from collections import deque
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from . import ah, db, off, people, receipt, route, settle
from .parse import normalize_key, parse_items

logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"))
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("costalot")

STATIC = os.path.join(os.path.dirname(__file__), "..", "static")
MAX_HOLIDAYS = 5
MAX_ITEMS = 500
MAX_EXPENSES = 500
MIN_CODE = 12


def admin_code() -> str:
    return os.environ.get("ADMIN_CODE", "").strip()


# ---------- live updates (Server-Sent Events) ----------
class Hub:
    """Vertelt elk open scherm dat er iets is veranderd; het scherm haalt daarna zelf de stand op."""

    def __init__(self):
        self.version = int(time.time())
        self.listeners: set[asyncio.Queue] = set()
        self.loop: asyncio.AbstractEventLoop | None = None

    def _notify(self, v: int):
        for qu in list(self.listeners):
            try:
                qu.put_nowait(v)
            except asyncio.QueueFull:
                pass

    def bump(self):
        self.version += 1
        if self.loop is not None and not self.loop.is_closed():
            self.loop.call_soon_threadsafe(self._notify, self.version)


hub = Hub()


# ---------- opruimen: een maand na het sluiten is alles weg ----------
def month_later(d: dt.date) -> dt.date:
    y, m = (d.year + 1, 1) if d.month == 12 else (d.year, d.month + 1)
    return dt.date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def drop_loose_persons():
    """Wie nergens meer bij hoort, verdwijnt helemaal: naam, nummer en inlog."""
    db.run("DELETE FROM persons WHERE is_admin=0 AND id NOT IN (SELECT person_id FROM members)")


def wipe_holiday(hid: int):
    photos = [p["id"] for p in db.q("SELECT id FROM photos WHERE holiday_id=?", (hid,))]
    with db.tx():
        db.run("DELETE FROM payments WHERE holiday_id=?", (hid,))
        db.run("DELETE FROM expenses WHERE holiday_id=?", (hid,))
        db.run("DELETE FROM holidays WHERE id=?", (hid,))
        drop_loose_persons()
    for p in photos:
        receipt.remove(p)


def cleanup(today: dt.date | None = None):
    today = today or dt.date.today()
    due = db.q("SELECT id FROM holidays WHERE wipe_on IS NOT NULL AND wipe_on<=?", (today.isoformat(),))
    for h in due:
        wipe_holiday(h["id"])
        log.info("vakantie %s gewist, een maand na het sluiten", h["id"])
    # Foto's die wel gemaakt maar nooit opgeslagen zijn
    old = db.q("SELECT id FROM photos WHERE created<? AND id NOT IN (SELECT photo FROM expenses WHERE photo IS NOT NULL)",
               (db.now() - 86400,))
    for p in old:
        db.run("DELETE FROM photos WHERE id=?", (p["id"],))
        receipt.remove(p["id"])
    if due:
        with db._lock:
            db.connect().execute("PRAGMA wal_checkpoint(TRUNCATE)")
        hub.bump()


async def cleanup_worker():
    while True:
        try:
            await run_in_threadpool(cleanup)
        except Exception:
            log.exception("opruimen mislukt")
        await asyncio.sleep(3600)


@asynccontextmanager
async def lifespan(app):
    db.connect()
    if len(admin_code()) < MIN_CODE:
        log.warning("ADMIN_CODE ontbreekt of is korter dan %s tekens; inloggen als beheerder staat uit.", MIN_CODE)
    hub.loop = asyncio.get_running_loop()
    task = asyncio.create_task(cleanup_worker())
    yield
    task.cancel()
    hub.loop = None


app = FastAPI(title="Costalot", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

CSP = ("default-src 'self'; img-src 'self' blob: data:; style-src 'self' 'unsafe-inline'; media-src 'self' blob:; "
       "object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")


class Headers:
    """Veiligheidskoppen op alles, en opmaak en scripts bij elke start laten controleren.
    Pure ASGI, zodat de live-verbinding er niets van merkt."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        api = scope["path"].startswith("/api/")

        async def wrapped(message):
            if message["type"] == "http.response.start":
                h = list(message.get("headers", []))
                h += [(b"content-security-policy", CSP.encode()), (b"x-content-type-options", b"nosniff"),
                      (b"referrer-policy", b"no-referrer"), (b"x-robots-tag", b"noindex, nofollow")]
                if not any(k.lower() == b"cache-control" for k, _ in h):
                    h.append((b"cache-control", b"no-store" if api else b"no-cache"))
                message = {**message, "headers": h}
            await send(message)

        # Wijzigingen alleen vanuit de app zelf: een andere website kan deze kop niet meesturen.
        if api and scope["method"] not in ("GET", "HEAD") and not any(k == b"x-costalot" for k, _ in scope["headers"]):
            return await JSONResponse({"detail": "Niet toegestaan"}, 403)(scope, receive, wrapped)
        return await self.app(scope, receive, wrapped)


app.add_middleware(Headers)


# ---------- inloggen ----------
COOKIE = "costalot"


def h(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


def current(request: Request) -> dict | None:
    token = request.cookies.get(COOKIE, "")
    if not token:
        return None
    return db.one("SELECT p.* FROM sessions s JOIN persons p ON p.id=s.person_id WHERE s.hash=?", (h(token),))


def me(request: Request) -> dict:
    p = current(request)
    if p is None:
        raise HTTPException(401, "Niet ingelogd")
    return p


def admin(p: dict = Depends(me)) -> dict:
    if not p["is_admin"]:
        raise HTTPException(403, "Alleen de beheerder kan dit")
    return p


class Limiter:
    """Remt raden af: per apparaat 5 foute pogingen per kwartier, voor de beheerderscode samen 30."""

    WINDOW, PER_IP, TOTAL = 15 * 60, 5, 30

    def __init__(self):
        self.lock = threading.Lock()
        self.ips: dict[str, deque] = {}
        self.total: deque = deque()

    def _prune(self, now):
        for q in [self.total, *self.ips.values()]:
            while q and q[0] <= now - self.WINDOW:
                q.popleft()
        self.ips = {k: v for k, v in self.ips.items() if v}

    def check(self, ip: str, with_total: bool):
        with self.lock:
            self._prune(time.monotonic())
            if len(self.ips.get(ip, ())) >= self.PER_IP or (with_total and len(self.total) >= self.TOTAL):
                raise HTTPException(429, "Te veel foute pogingen. Probeer het over een kwartier opnieuw.")

    def failed(self, ip: str, with_total: bool):
        with self.lock:
            self.ips.setdefault(ip, deque()).append(time.monotonic())
            if with_total:
                self.total.append(time.monotonic())

    def reset(self):
        with self.lock:
            self.ips.clear()
            self.total.clear()


limiter = Limiter()


def client_ip(request: Request) -> str:
    """De Tailscale-proxy zet het echte adres achteraan; eerdere waarden kan de bezoeker verzinnen."""
    fwd = request.headers.get("x-forwarded-for", "")
    if fwd.strip():
        return fwd.split(",")[-1].strip()
    return request.client.host if request.client else "?"


def with_session(request: Request, person_id: int, body: dict) -> JSONResponse:
    old = request.cookies.get(COOKIE, "")
    if old:
        db.run("DELETE FROM sessions WHERE hash=?", (h(old),))
    token = secrets.token_urlsafe(32)
    db.run("INSERT INTO sessions(hash,person_id,created) VALUES(?,?,?)", (h(token), person_id, db.now()))
    res = JSONResponse(body)
    secure = request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https"
    res.set_cookie(COOKIE, token, max_age=400 * 86400, httponly=True, samesite="lax", secure=secure)
    return res


class Login(BaseModel):
    code: str = Field(max_length=200)


@app.post("/api/login")
def login(body: Login, request: Request):
    ip = client_ip(request)
    limiter.check(ip, True)
    code = admin_code()
    if len(code) < MIN_CODE or not hmac.compare_digest(body.code.strip().encode(), code.encode()):
        limiter.failed(ip, True)
        raise HTTPException(401, "Deze code klopt niet")
    with db.tx():
        p = db.one("SELECT * FROM persons WHERE is_admin=1")
        pid = p["id"] if p else db.run("INSERT INTO persons(is_admin) VALUES(1)")
    return with_session(request, pid, {"ok": True})


class Enter(BaseModel):
    key: str = Field(max_length=200)
    switch: bool = False


@app.post("/api/enter")
def enter(body: Enter, request: Request):
    """De eigen link uit het appje. Werkt elke keer opnieuw, op elk apparaat."""
    ip = client_ip(request)
    limiter.check(ip, False)
    m = db.one("SELECT m.*, p.name, h.name AS holiday FROM members m JOIN persons p ON p.id=m.person_id"
               " JOIN holidays h ON h.id=m.holiday_id WHERE m.token=?", (body.key.strip(),))
    if m is None:
        limiter.failed(ip, False)
        raise HTTPException(404, "Deze link werkt niet meer. Vraag de beheerder om een nieuwe.")
    out = {"holiday_id": m["holiday_id"], "holiday": m["holiday"], "name": m["name"], "joined": bool(m["joined_at"])}
    cur = current(request)
    if cur and cur["id"] == m["person_id"]:
        return out
    if cur and not body.switch:
        return {**out, "conflict": cur["name"]}
    return with_session(request, m["person_id"], out)


@app.post("/api/logout")
def logout(request: Request):
    db.run("DELETE FROM sessions WHERE hash=?", (h(request.cookies.get(COOKIE, "")),))
    res = JSONResponse({"ok": True})
    res.delete_cookie(COOKIE)
    return res


def valid_name(name: str, person_id: int | None, holidays: list[int]) -> str:
    name = people.clean_name(name)
    if not re.search(r"[^\W\d_]", name):
        raise HTTPException(400, "Vul een naam in")
    for hid in holidays:
        for m in db.q("SELECT p.id, p.name FROM members m JOIN persons p ON p.id=m.person_id WHERE m.holiday_id=?", (hid,)):
            if m["id"] != person_id and m["name"].lower() == name.lower():
                raise HTTPException(400, f"Er is al iemand die {name} heet. Zet er een letter achter.")
    return name


def holidays_of(person_id: int) -> list[int]:
    return [r["holiday_id"] for r in db.q("SELECT holiday_id FROM members WHERE person_id=?", (person_id,))]


class MePatch(BaseModel):
    name: str | None = Field(default=None, max_length=60)
    phone: str | None = Field(default=None, max_length=40)


def set_phone(person_id: int, raw: str, may_clear: bool):
    raw = raw.strip()
    phone = people.normalize_phone(raw) if raw else None
    if phone is None and (raw or not may_clear):
        raise HTTPException(400, "Dit nummer klopt niet. Begin met 06, of met + en het landnummer.")
    if phone and db.one("SELECT 1 FROM persons WHERE phone=? AND id<>?", (phone, person_id)):
        raise HTTPException(400, "Iemand anders heeft dit nummer al")
    db.run("UPDATE persons SET phone=? WHERE id=?", (phone, person_id))


@app.patch("/api/me")
def patch_me(body: MePatch, p: dict = Depends(me)):
    with db.tx():
        if body.name is not None:
            db.run("UPDATE persons SET name=? WHERE id=?", (valid_name(body.name, p["id"], holidays_of(p["id"])), p["id"]))
        if body.phone is not None and p["is_admin"]:
            set_phone(p["id"], body.phone, True)
    hub.bump()
    return {"ok": True}


# ---------- vakantie ophalen ----------
def member_of(hid: int, p: dict) -> dict:
    row = db.one("SELECT h.*, m.seen_final, m.joined_at FROM holidays h JOIN members m ON m.holiday_id=h.id"
                 " WHERE h.id=? AND m.person_id=?", (hid, p["id"]))
    if row is None:
        raise HTTPException(404, "Deze vakantie bestaat niet (meer)")
    return row


def must_be_open(hol: dict):
    if hol["closed_at"]:
        raise HTTPException(409, "De rekening is gesloten. Alleen de beheerder kan hem weer openen.")


def expenses_of(hid: int) -> list[dict]:
    rows = db.q("SELECT * FROM expenses WHERE holiday_id=? ORDER BY date DESC, id DESC", (hid,))
    shares: dict[int, dict[int, int | None]] = {}
    for s in db.q("SELECT s.* FROM shares s JOIN expenses e ON e.id=s.expense_id WHERE e.holiday_id=? ORDER BY s.person_id", (hid,)):
        shares.setdefault(s["expense_id"], {})[s["person_id"]] = s["value"]
    for r in rows:
        r["values"] = shares.get(r["id"], {})
        r["shares"] = list(r["values"])
        r["amounts"] = settle.divide(r)
        r.pop("created")
    return rows


def member_ids(hid: int) -> list[int]:
    return [r["person_id"] for r in db.q("SELECT person_id FROM members WHERE holiday_id=? ORDER BY person_id", (hid,))]


def iso(ts: float | None) -> str | None:
    return dt.datetime.fromtimestamp(ts).date().isoformat() if ts else None


@app.get("/api/state")
def state(v: int = 0, p: dict = Depends(me)):
    """Alles wat een scherm nodig heeft, voor één vakantie."""
    mine = db.q("SELECT h.*, (SELECT COUNT(*) FROM members x WHERE x.holiday_id=h.id) AS people,"
                " (SELECT COUNT(*) FROM expenses e WHERE e.holiday_id=h.id) AS receipts,"
                " (SELECT COALESCE(SUM(cents),0) FROM expenses e WHERE e.holiday_id=h.id) AS cents"
                " FROM holidays h JOIN members m ON m.holiday_id=h.id WHERE m.person_id=?"
                " ORDER BY h.closed_at IS NOT NULL, h.start, h.id", (p["id"],))
    out = {
        "version": hub.version,
        "me": {"id": p["id"], "name": p["name"], "is_admin": bool(p["is_admin"]),
               "phone": people.show_phone(p["phone"]) if p["is_admin"] else ""},
        "holidays": [{k: x[k] for k in ("id", "name", "start", "end", "wipe_on", "people", "receipts", "cents")}
                     | {"closed": bool(x["closed_at"])} for x in mine],
        "max_holidays": MAX_HOLIDAYS,
        "holiday": None,
    }
    hol = next((x for x in mine if x["id"] == v), mine[0] if mine else None)
    if hol is None:
        return out
    hid = hol["id"]
    members = db.q("SELECT p.id, p.name, p.phone, p.is_admin, m.token, m.invited_at, m.joined_at, m.seen_final, m.notified_at"
                   " FROM members m JOIN persons p ON p.id=m.person_id WHERE m.holiday_id=? ORDER BY p.is_admin DESC, p.name COLLATE NOCASE", (hid,))
    mine_row = next(m for m in members if m["id"] == p["id"])
    exp = expenses_of(hid)
    bal = settle.balances([m["id"] for m in members], exp)
    closed = bool(hol["closed_at"])
    if closed:
        pays = db.q("SELECT * FROM payments WHERE holiday_id=? ORDER BY id", (hid,))
    else:
        pays = [{"debtor": a, "creditor": b, "cents": c} for a, b, c in
                settle.transfers({k: b["balance"] for k, b in bal.items()})]
    phones = {m["id"]: m["phone"] for m in members}
    payments = []
    for x in pays:
        d = {"id": x.get("id"), "from": x["debtor"], "to": x["creditor"], "cents": x["cents"]}
        if closed:
            d |= {"has_link": bool(x["link"]), "opened": bool(x["opened_at"]), "paid": bool(x["paid_at"])}
            if p["id"] in (x["debtor"], x["creditor"]):
                d["link"] = x["link"]
            if p["id"] == x["creditor"]:
                d["phone"] = phones[x["debtor"]] or ""
        payments.append(d)
    items = db.q("SELECT id,name,qty,note,category,added_by,checked_by,checked_at,added_at FROM items WHERE holiday_id=?", (hid,))
    for i in items:
        i["checked"] = i["checked_at"] is not None
        i["_o"] = route.aisle_order(route.aisle_for(i["name"], i.pop("category")))
    items.sort(key=lambda i: (i["checked"], 0 if i["checked"] else i["_o"], -(i["checked_at"] or 0), i["added_at"]))
    out["holiday"] = {
        "id": hid, "name": hol["name"], "start": hol["start"], "end": hol["end"], "theme": hol["theme"],
        "closed": closed, "closed_on": iso(hol["closed_at"]), "wipe_on": hol["wipe_on"],
        "seen_final": bool(mine_row["seen_final"]), "joined": bool(mine_row["joined_at"]),
        "admin": next((m["name"] for m in members if m["is_admin"]), ""),
        "members": [
            {"id": m["id"], "name": m["name"], "is_admin": bool(m["is_admin"]), "joined": bool(m["joined_at"])}
            | ({"phone": m["phone"] or "", "phone_text": people.show_phone(m["phone"]), "key": m["token"],
                "invited": bool(m["invited_at"]), "notified": bool(m["notified_at"])} if p["is_admin"] else {})
            for m in members],
        "items": [{k: i[k] for k in ("id", "name", "qty", "note", "added_by", "checked", "checked_by")} for i in items],
        "expenses": [{**e, "photo": e["photo"] or "", "mine": may_edit(e, p)} for e in exp],
        "total": sum(e["cents"] for e in exp),
        "balances": {str(k): b for k, b in bal.items()},
        "payments": payments,
    }
    return out


# ---------- vakanties en groep (alleen de beheerder) ----------
def valid_dates(start: str, end: str):
    try:
        a, b = dt.date.fromisoformat(start), dt.date.fromisoformat(end)
    except ValueError:
        raise HTTPException(400, "Vul de datums in") from None
    if b < a:
        raise HTTPException(400, "De laatste dag ligt voor de eerste dag")


def new_key() -> str:
    return secrets.token_hex(16)  # alleen letters en cijfers: WhatsApp knipt een streepje aan het eind van een link af


def add_people(hid: int, text: str):
    found, errors = people.parse_people(text)
    if errors:
        raise HTTPException(400, f"Deze regel klopt niet: “{errors[0]['line']}” ({errors[0]['why']})")
    if len(member_ids(hid)) + len(found) > people.MAX_PEOPLE + 1:
        raise HTTPException(400, f"Er kunnen hooguit {people.MAX_PEOPLE} mensen mee")
    for f in found:
        known = db.one("SELECT * FROM persons WHERE phone=?", (f["phone"],))
        if known and db.one("SELECT 1 FROM members WHERE holiday_id=? AND person_id=?", (hid, known["id"])):
            raise HTTPException(400, "Je eigen nummer staat in het lijstje. Jij hoort er vanzelf bij, haal die regel weg."
                                if known["is_admin"] else f"{f['name']} zit al in de groep")
        name = valid_name(known["name"] if known else f["name"], known["id"] if known else None, [hid])
        pid = known["id"] if known else db.run("INSERT INTO persons(name,phone) VALUES(?,?)", (name, f["phone"]))
        db.run("INSERT INTO members(holiday_id,person_id,token) VALUES(?,?,?)", (hid, pid, new_key()))


class PeopleText(BaseModel):
    text: str = Field(max_length=5000)


@app.post("/api/people/check")
def check_people(body: PeopleText, p: dict = Depends(admin)):
    found, errors = people.parse_people(body.text)
    return {"people": [{"name": f["name"], "phone": people.show_phone(f["phone"])} for f in found], "errors": errors}


class HolidayIn(BaseModel):
    name: str = Field(max_length=60)
    start: str = Field(max_length=10)
    end: str = Field(max_length=10)
    people: str = Field(default="", max_length=5000)


@app.post("/api/holidays")
def new_holiday(body: HolidayIn, p: dict = Depends(admin)):
    name = body.name.strip()
    if not name:
        raise HTTPException(400, "Geef de vakantie een naam")
    valid_dates(body.start, body.end)
    with db.tx():
        if db.one("SELECT COUNT(*) AS n FROM holidays")["n"] >= MAX_HOLIDAYS:
            raise HTTPException(400, f"Je hebt al {MAX_HOLIDAYS} vakanties. Er komt plek vrij als er een gewist is.")
        hid = db.run("INSERT INTO holidays(name,start,end,created) VALUES(?,?,?,?)", (name, body.start, body.end, db.now()))
        db.run("INSERT INTO members(holiday_id,person_id,token,joined_at) VALUES(?,?,?,?)", (hid, p["id"], new_key(), db.now()))
        add_people(hid, body.people)
    hub.bump()
    return {"id": hid}


class HolidayPatch(BaseModel):
    name: str = Field(max_length=60)
    start: str = Field(max_length=10)
    end: str = Field(max_length=10)


@app.patch("/api/holidays/{hid}")
def patch_holiday(hid: int, body: HolidayPatch, p: dict = Depends(admin)):
    member_of(hid, p)
    if not body.name.strip():
        raise HTTPException(400, "Geef de vakantie een naam")
    valid_dates(body.start, body.end)
    db.run("UPDATE holidays SET name=?, start=?, end=? WHERE id=?", (body.name.strip(), body.start, body.end, hid))
    hub.bump()
    return {"ok": True}


class ThemeIn(BaseModel):
    theme: Literal["standaard", "sneeuw", "zomer"]


@app.put("/api/holidays/{hid}/theme")
def put_theme(hid: int, body: ThemeIn, p: dict = Depends(admin)):
    member_of(hid, p)
    db.run("UPDATE holidays SET theme=? WHERE id=?", (body.theme, hid))
    hub.bump()
    return {"ok": True}


@app.delete("/api/holidays/{hid}")
def delete_holiday(hid: int, p: dict = Depends(admin)):
    member_of(hid, p)
    wipe_holiday(hid)
    hub.bump()
    return {"ok": True}


@app.post("/api/holidays/{hid}/members")
def post_members(hid: int, body: PeopleText, p: dict = Depends(admin)):
    with db.tx():
        must_be_open(member_of(hid, p))
        if not body.text.strip():
            raise HTTPException(400, "Plak eerst je lijstje")
        add_people(hid, body.text)
    hub.bump()
    return {"ok": True}


def member_or_404(hid: int, pid: int) -> dict:
    m = db.one("SELECT m.*, p.name, p.is_admin FROM members m JOIN persons p ON p.id=m.person_id"
               " WHERE m.holiday_id=? AND m.person_id=?", (hid, pid))
    if m is None:
        raise HTTPException(404, "Deze persoon zit niet (meer) in de groep")
    return m


class MemberPatch(BaseModel):
    name: str | None = Field(default=None, max_length=60)
    phone: str | None = Field(default=None, max_length=40)
    invited: bool = False
    notified: bool = False


@app.patch("/api/holidays/{hid}/members/{pid}")
def patch_member(hid: int, pid: int, body: MemberPatch, p: dict = Depends(admin)):
    with db.tx():
        member_of(hid, p)
        m = member_or_404(hid, pid)
        if body.name is not None:
            db.run("UPDATE persons SET name=? WHERE id=?", (valid_name(body.name, pid, holidays_of(pid)), pid))
        if body.phone is not None:
            set_phone(pid, body.phone, bool(m["is_admin"]))
        if body.invited:
            db.run("UPDATE members SET invited_at=? WHERE holiday_id=? AND person_id=?", (db.now(), hid, pid))
        if body.notified:
            db.run("UPDATE members SET notified_at=? WHERE holiday_id=? AND person_id=?", (db.now(), hid, pid))
    hub.bump()
    return {"ok": True}


@app.post("/api/holidays/{hid}/members/{pid}/new-link")
def new_link(hid: int, pid: int, p: dict = Depends(admin)):
    """Oude link en alle apparaten van deze persoon werken daarna niet meer."""
    with db.tx():
        member_of(hid, p)
        if member_or_404(hid, pid)["is_admin"]:
            raise HTTPException(400, "Jij logt in met je eigen code")
        db.run("UPDATE members SET token=?, invited_at=NULL, joined_at=NULL WHERE holiday_id=? AND person_id=?", (new_key(), hid, pid))
        db.run("DELETE FROM sessions WHERE person_id=?", (pid,))
    hub.bump()
    return {"ok": True}


@app.delete("/api/holidays/{hid}/members/{pid}")
def delete_member(hid: int, pid: int, p: dict = Depends(admin)):
    with db.tx():
        must_be_open(member_of(hid, p))
        m = member_or_404(hid, pid)
        if m["is_admin"]:
            raise HTTPException(400, "Jezelf kun je niet verwijderen")
        if db.one("SELECT 1 FROM expenses WHERE holiday_id=? AND payer=?", (hid, pid)):
            raise HTTPException(400, f"{m['name']} heeft nog bonnetjes staan. Verwijder die eerst bij Uitgaven.")
        alone = db.one("SELECT 1 FROM expenses e WHERE e.holiday_id=? AND EXISTS (SELECT 1 FROM shares WHERE expense_id=e.id AND person_id=?)"
                       " AND (SELECT COUNT(*) FROM shares WHERE expense_id=e.id)=1", (hid, pid))
        if alone:
            raise HTTPException(400, f"Er is een bonnetje waar alleen {m['name']} aan meebetaalt. Pas dat eerst aan bij Uitgaven.")
        if db.one("SELECT 1 FROM expenses e JOIN shares s ON s.expense_id=e.id WHERE e.holiday_id=? AND e.mode='euro' AND s.person_id=?", (hid, pid)):
            raise HTTPException(400, f"{m['name']} staat op een bonnetje dat in euro's is verdeeld. Pas die verdeling eerst aan bij Uitgaven.")
        db.run("DELETE FROM shares WHERE person_id=? AND expense_id IN (SELECT id FROM expenses WHERE holiday_id=?)", (pid, hid))
        db.run("DELETE FROM members WHERE holiday_id=? AND person_id=?", (hid, pid))
        drop_loose_persons()
    hub.bump()
    return {"ok": True}


class Join(BaseModel):
    name: str = Field(max_length=60)


@app.post("/api/holidays/{hid}/join")
def join(hid: int, body: Join, p: dict = Depends(me)):
    with db.tx():
        member_of(hid, p)
        db.run("UPDATE persons SET name=? WHERE id=?", (valid_name(body.name, p["id"], holidays_of(p["id"])), p["id"]))
        db.run("UPDATE members SET joined_at=COALESCE(joined_at,?) WHERE holiday_id=? AND person_id=?", (db.now(), hid, p["id"]))
    hub.bump()
    return {"ok": True}


# ---------- boodschappenlijst ----------
class ItemsIn(BaseModel):
    text: str = Field(default="", max_length=1000)
    name: str = Field(default="", max_length=120)  # één product, niet opsplitsen (barcode)
    category: str | None = Field(default=None, max_length=80)


@app.post("/api/holidays/{hid}/items")
def add_items(hid: int, body: ItemsIn, p: dict = Depends(me)):
    member_of(hid, p)
    todo = [(body.name.strip(), "")] if body.name.strip() else parse_items(body.text)
    added, already = [], []
    with db.tx():
        for name, qty in todo:
            name = name[:120]
            key = normalize_key(name)
            if not key:
                continue
            ex = db.one("SELECT id FROM items WHERE holiday_id=? AND key=? AND checked_at IS NULL", (hid, key))
            if ex:
                if qty:
                    db.run("UPDATE items SET qty=? WHERE id=?", (qty, ex["id"]))
                already.append(name)
                continue
            if db.one("SELECT COUNT(*) AS n FROM items WHERE holiday_id=?", (hid,))["n"] >= MAX_ITEMS:
                raise HTTPException(400, "De lijst is vol")
            db.run("INSERT INTO items(holiday_id,name,key,qty,category,added_by,added_at) VALUES(?,?,?,?,?,?,?)",
                   (hid, name, key, qty, body.category, p["id"], db.now()))
            added.append(name)
    if not added and not already:
        raise HTTPException(400, "Typ eerst wat er op de lijst moet")
    hub.bump()
    return {"added": added, "already": already}


def item_for(item_id: int, p: dict) -> dict:
    i = db.one("SELECT * FROM items WHERE id=?", (item_id,))
    if i is None:
        raise HTTPException(404, "Dit staat niet meer op de lijst")
    member_of(i["holiday_id"], p)
    return i


class ItemPatch(BaseModel):
    name: str | None = Field(default=None, max_length=120)
    qty: str | None = Field(default=None, max_length=40)
    note: str | None = Field(default=None, max_length=200)
    checked: bool | None = None


@app.patch("/api/items/{item_id}")
def patch_item(item_id: int, body: ItemPatch, p: dict = Depends(me)):
    with db.tx():
        i = item_for(item_id, p)
        if body.name is not None:
            if not normalize_key(body.name):
                raise HTTPException(400, "Vul een naam in")
            db.run("UPDATE items SET name=?, key=? WHERE id=?", (body.name.strip(), normalize_key(body.name), item_id))
        if body.qty is not None:
            db.run("UPDATE items SET qty=? WHERE id=?", (body.qty.strip(), item_id))
        if body.note is not None:
            db.run("UPDATE items SET note=? WHERE id=?", (body.note.strip(), item_id))
        if body.checked is True and i["checked_at"] is None:
            db.run("UPDATE items SET checked_at=?, checked_by=? WHERE id=?", (db.now(), p["id"], item_id))
        elif body.checked is False:
            db.run("UPDATE items SET checked_at=NULL, checked_by=NULL WHERE id=?", (item_id,))
    hub.bump()
    return {"ok": True}


@app.delete("/api/items/{item_id}")
def delete_item(item_id: int, p: dict = Depends(me)):
    i = item_for(item_id, p)
    if i["checked_at"] is not None and not p["is_admin"]:
        raise HTTPException(403, "Wat afgestreept is, kan alleen de beheerder verwijderen")
    db.run("DELETE FROM items WHERE id=?", (item_id,))
    hub.bump()
    return {"ok": True}


@app.get("/api/barcode/{gtin}")
async def barcode(gtin: str, p: dict = Depends(me)):
    if not re.fullmatch(r"\d{8,14}", gtin):
        raise HTTPException(400, "Dit is geen goede barcode")
    c = db.one("SELECT name, category FROM barcodes WHERE gtin=? AND fetched>?", (gtin, db.now() - 90 * 86400))
    if c:
        return c
    prod = await ah.by_barcode(gtin) or await off.by_barcode(gtin)
    if prod is None:
        raise HTTPException(404, "Dit product ken ik niet")
    out = {"name": prod["name"][:120], "category": prod.get("category")}
    db.run("INSERT OR REPLACE INTO barcodes(gtin,name,category,fetched) VALUES(?,?,?,?)",
           (gtin, out["name"], out["category"], db.now()))
    return out


# ---------- bonnetjes ----------
@app.post("/api/holidays/{hid}/photos")
async def upload_photo(hid: int, request: Request, p: dict = Depends(me)):
    must_be_open(member_of(hid, p))
    n = db.one("SELECT COUNT(*) AS n FROM photos WHERE holiday_id=? AND created>?", (hid, db.now() - 86400))["n"]
    if n >= 200:
        raise HTTPException(429, "Er zijn vandaag te veel foto's gemaakt. Probeer het morgen weer.")
    data = bytearray()
    async for chunk in request.stream():
        data += chunk
        if len(data) > receipt.MAX_BYTES:
            raise HTTPException(413, "Deze foto is te groot")

    def work():
        try:
            img = receipt.load(bytes(data))
        except Exception:
            raise HTTPException(400, "Deze foto kan ik niet openen. Probeer het nog eens.") from None
        photo_id = receipt.save(img)
        db.run("INSERT INTO photos(id,holiday_id,person_id,created) VALUES(?,?,?,?)", (photo_id, hid, p["id"], db.now()))
        return {"id": photo_id, **receipt.read(img)}

    return await run_in_threadpool(work)


@app.get("/api/photos/{photo_id}")
def get_photo(photo_id: str, p: dict = Depends(me)):
    row = db.one("SELECT * FROM photos WHERE id=?", (photo_id,))
    if row is None or not os.path.exists(receipt.path(row["id"])):
        raise HTTPException(404, "Deze foto bestaat niet (meer)")
    member_of(row["holiday_id"], p)
    return FileResponse(receipt.path(row["id"]), media_type="image/jpeg", headers={"Cache-Control": "private, no-store"})


def may_edit(e: dict, p: dict) -> bool:
    return bool(p["is_admin"]) or p["id"] in (e["payer"], e["creator"])


def valid_expense_date(s: str) -> str:
    try:
        d = dt.date.fromisoformat(s)
    except ValueError:
        raise HTTPException(400, "Vul de datum in") from None
    if not dt.date.today() - dt.timedelta(days=400) <= d <= dt.date.today() + dt.timedelta(days=1):
        raise HTTPException(400, "Deze datum klopt niet")
    return s


def valid_shares(hid: int, ids: list[int]) -> list[int]:
    ids = sorted(set(ids))
    if not ids:
        raise HTTPException(400, "Kies minstens één persoon die meedeed")
    if not set(ids) <= set(member_ids(hid)):
        raise HTTPException(400, "Iemand zit niet meer in de groep. Open deze pagina opnieuw.")
    return ids


class Split(BaseModel):
    """Wie er meebetaalt en hoe: gelijk, in delen (breuken) of met vaste bedragen in centen."""
    shares: list[int] = Field(max_length=100)
    mode: Literal["equal", "parts", "euro"] = "equal"
    values: dict[int, int | None] = Field(default={}, max_length=100)


def save_split(hid: int, eid: int, cents: int, body: Split):
    ids = valid_shares(hid, body.shares)
    values = {i: body.values.get(i) if body.mode != "equal" else None for i in ids}
    if body.mode == "parts" and not all(v is not None and 1 <= v <= 99 for v in values.values()):
        raise HTTPException(400, "Geef iedereen die meedoet minstens één deel")
    if body.mode == "euro":
        fixed = [v for v in values.values() if v is not None]
        if any(v < 0 for v in fixed):
            raise HTTPException(400, "Een bedrag kan niet onder nul zijn")
        if sum(fixed) > cents:
            raise HTTPException(400, "De bedragen zijn samen meer dan het bonnetje")
        if len(fixed) == len(ids) and sum(fixed) != cents:
            raise HTTPException(400, "De bedragen zijn samen minder dan het bonnetje")
    db.run("UPDATE expenses SET mode=? WHERE id=?", (body.mode, eid))
    db.run("DELETE FROM shares WHERE expense_id=?", (eid,))
    for i, v in values.items():
        db.run("INSERT INTO shares(expense_id,person_id,value) VALUES(?,?,?)", (eid, i, v))


class ExpenseIn(Split):
    payer: int
    cents: int = Field(ge=1, le=9_999_999)
    date: str = Field(max_length=10)
    shop: str = Field(default="", max_length=60)
    photo: str | None = Field(default=None, max_length=40)


@app.post("/api/holidays/{hid}/expenses")
def add_expense(hid: int, body: ExpenseIn, p: dict = Depends(me)):
    with db.tx():
        must_be_open(member_of(hid, p))
        if body.payer not in member_ids(hid):
            raise HTTPException(400, "Kies wie er betaald heeft")
        if body.photo:
            if not db.one("SELECT 1 FROM photos WHERE id=? AND holiday_id=? AND person_id=?", (body.photo, hid, p["id"])):
                raise HTTPException(400, "De foto is kwijt. Maak hem opnieuw.")
            if db.one("SELECT 1 FROM expenses WHERE photo=?", (body.photo,)):
                raise HTTPException(409, "Dit bonnetje is al opgeslagen")
        if db.one("SELECT COUNT(*) AS n FROM expenses WHERE holiday_id=?", (hid,))["n"] >= MAX_EXPENSES:
            raise HTTPException(400, "Er kunnen geen bonnetjes meer bij")
        eid = db.run("INSERT INTO expenses(holiday_id,payer,creator,shop,cents,date,photo,created) VALUES(?,?,?,?,?,?,?,?)",
                     (hid, body.payer, p["id"], body.shop.strip(), body.cents, valid_expense_date(body.date), body.photo, db.now()))
        save_split(hid, eid, body.cents, body)
    hub.bump()
    return {"id": eid}


def expense_for(eid: int, p: dict) -> dict:
    e = db.one("SELECT * FROM expenses WHERE id=?", (eid,))
    if e is None:
        raise HTTPException(404, "Dit bonnetje bestaat niet meer")
    must_be_open(member_of(e["holiday_id"], p))
    return e


def own_expense(eid: int, p: dict) -> dict:
    e = expense_for(eid, p)
    if not may_edit(e, p):
        raise HTTPException(403, "Alleen wie dit bonnetje toevoegde en de beheerder kunnen dit aanpassen")
    return e


def same_app_version(e: dict, body: Split):
    """Een scherm dat nog open stond van voor deze functie, mag een eigen verdeling niet stil overschrijven."""
    if e["mode"] != "equal" and "mode" not in body.model_fields_set:
        raise HTTPException(409, "De app is vernieuwd. Sluit hem en open hem opnieuw.")


class ExpensePatch(Split):
    cents: int = Field(ge=1, le=9_999_999)
    date: str = Field(max_length=10)
    shop: str = Field(default="", max_length=60)


@app.patch("/api/expenses/{eid}")
def patch_expense(eid: int, body: ExpensePatch, p: dict = Depends(me)):
    with db.tx():
        e = own_expense(eid, p)
        same_app_version(e, body)
        db.run("UPDATE expenses SET cents=?, date=?, shop=? WHERE id=?",
               (body.cents, valid_expense_date(body.date), body.shop.strip(), eid))
        save_split(e["holiday_id"], eid, body.cents, body)
    hub.bump()
    return {"ok": True}


@app.delete("/api/expenses/{eid}")
def delete_expense(eid: int, p: dict = Depends(me)):
    with db.tx():
        e = own_expense(eid, p)
        db.run("DELETE FROM expenses WHERE id=?", (eid,))
        if e["photo"]:
            db.run("DELETE FROM photos WHERE id=?", (e["photo"],))
    if e["photo"]:
        receipt.remove(e["photo"])
    hub.bump()
    return {"ok": True}


class SplitIn(Split):
    cents: int  # het bedrag dat de gebruiker op het scherm zag


@app.put("/api/expenses/{eid}/split")
def put_split(eid: int, body: SplitIn, p: dict = Depends(me)):
    """Anders verdelen. Mag iedereen, net als aan- en uittikken, tot de rekening gesloten is."""
    with db.tx():
        e = expense_for(eid, p)
        if body.cents != e["cents"]:
            raise HTTPException(409, "Het bedrag van dit bonnetje is net veranderd. Open het opnieuw.")
        save_split(e["holiday_id"], eid, e["cents"], body)
    hub.bump()
    return {"ok": True}


class ShareToggle(BaseModel):
    person: int
    on: bool


@app.post("/api/expenses/{eid}/share")
def toggle_share(eid: int, body: ShareToggle, p: dict = Depends(me)):
    """Aan- of uittikken wie meebetaalt. Mag iedereen, tot de rekening gesloten is."""
    with db.tx():
        e = expense_for(eid, p)
        if e["mode"] != "equal":
            raise HTTPException(409, "Dit bonnetje heeft een eigen verdeling. Tik op Verdeling aanpassen.")
        valid_shares(e["holiday_id"], [body.person])
        if body.on:
            db.run("INSERT OR IGNORE INTO shares(expense_id,person_id) VALUES(?,?)", (eid, body.person))
        else:
            left = db.one("SELECT COUNT(*) AS n FROM shares WHERE expense_id=? AND person_id<>?", (eid, body.person))["n"]
            if not left:
                raise HTTPException(400, "Er moet minstens één persoon meebetalen")
            db.run("DELETE FROM shares WHERE expense_id=? AND person_id=?", (eid, body.person))
    hub.bump()
    return {"ok": True}


# ---------- eindafrekening ----------
@app.post("/api/holidays/{hid}/close")
def close(hid: int, p: dict = Depends(admin)):
    with db.tx():
        must_be_open(member_of(hid, p))
        exp = expenses_of(hid)
        if not exp:
            raise HTTPException(400, "Er zijn nog geen bonnetjes")
        bal = settle.balances(member_ids(hid), exp)
        for a, b, c in settle.transfers({k: x["balance"] for k, x in bal.items()}):
            db.run("INSERT INTO payments(holiday_id,debtor,creditor,cents) VALUES(?,?,?,?)", (hid, a, b, c))
        db.run("UPDATE members SET seen_final=0, notified_at=NULL WHERE holiday_id=?", (hid,))
        db.run("UPDATE holidays SET closed_at=?, wipe_on=? WHERE id=?",
               (db.now(), month_later(dt.date.today()).isoformat(), hid))
    hub.bump()
    return {"ok": True}


@app.post("/api/holidays/{hid}/reopen")
def reopen(hid: int, p: dict = Depends(admin)):
    with db.tx():
        if not member_of(hid, p)["closed_at"]:
            raise HTTPException(409, "De rekening is al open")
        if db.one("SELECT 1 FROM payments WHERE holiday_id=? AND paid_at IS NOT NULL", (hid,)):
            raise HTTPException(409, "Er is al betaald, dus de rekening kan niet meer open.")
        db.run("DELETE FROM payments WHERE holiday_id=?", (hid,))
        db.run("UPDATE holidays SET closed_at=NULL, wipe_on=NULL WHERE id=?", (hid,))
    hub.bump()
    return {"ok": True}


@app.post("/api/holidays/{hid}/seen")
def seen(hid: int, p: dict = Depends(me)):
    member_of(hid, p)
    db.run("UPDATE members SET seen_final=1 WHERE holiday_id=? AND person_id=?", (hid, p["id"]))
    return {"ok": True}


def clean_link(text: str) -> str:
    """Haalt de betaallink uit wat er geplakt is, ook als dat het hele Tikkie-bericht is."""
    text = text.strip()
    if not text:
        return ""
    m = re.search(r"https://[^\s<>\"']+", text) or re.search(r"(?<![\w/.:@])(?:[a-z0-9-]+\.)+[a-z]{2,}/[^\s<>\"']+", text, re.I)
    if not m or re.search(r"http://", text):
        raise HTTPException(400, "Ik zie geen link. Kopieer de link uit Tikkie of je bank en plak hem hier.")
    link = m.group(0).rstrip(".,;:!?)")
    if not link.startswith("https://"):
        link = "https://" + link
    if not re.match(r"https://(?:[a-z0-9-]+\.)+[a-z]{2,}/", link, re.I):
        raise HTTPException(400, "Deze link klopt niet")
    return link[:500]


class PaymentPatch(BaseModel):
    link: str | None = Field(default=None, max_length=2000)
    opened: bool = False
    paid: bool | None = None


@app.patch("/api/payments/{pay_id}")
def patch_payment(pay_id: int, body: PaymentPatch, p: dict = Depends(me)):
    x = db.one("SELECT * FROM payments WHERE id=?", (pay_id,))
    if x is None or p["id"] not in (x["debtor"], x["creditor"]):
        raise HTTPException(404, "Deze betaling bestaat niet (meer)")
    out = {"ok": True}
    if body.link is not None or body.opened:
        if p["id"] != x["creditor"]:
            raise HTTPException(403, "Alleen wie het geld krijgt, kan dit")
        if body.link is not None:
            out["link"] = clean_link(body.link)
            if out["link"] != x["link"]:
                db.run("UPDATE payments SET link=?, opened_at=NULL WHERE id=?", (out["link"], pay_id))
        if body.opened:
            db.run("UPDATE payments SET opened_at=? WHERE id=?", (db.now(), pay_id))
    if body.paid is not None:
        db.run("UPDATE payments SET paid_at=? WHERE id=?", (db.now() if body.paid else None, pay_id))
    hub.bump()
    return out


# ---------- live stream en pagina's ----------
@app.get("/api/events")
async def events(request: Request, p: dict = Depends(me)):
    qu: asyncio.Queue = asyncio.Queue(maxsize=50)
    hub.listeners.add(qu)

    async def stream():
        try:
            yield f"data: {json.dumps({'version': hub.version})}\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    v = await asyncio.wait_for(qu.get(), timeout=20)
                    yield f"data: {json.dumps({'version': v})}\n\n"
                except asyncio.TimeoutError:
                    yield ": ping\n\n"  # houdt de verbinding open
        finally:
            hub.listeners.discard(qu)

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.get("/api/health")
def health():
    db.one("SELECT 1 AS ok")
    return {"ok": True}


app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")

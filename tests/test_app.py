import datetime as dt
import io
import os
import re
import sys

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
CODE = "test-code-lang-genoeg"
os.environ["ADMIN_CODE"] = CODE
os.environ["AH_ENABLED"] = "0"

from app import ah, db, main, off, people, receipt, settle  # noqa: E402

HEAD = {"X-Costalot": "1"}
LIST = "Bram 06-00000001\nLotte 06 0000 0002\nDaan: +31 6 00000003"
TODAY = dt.date.today().isoformat()


@pytest.fixture()
def app(tmp_path):
    db.reset_for_tests(str(tmp_path))
    main.limiter.reset()
    with TestClient(main.app, headers=HEAD) as c:
        yield c


def other(app):
    return TestClient(main.app, headers=HEAD)


@pytest.fixture()
def admin(app):
    assert app.post("/api/login", json={"code": CODE}).status_code == 200
    assert app.patch("/api/me", json={"name": "Noor", "phone": "06 0000 0009"}).status_code == 200
    return app


def make(admin, text=LIST, name="Texel"):
    r = admin.post("/api/holidays", json={"name": name, "start": TODAY, "end": TODAY, "people": text})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def hol(c, hid=0):
    return c.get(f"/api/state?v={hid}").json()["holiday"]


def ids(admin, hid):
    return {m["name"]: m["id"] for m in hol(admin, hid)["members"]}


def as_person(admin, hid, name, join=True):
    key = next(m["key"] for m in hol(admin, hid)["members"] if m["name"] == name)
    c = other(admin)
    assert c.post("/api/enter", json={"key": key}).status_code == 200
    if join:
        assert c.post(f"/api/holidays/{hid}/join", json={"name": name}).status_code == 200
    return c


def spend(c, hid, payer, cents, shares, **kw):
    r = c.post(f"/api/holidays/{hid}/expenses", json={"payer": payer, "cents": cents, "date": TODAY, "shares": shares, **kw})
    assert r.status_code == 200, r.text
    return r.json()["id"]


# ---------- rekenen ----------
def test_split_keeps_every_cent():
    for cents in (1, 100, 1001, 9999):
        for n in range(1, 8):
            for off_ in range(n):
                s = settle.split(cents, list(range(n)), off_)
                assert sum(s.values()) == cents and max(s.values()) - min(s.values()) <= 1


def test_transfers_settle_everything():
    import random
    rnd = random.Random(1)
    for _ in range(300):
        ppl = list(range(rnd.randint(2, 9)))
        exp = [{"id": i, "payer": rnd.choice(ppl), "cents": rnd.randint(1, 20000), "shares": rnd.sample(ppl, rnd.randint(1, len(ppl)))}
               for i in range(rnd.randint(1, 12))]
        bal = {p: b["balance"] for p, b in settle.balances(ppl, exp).items()}
        assert sum(bal.values()) == 0
        t = settle.transfers(bal)
        assert len(t) < len(ppl)
        assert not {a for a, _, _ in t} & {b for _, b, _ in t}  # niemand betaalt én ontvangt
        for a, b, c in t:
            assert c > 0
            bal[a] += c
            bal[b] -= c
        assert not any(bal.values())


# ---------- lijstje plakken ----------
@pytest.mark.parametrize("raw,want", [("06-12345678", "31612345678"), ("06 1234 5678", "31612345678"), ("+31 (0)6 12345678", "31612345678"),
                                      ("0031612345678", "31612345678"), ("612345678", "31612345678"), ("+32 470 12 34 56", "32470123456"),
                                      ("0612345", None), ("020 1234567", None), ("+31 6 1234", None)])
def test_phone(raw, want):
    assert people.normalize_phone(raw) == want


def test_parse_people():
    ok, bad = people.parse_people("1. Fatima 06 00000001\n- Jan-Willem de Vries; 06-00000002\n06 00000003 Zoë\n\nPiet\nKees 0612\nfatima 0600000004\n06 00000005\nEva 06 00000001")
    assert [p["name"] for p in ok] == ["Fatima", "Jan-Willem de Vries", "Zoë"]
    assert [b["line"] for b in bad] == ["Piet", "Kees 0612", "fatima 0600000004", "06 00000005", "Eva 06 00000001"]


# ---------- toegang ----------
def test_auth(app):
    assert app.get("/api/state").status_code == 401
    assert app.post("/api/login", json={"code": "fout"}).status_code == 401
    assert app.post("/api/login", json={"code": CODE}, headers={"X-Costalot": "1"}).status_code == 200
    r = app.get("/api/state")
    assert r.json()["me"]["is_admin"] and r.headers["cache-control"] == "no-store"


def test_other_site_cannot_write(admin):
    c = TestClient(main.app, cookies=admin.cookies)
    assert c.post("/api/logout").status_code == 403


def test_short_admin_code_disables_login(app, monkeypatch):
    monkeypatch.setenv("ADMIN_CODE", "kort")
    assert app.post("/api/login", json={"code": "kort"}).status_code == 401
    monkeypatch.setenv("ADMIN_CODE", "")
    assert app.post("/api/login", json={"code": ""}).status_code == 401


def test_rate_limit(app):
    h1 = {"X-Forwarded-For": "9.9.9.9, 1.1.1.1"}
    for _ in range(5):
        assert app.post("/api/login", json={"code": "fout"}, headers=h1).status_code == 401
    assert app.post("/api/login", json={"code": CODE}, headers={"X-Forwarded-For": "8.8.8.8, 1.1.1.1"}).status_code == 429
    assert app.post("/api/login", json={"code": CODE}, headers={"X-Forwarded-For": "2.2.2.2"}).status_code == 200


def test_guessing_links_cannot_lock_out_admin(app):
    for i in range(40):
        assert app.post("/api/enter", json={"key": "x"}, headers={"X-Forwarded-For": f"10.0.0.{i}"}).status_code == 404
    assert app.post("/api/login", json={"code": CODE}, headers={"X-Forwarded-For": "2.2.2.2"}).status_code == 200


def test_link_works_every_time_and_can_be_replaced(admin):
    hid = make(admin)
    key = next(m["key"] for m in hol(admin)["members"] if m["name"] == "Bram")
    for _ in range(3):
        c = other(admin)
        assert c.post("/api/enter", json={"key": key}).json()["holiday_id"] == hid
        assert hol(c)["name"] == "Texel"
    # op het apparaat van iemand anders eerst vragen
    assert admin.post("/api/enter", json={"key": key}).json()["conflict"] == "Noor"
    assert admin.get("/api/state").json()["me"]["name"] == "Noor"
    assert admin.post(f"/api/holidays/{hid}/members/{ids(admin, hid)['Bram']}/new-link").status_code == 200
    assert c.get("/api/state").status_code == 401
    assert other(admin).post("/api/enter", json={"key": key}).status_code == 404


def test_participant_limits(admin):
    hid = make(admin)
    second = make(admin, "Eva 06 00000007", "Parijs")
    bram = as_person(admin, hid, "Bram")
    s = bram.get(f"/api/state?v={second}").json()
    assert [x["id"] for x in s["holidays"]] == [hid] and s["holiday"]["id"] == hid
    assert not re.search(r'"(key|phone_text|token)"|3160000', bram.get("/api/state").text)
    assert bram.post("/api/holidays", json={"name": "x", "start": TODAY, "end": TODAY}).status_code == 403
    assert bram.post(f"/api/holidays/{hid}/close").status_code == 403
    assert bram.delete(f"/api/holidays/{hid}").status_code == 403
    assert bram.post(f"/api/holidays/{second}/items", json={"text": "melk"}).status_code == 404
    assert bram.post(f"/api/holidays/{second}/join", json={"name": "x"}).status_code == 404
    admin.post(f"/api/holidays/{second}/items", json={"text": "melk"})
    item = hol(admin, second)["items"][0]["id"]
    assert bram.patch(f"/api/items/{item}", json={"checked": True}).status_code == 404
    assert bram.delete(f"/api/items/{item}").status_code == 404
    n = ids(admin, second)
    e = spend(admin, second, n["Noor"], 100, [n["Eva"]])
    assert bram.post(f"/api/expenses/{e}/share", json={"person": n["Noor"], "on": True}).status_code == 404
    assert bram.post(f"/api/holidays/{hid}/expenses", json={"payer": n["Eva"], "cents": 5, "date": TODAY, "shares": [n["Eva"]]}).status_code == 400


def test_max_holidays_and_members(admin):
    for i in range(5):
        hid = make(admin, name=f"V{i}")
    r = admin.post("/api/holidays", json={"name": "zes", "start": TODAY, "end": TODAY, "people": ""})
    assert r.status_code == 400 and "5" in r.json()["detail"]
    assert db.one("SELECT COUNT(*) n FROM persons")["n"] == 4  # zelfde nummer is dezelfde persoon
    assert admin.post(f"/api/holidays/{hid}/members", json={"text": "Bram2 06 00000001"}).status_code == 400
    assert admin.post(f"/api/holidays/{hid}/members", json={"text": "Ik 06 00000009"}).status_code == 400
    assert admin.post(f"/api/holidays/{hid}/members", json={"text": "bram 06 00000010"}).status_code == 400
    assert admin.post(f"/api/holidays/{hid}/members", json={"text": "Eva 06 00000010"}).status_code == 200


# ---------- lijst ----------
def test_list_rules(admin):
    hid = make(admin)
    bram, lotte = as_person(admin, hid, "Bram"), as_person(admin, hid, "Lotte")
    r = bram.post(f"/api/holidays/{hid}/items", json={"text": "melk, 2 pakken koffie en brood"}).json()
    assert r["added"] == ["Melk", "Koffie", "Brood"]
    assert bram.post(f"/api/holidays/{hid}/items", json={"text": "Melk"}).json()["already"] == ["Melk"]
    items = {i["name"]: i for i in hol(lotte)["items"]}
    assert items["Koffie"]["qty"] == "2 pakken"
    assert lotte.delete(f"/api/items/{items['Brood']['id']}").status_code == 200  # niet afgestreept: iedereen mag
    lotte.patch(f"/api/items/{items['Melk']['id']}", json={"checked": True})
    last = hol(bram)["items"][-1]
    assert last["name"] == "Melk" and last["checked_by"] == ids(admin, hid)["Lotte"]
    assert bram.delete(f"/api/items/{last['id']}").status_code == 403
    assert admin.delete(f"/api/items/{last['id']}").status_code == 200


def test_barcode(admin, monkeypatch):
    async def none(g):
        return None

    async def prod(g):
        return {"name": "Pindakaas", "category": None}
    monkeypatch.setattr(ah, "by_barcode", none)
    monkeypatch.setattr(off, "by_barcode", none)
    assert admin.get("/api/barcode/8710000000001").status_code == 404
    monkeypatch.setattr(off, "by_barcode", prod)
    assert admin.get("/api/barcode/8710000000001").json()["name"] == "Pindakaas"
    assert admin.get("/api/barcode/12").status_code == 400


# ---------- bonnetjes ----------
def photo(size=(900, 1400), exif=True):
    img = Image.new("RGB", size, "white")
    ImageDraw.Draw(img).text((50, 50), "bon", fill="black")
    b = io.BytesIO()
    ex = Image.Exif()
    ex[0x010F] = "GEHEIMMERK"
    img.save(b, "JPEG", exif=ex if exif else b"")
    return b.getvalue()


def test_photo_upload_and_access(admin, monkeypatch):
    monkeypatch.setattr(receipt, "read", lambda img: {"cents": 4740, "date": TODAY, "shop": "Jumbo"})
    hid = make(admin)
    bram, lotte = as_person(admin, hid, "Bram"), as_person(admin, hid, "Lotte")
    r = bram.post(f"/api/holidays/{hid}/photos", content=photo()).json()
    assert r["cents"] == 4740
    assert b"GEHEIMMERK" not in lotte.get(f"/api/photos/{r['id']}").content
    n = ids(admin, hid)
    body = {"payer": n["Bram"], "cents": 4740, "date": TODAY, "shares": list(n.values()), "photo": r["id"]}
    assert lotte.post(f"/api/holidays/{hid}/expenses", json=body).status_code == 400  # niet jouw foto
    assert bram.post(f"/api/holidays/{hid}/expenses", json=body).status_code == 200
    assert bram.post(f"/api/holidays/{hid}/expenses", json=body).status_code == 409  # dubbel tikken
    assert other(admin).get(f"/api/photos/{r['id']}").status_code == 401
    make(admin, "Eva 06 00000007", "Parijs")
    eva = as_person(admin, hol(admin, 2)["id"], "Eva")
    assert eva.get(f"/api/photos/{r['id']}").status_code == 404
    assert bram.post(f"/api/holidays/{hid}/photos", content=b"<svg/>").status_code == 400
    assert bram.delete(f"/api/expenses/{hol(bram)['expenses'][0]['id']}").status_code == 200
    assert os.listdir(db.photo_dir()) == []


def test_expense_rights(admin):
    hid = make(admin)
    n = ids(admin, hid)
    bram, lotte = as_person(admin, hid, "Bram"), as_person(admin, hid, "Lotte")
    e = spend(bram, hid, n["Bram"], 1000, list(n.values()))
    new = {"cents": 900, "date": TODAY, "shares": [n["Bram"], n["Lotte"]]}
    assert lotte.patch(f"/api/expenses/{e}", json=new).status_code == 403
    assert lotte.delete(f"/api/expenses/{e}").status_code == 403
    assert lotte.post(f"/api/expenses/{e}/share", json={"person": n["Daan"], "on": False}).status_code == 200
    assert bram.patch(f"/api/expenses/{e}", json=new).status_code == 200
    assert admin.patch(f"/api/expenses/{e}", json={**new, "cents": 800}).status_code == 200
    assert hol(lotte)["total"] == 800
    lotte.post(f"/api/expenses/{e}/share", json={"person": n["Bram"], "on": False})
    assert lotte.post(f"/api/expenses/{e}/share", json={"person": n["Lotte"], "on": False}).status_code == 400
    for wrong in ({"cents": 0}, {"date": "gisteren"}, {"date": "2001-01-01"}, {"shares": []}, {"shares": [999]}):
        assert admin.patch(f"/api/expenses/{e}", json={**new, **wrong}).status_code in (400, 422)
    # wie een bonnetje heeft, of als enige meebetaalt, kan er niet zomaar uit
    assert admin.delete(f"/api/holidays/{hid}/members/{n['Bram']}").status_code == 400
    assert admin.delete(f"/api/holidays/{hid}/members/{n['Lotte']}").status_code == 400
    assert admin.delete(f"/api/holidays/{hid}/members/{n['Daan']}").status_code == 200


# ---------- anders verdelen ----------
def test_divide_always_adds_up():
    import random
    rnd = random.Random(2)
    for i in range(500):
        ppl, cents = list(range(rnd.randint(1, 8))), rnd.randint(1, 20000)
        parts = {p: rnd.randint(1, 20) for p in ppl}
        d = settle.divide({"id": i, "cents": cents, "shares": ppl, "mode": "parts", "values": parts})
        assert sum(d.values()) == cents and all(abs(d[p] - cents * parts[p] / sum(parts.values())) < 1 for p in ppl)
        left, vals = cents, {}
        for p in ppl[1:]:
            vals[p] = rnd.choice([None, rnd.randint(0, left)])
            left -= vals[p] or 0
        d = settle.divide({"id": i, "cents": cents, "shares": ppl, "mode": "euro", "values": vals})
        assert sum(d.values()) == cents and all(d[p] == v for p, v in vals.items() if v is not None)


def test_custom_split(admin):
    hid = make(admin)
    n = ids(admin, hid)
    b, l, d = n["Bram"], n["Lotte"], n["Daan"]
    bram, lotte = as_person(admin, hid, "Bram"), as_person(admin, hid, "Lotte")
    e = spend(bram, hid, b, 4000, [b, l, d], mode="parts", values={b: 2, l: 1, d: 1})

    def amounts():
        return {int(k): v for k, v in hol(lotte)["expenses"][0]["amounts"].items()}
    assert amounts() == {b: 2000, l: 1000, d: 1000}
    assert hol(lotte)["balances"][str(b)]["balance"] == 2000
    # aan- en uittikken past niet bij een eigen verdeling
    assert lotte.post(f"/api/expenses/{e}/share", json={"person": d, "on": False}).status_code == 409
    url = f"/api/expenses/{e}/split"
    euro = {"cents": 4000, "shares": [b, l, d], "mode": "euro"}
    assert lotte.put(url, json={**euro, "values": {l: 1200}}).status_code == 200  # iedereen mag dit
    assert amounts() == {b: 1400, l: 1200, d: 1400}
    for values in ({l: 4001}, {b: 1000, l: 1000, d: 1000}, {l: -5}):
        assert lotte.put(url, json={**euro, "values": values}).status_code == 400
    assert lotte.put(url, json={**euro, "mode": "parts", "values": {b: 1, l: 0, d: 1}}).status_code == 400
    assert lotte.put(url, json={**euro, "cents": 3999}).status_code == 409  # bedrag intussen veranderd
    assert amounts() == {b: 1400, l: 1200, d: 1400}
    # een oud, nog open scherm wist de verdeling niet
    old = {"cents": 5000, "date": TODAY, "shares": [b, l, d]}
    assert bram.patch(f"/api/expenses/{e}", json=old).status_code == 409
    assert bram.patch(f"/api/expenses/{e}", json={**old, "mode": "euro", "values": {l: 1200}}).status_code == 200
    assert amounts() == {b: 1900, l: 1200, d: 1900}
    assert admin.delete(f"/api/holidays/{hid}/members/{d}").status_code == 400
    assert lotte.put(url, json={"cents": 5000, "shares": [b, l]}).status_code == 200  # terug naar gelijk
    assert amounts() == {b: 2500, l: 2500} and hol(lotte)["expenses"][0]["mode"] == "equal"
    admin.post(f"/api/holidays/{hid}/close")
    assert lotte.put(url, json={"cents": 5000, "shares": [b]}).status_code == 409


def test_old_database_gets_new_columns(tmp_path):
    import sqlite3
    old = db.SCHEMA.replace(",\n    mode        TEXT NOT NULL DEFAULT 'equal'", "").replace("    value       INTEGER,", "")
    c = sqlite3.connect(tmp_path / "costalot.db")
    c.executescript(old)
    c.execute("INSERT INTO persons(id,name) VALUES(1,'A')")
    c.execute("INSERT INTO holidays(id,name,start,end,created) VALUES(1,'x','','',0)")
    c.execute("INSERT INTO expenses(id,holiday_id,payer,cents,date,created) VALUES(1,1,1,500,'2026-12-01',0)")
    c.execute("INSERT INTO shares(expense_id,person_id) VALUES(1,1)")
    c.commit()
    assert "mode" not in [r[1] for r in c.execute("PRAGMA table_info(expenses)")]
    assert "value" not in [r[1] for r in c.execute("PRAGMA table_info(shares)")]
    c.close()
    db.reset_for_tests(str(tmp_path))
    assert main.expenses_of(1)[0]["amounts"] == {1: 500}


# ---------- eindafrekening ----------
def test_close_tikkies_pay_reopen(admin):
    hid = make(admin)
    n = ids(admin, hid)
    bram, lotte = as_person(admin, hid, "Bram"), as_person(admin, hid, "Lotte")
    e = spend(lotte, hid, n["Lotte"], 10000, list(n.values()))
    assert admin.post(f"/api/holidays/{hid}/close").status_code == 200
    assert admin.post(f"/api/holidays/{hid}/close").status_code == 409
    for r in (lotte.post(f"/api/expenses/{e}/share", json={"person": n["Daan"], "on": False}), lotte.delete(f"/api/expenses/{e}"),
              admin.post(f"/api/holidays/{hid}/members", json={"text": "Eva 06 00000008"}),
              bram.post(f"/api/holidays/{hid}/expenses", json={"payer": n["Bram"], "cents": 5, "date": TODAY, "shares": [n["Bram"]]})):
        assert r.status_code == 409
    pays = {p["from"]: p for p in hol(lotte)["payments"]}
    assert {p["cents"] for p in pays.values()} == {2500} and pays[n["Bram"]]["phone"] == "31600000001"
    pid = pays[n["Bram"]]["id"]
    msg = "Wil je mij € 25,00 betalen via https://tikkie.me/pay/abc123? Deze link is geldig tot morgen."
    assert bram.patch(f"/api/payments/{pid}", json={"link": msg}).status_code == 403
    assert lotte.patch(f"/api/payments/{pid}", json={"link": msg}).json()["link"] == "https://tikkie.me/pay/abc123"
    for bad in ("javascript:alert(1)", "http://tikkie.me/x", "geen link"):
        assert lotte.patch(f"/api/payments/{pid}", json={"link": bad}).status_code == 400
    lotte.patch(f"/api/payments/{pid}", json={"opened": True})
    mine = next(p for p in hol(bram)["payments"] if p["from"] == n["Bram"])
    assert mine["opened"] and mine["link"].startswith("https://tikkie.me/pay/abc123") and "phone" not in mine
    assert "link" not in next(p for p in hol(admin)["payments"] if p["from"] == n["Bram"])  # niet jouw betaling
    assert admin.patch(f"/api/payments/{pid}", json={"paid": True}).status_code == 404
    assert bram.patch(f"/api/payments/{pid}", json={"paid": True}).status_code == 200
    assert admin.post(f"/api/holidays/{hid}/reopen").status_code == 409
    lotte.patch(f"/api/payments/{pid}", json={"paid": False})
    assert bram.post(f"/api/holidays/{hid}/reopen").status_code == 403
    assert admin.post(f"/api/holidays/{hid}/reopen").status_code == 200
    assert hol(admin)["wipe_on"] is None and not hol(admin)["closed"]


def test_link_cleaning():
    assert main.clean_link("Betaal via https://tikkie.me/pay/abc123?") == "https://tikkie.me/pay/abc123"
    assert main.clean_link("https://tikkie.me/pay/a?b=1") == "https://tikkie.me/pay/a?b=1"
    assert main.clean_link("tikkie.me/pay/abc") == "https://tikkie.me/pay/abc"
    assert main.clean_link(" ") == ""


def test_month_later():
    assert main.month_later(dt.date(2027, 1, 31)) == dt.date(2027, 2, 28)
    assert main.month_later(dt.date(2026, 12, 23)) == dt.date(2027, 1, 23)


def test_everything_is_wiped_after_a_month(admin, monkeypatch):
    monkeypatch.setattr(receipt, "read", lambda img: {"cents": None, "date": None, "shop": ""})
    hid, keep = make(admin), make(admin, "Bram 06 00000001\nEva 06 00000007", "Parijs")
    n = ids(admin, hid)
    lotte = as_person(admin, hid, "Lotte")
    ph = lotte.post(f"/api/holidays/{hid}/photos", content=photo()).json()["id"]
    spend(lotte, hid, n["Lotte"], 1000, list(n.values()), photo=ph)
    lotte.post(f"/api/holidays/{hid}/items", json={"text": "melk"})
    admin.post(f"/api/holidays/{hid}/close")
    due = main.month_later(dt.date.today())
    main.cleanup(due - dt.timedelta(days=1))
    assert os.listdir(db.photo_dir()) == [ph + ".jpg"]
    main.cleanup(due)
    assert os.listdir(db.photo_dir()) == []
    assert lotte.get("/api/state").status_code == 401
    assert {p["name"] for p in db.q("SELECT name FROM persons")} == {"Noor", "Bram", "Eva"}
    for t in ("items", "expenses", "shares", "payments", "photos"):
        assert db.q(f"SELECT * FROM {t}") == []
    assert [x["id"] for x in admin.get("/api/state").json()["holidays"]] == [keep]


def test_delete_closed_holiday(admin):
    hid = make(admin)
    n = ids(admin, hid)
    spend(admin, hid, n["Noor"], 1000, list(n.values()))
    admin.post(f"/api/holidays/{hid}/close")
    assert admin.delete(f"/api/holidays/{hid}").status_code == 200
    assert db.one("SELECT COUNT(*) n FROM persons")["n"] == 1


# ---------- bonnetje lezen ----------
@pytest.mark.parametrize("text,want", [
    ("SUBTOTAAL 50,00\nJE VOORDEEL 2,60\nTOTAAL 47,40\nPIN 47,40", 4740),
    ("Totaal EUR 1.234,50", 123450), ("TOTAAL\n12.95", 1295), ("Te betalen: € 8,05\nContant 10,00\nTerug 1,95", 805),
    ("Totaal 21% btw 3,00\nTotaal 9,99", 999), ("Brood 2,79", None), ("PINNEN 31,20", 3120)])
def test_find_total(text, want):
    assert receipt.find_total(text) == want


def test_find_date_and_shop():
    t = dt.date(2027, 2, 20)
    assert receipt.find_date("19-02-2027 14:03", t) == "2027-02-19"
    assert receipt.find_date("18/02/27", t) == "2027-02-18"
    assert receipt.find_date("01-01-2019 en 40-02-2027", t) is None
    assert receipt.find_shop("ALBERT HEIJN 1234\nTexel") == "Albert Heijn"


# ---------- thema ----------
def test_theme_per_holiday(admin):
    a, b = make(admin), make(admin, text="", name="Wintersport")
    bram = as_person(admin, a, "Bram")
    assert hol(bram, a)["theme"] == "standaard"
    assert bram.put(f"/api/holidays/{a}/theme", json={"theme": "zomer"}).status_code == 403
    assert admin.put(f"/api/holidays/{b}/theme", json={"theme": "sneeuw"}).status_code == 200
    assert admin.put(f"/api/holidays/{a}/theme", json={"theme": "zomer"}).status_code == 200
    assert admin.put(f"/api/holidays/{a}/theme", json={"theme": "herfst"}).status_code == 422
    assert (hol(bram, a)["theme"], hol(admin, b)["theme"]) == ("zomer", "sneeuw")


def test_old_database_gets_theme(app, tmp_path):
    db.run("ALTER TABLE holidays DROP COLUMN theme")
    db.run("INSERT INTO holidays(name,start,end,created) VALUES('Oud',?,?,0)", (TODAY, TODAY))
    db.reset_for_tests(str(tmp_path))
    assert db.one("SELECT theme FROM holidays")["theme"] == "standaard"


# ---------- bestanden ----------
def test_static_versions_match():
    root = os.path.join(os.path.dirname(__file__), "..", "static")
    html, sw = (open(os.path.join(root, f), encoding="utf-8").read() for f in ("index.html", "sw.js"))
    v = set(re.findall(r"(?:style\.css|app\.js)\?v=(\d+)", html + sw)) | set(re.findall(r"costalot-v(\d+)", sw))
    assert len(v) == 1


def test_old_ipad_javascript():
    js = open(os.path.join(os.path.dirname(__file__), "..", "static", "app.js"), encoding="utf-8").read()
    code = js.split("\n", 1)[1]
    assert not re.search(r"\?\.[A-Za-z_(\[]|\?\?|\.at\(|replaceAll|structuredClone", code)

"""Het geplakte lijstje lezen: per regel een naam en een telefoonnummer."""
import re

PHONE = re.compile(r"(?:\+|\b)\(?\d[\d\s\-().\u00a0\u2011\u2013/]{6,}\d")
MAX_PEOPLE = 30


def normalize_phone(raw: str) -> str | None:
    """'06-1234 5678' -> '31612345678'. Alleen cijfers, internationaal, zoals WhatsApp het wil."""
    raw = raw.strip()
    plus = raw.lstrip("( ").startswith("+")
    d = re.sub(r"\D", "", raw.replace("(0)", ""))
    if not plus and d.startswith("00"):
        plus, d = True, d[2:]
    if plus:
        ok = 8 <= len(d) <= 15 and d[0] != "0"
        if d.startswith("31"):
            ok = len(d) == 11
        return d if ok else None
    if len(d) == 10 and d.startswith("06"):
        return "31" + d[1:]
    if len(d) == 11 and d.startswith("316"):
        return d
    if len(d) == 9 and d.startswith("6"):  # Excel laat de eerste 0 weg
        return "31" + d
    return None


def show_phone(p: str | None) -> str:
    if not p:
        return ""
    if p.startswith("316") and len(p) == 11:
        return f"06 {p[3:7]} {p[7:]}"
    return "+" + p


def clean_name(s: str) -> str:
    s = re.sub(r"\s+", " ", s.replace("\u200e", "").replace("\u202a", "").replace("\u202c", ""))
    s = re.sub(r"^\s*(?:[-*•·]+|\d{1,2}[.)])\s*", "", s)
    return s.strip(" \t,;:|-–<>()\"'").strip()[:40]


def parse_people(text: str) -> tuple[list[dict], list[dict]]:
    """Geeft (mensen, regels die niet kloppen met uitleg)."""
    people, errors = [], []
    seen_names, seen_phones = set(), set()
    for line in (text or "").splitlines():
        line = line.strip()
        if not line:
            continue
        m = PHONE.search(line)
        phone = normalize_phone(m.group(0)) if m else None
        name = clean_name(line[:m.start()] + " " + line[m.end():]) if m else ""
        why = None
        if not m:
            why = "ik zie geen telefoonnummer"
        elif not phone:
            why = "het nummer klopt niet"
        elif not name or not re.search(r"[^\W\d_]", name):
            why = "ik zie geen naam"
        elif name.lower() in seen_names:
            why = "deze naam staat er twee keer in, zet er een letter achter"
        elif phone in seen_phones:
            why = "dit nummer staat er twee keer in"
        elif len(people) >= MAX_PEOPLE:
            why = f"er kunnen hooguit {MAX_PEOPLE} mensen mee"
        if why:
            errors.append({"line": line[:80], "why": why})
            continue
        seen_names.add(name.lower())
        seen_phones.add(phone)
        people.append({"name": name, "phone": phone})
    return people, errors

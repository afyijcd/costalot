"""Foto van een bonnetje: opschonen, bewaren en het eindbedrag eraf lezen.

Het lezen gebeurt met Tesseract op deze server; er gaat geen foto naar buiten. Het is een
hulpje, geen waarheid: de gebruiker controleert het bedrag altijd zelf.
"""
import datetime as dt
import io
import logging
import os
import re
import secrets
import subprocess
import threading

from PIL import Image, ImageOps

from . import db

log = logging.getLogger("bon")

MAX_BYTES = 15 * 1024 * 1024
MAX_SIDE = 2000
Image.MAX_IMAGE_PIXELS = 80_000_000
_ocr = threading.Semaphore(1)  # één tegelijk, de server doet nog meer

AMOUNT = re.compile(r"(?<![\d.,])(\d{1,3}(?:[. ]\d{3})+|\d{1,5})\s?[.,]\s?(\d{2})(?![\d])(?![.,]\d)")
SUBTOTAL = re.compile(r"sub\s*-?\s*tot|korting|voordeel|btw|b\.t\.w|zegel|excl|statiegeld|wisselgeld|terug|punten", re.I)
TOTAL = [re.compile(r, re.I) for r in (
    r"te\s*betalen|totaal\s*bedrag|eind\s*(?:bedrag|totaal)",
    r"\bt[o0]taa[l1i]\b|\btotal\b|\bsumme\b|\bgesamt\b|\bmontant\b",
    r"\bbetaald\b|\bpin(?:nen)?\b|\bbankpas\b|\bkaart\b|\bmaestro\b|\bv\s?pay\b|\bvisa\b|\bmastercard\b|\bbedrag\b",
)]
DATE = re.compile(r"(?<!\d)(\d{1,2})\s?[-/.]\s?(\d{1,2})\s?[-/.]\s?(20\d{2}|\d{2})(?!\d)")
SHOPS = [("albert heijn", "Albert Heijn"), ("albert", "Albert Heijn"), ("jumbo", "Jumbo"), ("lidl", "Lidl"),
         ("aldi", "Aldi"), ("dirk", "Dirk"), ("dekamarkt", "DekaMarkt"), ("deka", "DekaMarkt"), ("hoogvliet", "Hoogvliet"),
         ("vomar", "Vomar"), ("plus", "Plus"), ("coop", "Coop"), ("spar", "Spar"), ("picnic", "Picnic"), ("ekoplaza", "Ekoplaza"),
         ("kruidvat", "Kruidvat"), ("etos", "Etos"), ("hema", "HEMA"), ("action", "Action"), ("gamma", "Gamma"),
         ("carrefour", "Carrefour"), ("intermarch", "Intermarché"), ("leclerc", "E.Leclerc"), ("delhaize", "Delhaize"),
         ("colruyt", "Colruyt"), ("rewe", "Rewe"), ("edeka", "Edeka"), ("mercadona", "Mercadona")]


def load(data: bytes) -> Image.Image:
    """Zet de upload om naar een gewone foto. Locatie en andere extra gegevens gaan eraf."""
    img = Image.open(io.BytesIO(data))
    if img.format not in ("JPEG", "PNG", "WEBP", "MPO"):
        raise ValueError("geen foto")
    img = ImageOps.exif_transpose(img)
    img = img.convert("RGB")
    img.thumbnail((MAX_SIDE, MAX_SIDE))
    return img


def path(photo_id: str) -> str:
    return os.path.join(db.photo_dir(), photo_id + ".jpg")


def save(img: Image.Image) -> str:
    photo_id = secrets.token_hex(16)
    clean = Image.new("RGB", img.size)
    clean.paste(img)
    clean.save(path(photo_id), "JPEG", quality=80)
    return photo_id


def remove(photo_id: str):
    try:
        os.remove(path(photo_id))
    except FileNotFoundError:
        pass


def _amounts(line: str) -> list[int]:
    return [int(re.sub(r"\D", "", a)) * 100 + int(b) for a, b in AMOUNT.findall(line)]


def find_total(text: str) -> int | None:
    lines = [ln for ln in text.splitlines() if ln.strip()]
    for rx in TOTAL:
        hits = []
        for i, line in enumerate(lines):
            if not rx.search(line) or SUBTOTAL.search(line):
                continue
            found = _amounts(line)
            if not found and i + 1 < len(lines) and not SUBTOTAL.search(lines[i + 1]):
                found = _amounts(lines[i + 1])  # bedrag op de regel eronder
            if found:
                hits.append(found[-1])
        hits = [h for h in hits if h > 0]
        if hits:
            return max(hits)
    return None


def find_date(text: str, today: dt.date | None = None) -> str | None:
    today = today or dt.date.today()
    for d, m, y in DATE.findall(text):
        year = int(y) + (2000 if len(y) == 2 else 0)
        try:
            date = dt.date(year, int(m), int(d))
        except ValueError:
            continue
        if today - dt.timedelta(days=120) <= date <= today + dt.timedelta(days=1):
            return date.isoformat()
    return None


def find_shop(text: str) -> str:
    top = " ".join(text.lower().split("\n")[:12])
    for key, name in SHOPS:
        if re.search(r"\b" + re.escape(key), top):
            return name
    return ""


def read(img: Image.Image) -> dict:
    """{'cents', 'date', 'shop'}; wat niet te lezen is, blijft leeg."""
    empty = {"cents": None, "date": None, "shop": ""}
    g = ImageOps.autocontrast(ImageOps.grayscale(img), cutoff=1)
    if max(g.size) < 1600:
        f = 1600 / max(g.size)
        g = g.resize((int(g.width * f), int(g.height * f)), Image.LANCZOS)
    buf = io.BytesIO()
    g.save(buf, "PNG", compress_level=1)
    if not _ocr.acquire(timeout=20):
        return empty
    try:
        texts = []
        for psm in ("4", "6"):
            r = subprocess.run(["tesseract", "stdin", "stdout", "-l", "nld", "--psm", psm], input=buf.getvalue(),
                               capture_output=True, timeout=20, env={**os.environ, "OMP_THREAD_LIMIT": "2"})
            texts.append(r.stdout.decode("utf-8", "replace"))
            if find_total(texts[-1]) is not None:
                break
    except (OSError, subprocess.TimeoutExpired) as e:
        log.warning("bonnetje lezen mislukt: %s", type(e).__name__)
        return empty
    finally:
        _ocr.release()
    text = "\n".join(reversed(texts))
    return {"cents": find_total(text), "date": find_date(text), "shop": find_shop(text)}

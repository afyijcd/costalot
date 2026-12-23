"""Getypte tekst omzetten naar losse boodschappen.

"melk, brood en 2 pakken koffie"  ->  [("melk",""), ("brood",""), ("koffie","2 pakken")]
"""
import re
import unicodedata

NUMBERS = {
    "een": 1, "één": 1, "twee": 2, "drie": 3, "vier": 4, "vijf": 5, "zes": 6,
    "zeven": 7, "acht": 8, "negen": 9, "tien": 10, "elf": 11, "twaalf": 12,
    "half": 0.5, "halve": 0.5, "anderhalf": 1.5, "anderhalve": 1.5,
}
UNITS = {
    "pak", "pakken", "pakje", "pakjes", "fles", "flessen", "flesje", "flesjes",
    "zak", "zakken", "zakje", "zakjes", "blik", "blikken", "blikje", "blikjes",
    "pot", "potten", "potje", "potjes", "doos", "dozen", "doosje", "doosjes",
    "stuk", "stuks", "kilo", "kg", "gram", "g", "liter", "l", "ons", "pond",
    "bos", "bossen", "bosje", "rol", "rollen", "tros", "trossen", "krat", "kratten",
    "net", "netje", "bak", "bakje", "bakjes", "tube", "tubes", "plak", "plakken",
    "brood", "broden", "keer", "x",
}
# Woorden die geen product zijn.
FILLER = re.compile(
    r"^(zet|doe|graag|nog|ook|wat|even|alsjeblieft|svp|aub|op de (boodschappen)?lijst|op het lijstje)\b\s*",
    re.I,
)
TRAILING = re.compile(r"\s*(op de (boodschappen)?lijst|op het lijstje|alsjeblieft|graag)\s*$", re.I)
SPLIT = re.compile(r"\s*(?:,|;|\n|\+|&|\ben\b|\bplus\b)\s*", re.I)


def normalize_key(name: str) -> str:
    """Sleutel om hetzelfde product te herkennen ('Melk ' == 'melk')."""
    s = unicodedata.normalize("NFKD", name.lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _split_qty(part: str) -> tuple[str, str]:
    words = part.split()
    if not words:
        return "", ""
    qty_words = []
    first = words[0].lower()
    if re.fullmatch(r"\d+([.,]\d+)?x?", first) or first in NUMBERS:
        qty_words.append(words.pop(0))
        if words and words[0].lower() in UNITS and len(words) > 1:
            qty_words.append(words.pop(0))
    name = " ".join(words).strip()
    qty = " ".join(qty_words)
    # "een melk" is gewoon "melk"
    if qty.lower() in ("een", "één", "1"):
        qty = ""
    return name, qty


def parse_items(text: str) -> list[tuple[str, str]]:
    """Splits op komma's, 'en', 'plus' en nieuwe regels."""
    text = (text or "").strip()
    if not text:
        return []
    raws = SPLIT.split(text)
    out: list[tuple[str, str]] = []
    for raw in raws:
        part = raw.strip(" .!?")
        for _ in range(3):
            part = FILLER.sub("", part)
        part = TRAILING.sub("", part).strip(" .!?")
        if not part:
            continue
        name, qty = _split_qty(part)
        if not name:
            continue
        out.append((name[0].upper() + name[1:], qty))
    return out

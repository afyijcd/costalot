"""Rekenen met centen: wie heeft wat betaald, wat is ieders deel, en wie betaalt aan wie."""


def split(cents: int, people: list[int], offset: int = 0) -> dict[int, int]:
    """Verdeel eerlijk. Restcenten schuiven per bonnetje door, zodat niet steeds dezelfde ze betaalt."""
    people = sorted(people)
    n = len(people)
    base, rest = divmod(cents, n)
    out = {p: base for p in people}
    for i in range(rest):
        out[people[(offset + i) % n]] += 1
    return out


def balances(people: list[int], expenses: list[dict]) -> dict[int, dict]:
    """expenses: [{id, payer, cents, shares: [persoon, ...]}]"""
    out = {p: {"paid": 0, "share": 0, "balance": 0} for p in people}
    for e in expenses:
        out[e["payer"]]["paid"] += e["cents"]
        for p, c in split(e["cents"], e["shares"], e["id"]).items():
            out[p]["share"] += c
    for b in out.values():
        b["balance"] = b["paid"] - b["share"]
    return out


def transfers(bal: dict[int, int]) -> list[tuple[int, int, int]]:
    """Zo weinig mogelijk betalingen: de grootste schuld gaat naar wie het meest krijgt.
    Niemand hoeft zowel te betalen als te ontvangen."""
    b = dict(bal)
    out = []
    # Eerst wie precies tegen elkaar wegvalt: dat scheelt betalingen.
    for p in sorted(b):
        if b[p] < 0:
            match = next((c for c in sorted(b) if b[c] == -b[p]), None)
            if match is not None:
                out.append((p, match, b[match]))
                b[p] = b[match] = 0
    while any(b.values()):
        lo = min(b, key=lambda p: (b[p], p))
        hi = max(b, key=lambda p: (b[p], -p))
        x = min(-b[lo], b[hi])
        out.append((lo, hi, x))
        b[lo] += x
        b[hi] -= x
    return sorted(out, key=lambda t: (t[1], -t[2], t[0]))

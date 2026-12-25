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


def by_parts(cents: int, parts: dict[int, int], offset: int = 0) -> dict[int, int]:
    """Verdeel naar aantal delen: 2, 1 en 1 is de helft, een kwart en een kwart."""
    people = sorted(parts)
    total = sum(parts.values())
    out = {p: cents * parts[p] // total for p in people}
    # Restcenten naar wie het meest naar beneden is afgerond; bij gelijke stand om de beurt
    order = sorted(people, key=lambda p: (-(cents * parts[p] % total), (people.index(p) - offset) % len(people)))
    for p in order[:cents - sum(out.values())]:
        out[p] += 1
    return out


def divide(e: dict) -> dict[int, int]:
    """Wat ieder voor dit bonnetje betaalt, in centen. Telt altijd precies op tot het bedrag."""
    mode, values = e.get("mode", "equal"), e.get("values") or {}
    if mode == "parts":
        return by_parts(e["cents"], {p: values[p] for p in e["shares"]}, e["id"])
    if mode == "euro":
        out = {p: values[p] for p in e["shares"] if values.get(p) is not None}
        rest = [p for p in e["shares"] if p not in out]
        return {**out, **split(e["cents"] - sum(out.values()), rest, e["id"])} if rest else out
    return split(e["cents"], e["shares"], e["id"])


def balances(people: list[int], expenses: list[dict]) -> dict[int, dict]:
    """expenses: [{id, payer, cents, shares: [persoon, ...], mode, values}]"""
    out = {p: {"paid": 0, "share": 0, "balance": 0} for p in people}
    for e in expenses:
        out[e["payer"]]["paid"] += e["cents"]
        for p, c in divide(e).items():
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

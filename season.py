"""Liest eine Spieltags-Excel von Achim (Tabs "1".."n", "Spieler", "Tabelle")."""
import re, openpyxl

def position(v):
    v = str(v or "").strip()
    return "Torhüter" if v.lower().startswith("tor") else "Feldspieler" if v.lower().startswith("feld") else v

def num(v):
    return v if isinstance(v, (int, float)) else 0

def read_season(path, saison):
    wb = openpyxl.load_workbook(path, data_only=True)
    md = None
    for row in wb["Tabelle"].iter_rows(values_only=True):
        for v in row:
            if isinstance(v, str) and re.fullmatch(r"\s*\d+\. Sp\.\s*", v):
                md = int(v.strip().split(".")[0])
    teams = []
    for ws in wb.worksheets:
        if not ws.title.strip().isdigit() or not ws["C1"].value:
            continue
        rows = {}
        for r in range(1, 70):
            for c in (1, 2, 4):
                v = ws.cell(r, c).value
                if isinstance(v, str):
                    rows.setdefault(v.strip(), r)
        hdr = rows["Aufstellung:"]
        ones = [c for c in range(1, ws.max_column + 1) if ws.cell(hdr, c).value == 1]
        pcol, acol = ones[0], ones[1]
        first, minus, summe = rows["Nr."] + 1, rows["Minuspunkte"], rows["Summe:"]
        players = []
        for r in range(first, minus):
            name, posn = ws.cell(r, 3).value, position(ws.cell(r, 2).value)
            if not isinstance(name, str) or not name.strip() or posn not in ("Torhüter", "Feldspieler"):
                continue
            players.append({
                "pos": posn, "name": name.strip(), "club": ws.cell(r, 4).value, "price": num(ws.cell(r, 5).value),
                # ohne Nummer in Spalte A = in der Winterpause abgegeben
                "out": not isinstance(ws.cell(r, 1).value, (int, float)),
                "pts": [num(ws.cell(r, pcol + m).value) for m in range(md)],
                "on": [num(ws.cell(r, acol + m).value) for m in range(md)],
            })
        notes = []
        for r in range(rows.get("Bemerkungen:", 10**6) + 1, ws.max_row + 1):
            v = ws.cell(r, 1).value
            if v not in (None, ""):
                notes.append(str(v).strip())
        budget = next((num(ws.cell(rr, 5).value) for k, rr in rows.items() if k.startswith("Budget zur Winterpause")), None)
        if budget is None:
            budget = next((num(ws.cell(rr, 5).value) for k, rr in rows.items() if k.startswith("variables Budget")), None)
        teams.append({
            "no": int(ws.title.strip()), "team": str(ws["C1"].value).strip(),
            "manager": str(ws["C3"].value or "").strip(), "budget": budget, "players": players,
            "minus": [num(ws.cell(minus, pcol + m).value) for m in range(md)],
            "pts": [num(ws.cell(summe, pcol + m).value) for m in range(md)],
            "notes": notes,
        })
    # Spielerliste: je Spieltag ein Block ab "Note" (6 oder 7 Spalten, je nach Jahr mit DFB-Pokal)
    ws = wb["Spieler"]
    hdr = [ws.cell(2, c).value for c in range(1, ws.max_column + 1)]
    notes_at = [i for i, v in enumerate(hdr) if v == "Note"]
    width = notes_at[1] - notes_at[0]
    s_off = next(i for i in range(width) if str(hdr[notes_at[0] + i]).strip().lower() == "summe")
    players = []
    for r in range(3, ws.max_row + 1):
        name = ws.cell(r, 1).value
        if not name:
            continue
        g = []
        for m in range(md):
            c = notes_at[0] + width * m + 1
            note = ws.cell(r, c).value
            g.append([note if isinstance(note, (int, float)) and note > 0 else None,
                      num(ws.cell(r, c + 1).value), num(ws.cell(r, c + s_off).value)])
        players.append({"name": str(name).strip(), "club": ws.cell(r, 2).value, "pos": position(ws.cell(r, 3).value),
                        "price": num(ws.cell(r, 4).value), "g": g})
    start_budget = 36
    w1 = wb.worksheets[0]
    for r in range(1, 20):
        if str(w1.cell(r, 1).value or "").strip().startswith("Budget") and isinstance(w1.cell(r, 3).value, (int, float)):
            start_budget = w1.cell(r, 3).value
            break
    return {"saison": saison, "spieltag": md, "budget": start_budget, "teams": teams, "players": players}

# Verschiedene Namen derselben Person -> Name wie in Achims ewiger Tabelle
ALIAS = {
    "Cadde Lehmann": "Carsten Lehmann",
    "Günaldo": "Günther Klatt",
    "Hans Albers": "Dirk Probst",
    "Jackson Irvine": "Dirk Probst",
}

def persons(manager):
    """'Lena & Lisa Speth' -> ['Lena Speth', 'Lisa Speth'], Spitznamen über ALIAS."""
    parts = [x.strip() for x in str(manager or "").split("&") if x.strip()]
    last = " ".join(parts[-1].split()[1:]) if len(parts) > 1 else ""
    return [ALIAS.get(x if (not last or " " in x) else f"{x} {last}", x if (not last or " " in x) else f"{x} {last}") for x in parts]

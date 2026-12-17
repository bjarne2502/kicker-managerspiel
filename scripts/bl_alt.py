"""Bundesliga-Ergebnisse 2000/01–2009/10 für die App (OpenLigaDB ist dort unvollständig).
Quelle: footballcsv/deutschland (gemeinfrei, CC0), Spalten Matchday, Date, Team 1, FT, Team 2.
Erzeugt daten/bl/<Jahr>.json im Aufbau von OpenLigaDB (nur Endstand, ohne Uhrzeit, Halbzeit und Torschützen).
Aufruf: python scripts/bl_alt.py <Ordner mit 2000s/...>"""
import csv, json, sys, pathlib, datetime, zlib

KEY = {"1. FC Kaiserslautern": "Kaiserslautern", "1. FC Köln": "Köln", "1. FC Nürnberg": "Nürnberg", "1. FSV Mainz 05": "Mainz",
       "Alemannia Aachen": "Aachen", "Arminia Bielefeld": "Bielefeld", "Bayer 04 Leverkusen": "Leverkusen", "Bayern München": "Bayern",
       "Bor. Mönchengladbach": "Gladbach", "Borussia Dortmund": "Dortmund", "Eintracht Frankfurt": "Frankfurt", "Energie Cottbus": "Cottbus",
       "FC Schalke 04": "Schalke", "FC St. Pauli": "Pauli", "Hamburger SV": "HSV", "Hannover 96": "Hannover", "Hansa Rostock": "Rostock",
       "Hertha BSC": "Hertha", "Karlsruher SC": "Karlsruhe", "MSV Duisburg": "Duisburg", "SC Freiburg": "Freiburg",
       "SpVgg Unterhaching": "Unterhaching", "TSG 1899 Hoffenheim": "Hoffenheim", "TSV 1860 München": "1860", "VfB Stuttgart": "Stuttgart",
       "VfL Bochum": "Bochum", "VfL Wolfsburg": "Wolfsburg", "Werder Bremen": "Bremen"}

src = pathlib.Path(sys.argv[1])
out = pathlib.Path(__file__).resolve().parent.parent / "daten" / "bl"
out.mkdir(parents=True, exist_ok=True)
for f in sorted(src.glob("2000s/*/de.1.csv")):
    year = int(f.parent.name[:4])
    team = lambda n: {"teamId": zlib.crc32(n.encode()) % 100000, "teamName": n, "shortName": KEY[n]}
    ms = []
    for i, r in enumerate(csv.DictReader(open(f, encoding="utf-8"))):
        a, b = map(int, r["FT"].split("-"))
        d = datetime.datetime.strptime(r["Date"], "%a %b %d %Y").date().isoformat()
        ms.append({"matchID": year * 1000 + i, "matchDateTime": d + "T15:30:00", "noTime": True, "matchIsFinished": True,
                   "group": {"groupOrderID": int(r["Matchday"])}, "team1": team(r["Team 1"]), "team2": team(r["Team 2"]),
                   "matchResults": [{"resultTypeID": 2, "resultOrderID": 2, "pointsTeam1": a, "pointsTeam2": b}], "goals": []})
    assert len(ms) == 306, (f, len(ms))
    (out / f"{year}.json").write_text(json.dumps(ms, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(year, len(ms), "Spiele")

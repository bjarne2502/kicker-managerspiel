"""Einmalig: Grundgerüst (Spieltag, Paarung, Datum, Endstand) 2000/01–2020/21 aus footballcsv/deutschland (CC0)
nach daten/bl/basis/<Jahr>.json. Aufruf: python scripts/bl_basis.py <Pfad zu footballcsv/deutschland>"""
import csv, json, sys, pathlib, datetime
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from vereine import key

src = pathlib.Path(sys.argv[1])
out = pathlib.Path(__file__).resolve().parent.parent / "daten" / "bl" / "basis"
out.mkdir(parents=True, exist_ok=True)
for f in sorted(src.glob("20[012]0s/*/de.1.csv")):
    year = int(f.parent.name[:4])
    ms = []
    rows = list(csv.DictReader(open(f, encoding="utf-8")))
    if len(rows) != 306 or any(not r["FT"] for r in rows):
        print(year, "unvollständig, übersprungen")
        continue
    for r in rows:
        a, b = map(int, r["FT"].split("-"))
        ms.append({"md": int(r.get("Matchday") or r["Round"]), "date": datetime.datetime.strptime(r["Date"], "%a %b %d %Y").date().isoformat(),
                   "h": key(r["Team 1"]), "a": key(r["Team 2"]), "hn": r["Team 1"], "an": r["Team 2"], "ft": [a, b]})
    assert len(ms) == 306 and len({(m["h"], m["a"]) for m in ms}) == 306, f
    (out / f"{year}.json").write_text(json.dumps(ms, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(year, "ok")

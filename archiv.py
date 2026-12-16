"""Einmalig: baut archiv.json aus Achims alten Saisonordnern.
Aufruf:  python archiv.py "Pfad/zum/entpackten/Ordner"
Erwartet Unterordner "Managerspiel 2018,19" usw. mit Hinrunde/Rückrunde und einer "ewige Tabelle*.xls"."""
import sys, glob, os, re, json, pathlib, warnings
warnings.filterwarnings("ignore")
import xlrd
from season import read_season, persons

# Spielgemeinschaften, die im Excel nur unter einem Namen stehen (Saison, Manager) -> Personen
SPIELGEMEINSCHAFT = {("2024/25", "Lena Speth"): ["Lena Speth", "Lisa Speth"]}

root = sys.argv[1]
seasons = []
for d in sorted(glob.glob(os.path.join(root, "Managerspiel *")), reverse=True):
    files = sorted(glob.glob(os.path.join(d, "*runde", "*.xlsx")))
    if not files:
        continue
    saison = os.path.basename(d).split()[-1].replace(",", "/")
    seasons.append(read_season(files[-1], saison))
    print(saison, os.path.basename(files[-1]), len(seasons[-1]["teams"]), "Teams")

# Ewige Tabelle: neueste .xls als Grundlage
xls = sorted(glob.glob(os.path.join(root, "*", "ewige Tabelle*.xls")))[-1]
sh = xlrd.open_workbook(xls).sheet_by_index(0)
hdr = next(r for r in range(sh.nrows) if "00/01" in [str(v) for v in sh.row_values(r)])
cols = [(c, str(sh.cell_value(hdr, c))) for c in range(sh.ncols) if re.fullmatch(r"\d\d/\d\d", str(sh.cell_value(hdr, c)))]
people = {}
for r in range(hdr + 1, sh.nrows):
    name = str(sh.cell_value(r, 2)).strip()
    if not name or not isinstance(sh.cell_value(r, 0), float):
        continue
    name = re.sub(r"\s*\)\**\s*$", "", name).strip()
    people[name] = {c: sh.cell_value(r, i) for i, c in cols if isinstance(sh.cell_value(r, i), float)}
cnames = [c for _, c in cols]
print("ewige Tabelle:", os.path.relpath(xls, root), cnames[0], "bis", cnames[-1], len(people), "Personen")

# spätere Saisons aus den Excel-Endständen ergänzen (Spielgemeinschaft = halbe Punktzahl, aufgerundet)
for s in sorted(seasons, key=lambda x: x["saison"]):
    c = s["saison"][2:4] + "/" + s["saison"][5:7]
    if c in cnames:
        continue
    cnames.append(c)
    for t in s["teams"]:
        who = SPIELGEMEINSCHAFT.get((s["saison"], t["manager"])) or persons(t["manager"])
        pts = sum(t["pts"])
        share = pts if len(who) == 1 else int(pts / len(who) + 0.5)
        for n in who:
            people.setdefault(n, {})[c] = share
    print("ergänzt", c)

ewige = {"cols": cnames, "people": [{"name": n, "pts": [v.get(c) for c in cnames]} for n, v in people.items()]}
for p in ewige["people"]:
    p["pts"] = [int(v) if isinstance(v, float) and v.is_integer() else v for v in p["pts"]]
out = pathlib.Path(__file__).parent / "daten" / "archiv.json"
out.parent.mkdir(exist_ok=True)
out.write_text(json.dumps({"seasons": seasons, "ewige": ewige}, ensure_ascii=False), encoding="utf-8")
print("->", out, round(out.stat().st_size / 1024), "KB")

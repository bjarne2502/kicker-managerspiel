"""Ergänzt daten/bl/<Jahr>.json (2000/01–2009/10) um Halbzeitstand, Schiedsrichter, Schüsse, Ecken, Fouls und Karten
aus football-data.co.uk (frei nutzbare CSV-Dateien, https://www.football-data.co.uk/germanym.php).
Läuft als GitHub Action (.github/workflows/bundesliga-alt.yml), weil die Seite nur von dort erreichbar ist.
Zuordnung: gleiches Datum und gleiches Endergebnis, bei mehreren Treffern zusätzlich über den Vereinsnamen.
Ungetestet, bitte gegenprüfen."""
import csv, io, json, pathlib, sys, unicodedata, urllib.request, datetime

ROOT = pathlib.Path(__file__).resolve().parent.parent
FD = {"bayern munich": "Bayern", "dortmund": "Dortmund", "hamburg": "HSV", "bielefeld": "Bielefeld", "leverkusen": "Leverkusen",
      "mainz": "Mainz", "bochum": "Bochum", "m'gladbach": "Gladbach", "mgladbach": "Gladbach", "ein frankfurt": "Frankfurt",
      "frankfurt": "Frankfurt", "cottbus": "Cottbus", "energie cottbus": "Cottbus", "schalke 04": "Schalke", "hannover": "Hannover",
      "hansa rostock": "Rostock", "rostock": "Rostock", "hertha": "Hertha", "karlsruhe": "Karlsruhe", "duisburg": "Duisburg",
      "freiburg": "Freiburg", "unterhaching": "Unterhaching", "hoffenheim": "Hoffenheim", "munich 1860": "1860", "1860 munich": "1860",
      "stuttgart": "Stuttgart", "wolfsburg": "Wolfsburg", "werder bremen": "Bremen", "kaiserslautern": "Kaiserslautern",
      "fc koln": "Köln", "koln": "Köln", "nurnberg": "Nürnberg", "aachen": "Aachen", "alemannia aachen": "Aachen", "st pauli": "Pauli"}


def norm(s):
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower().replace(".", "").strip()


def num(v):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return None


def date(s):
    for f in ("%d/%m/%Y", "%d/%m/%y"):
        try:
            return datetime.datetime.strptime(s.strip(), f).date().isoformat()
        except ValueError:
            pass
    return None


bad = 0
for year in range(2000, 2010):
    path = ROOT / "daten" / "bl" / f"{year}.json"
    ms = json.loads(path.read_text(encoding="utf-8"))
    code = f"{year % 100:02d}{(year + 1) % 100:02d}"
    raw = urllib.request.urlopen(f"https://www.football-data.co.uk/mmz4281/{code}/D1.csv", timeout=60).read()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("latin-1")
    rows = [r for r in csv.DictReader(io.StringIO(text)) if r.get("HomeTeam")]
    done = set()
    for r in rows:
        d, fh, fa = date(r.get("Date", "")), num(r.get("FTHG")), num(r.get("FTAG"))
        cand = [g for g in ms if g["matchID"] not in done and g["matchDateTime"][:10] == d
                and g["matchResults"][0]["pointsTeam1"] == fh and g["matchResults"][0]["pointsTeam2"] == fa]
        if len(cand) > 1:
            h = FD.get(norm(r["HomeTeam"]))
            cand = [g for g in cand if g["team1"]["shortName"] == h]
        if len(cand) != 1:
            # Datum kann um einen Tag abweichen: über die Vereine suchen
            h, a = FD.get(norm(r["HomeTeam"])), FD.get(norm(r["AwayTeam"]))
            cand = [g for g in ms if g["matchID"] not in done and g["team1"]["shortName"] == h and g["team2"]["shortName"] == a]
        if len(cand) != 1:
            print(f"  {year}: nicht zugeordnet: {r.get('Date')} {r['HomeTeam']} {fh}:{fa} {r['AwayTeam']}")
            bad += 1
            continue
        g = cand[0]
        done.add(g["matchID"])
        hh, ha = num(r.get("HTHG")), num(r.get("HTAG"))
        g["matchResults"] = [x for x in g["matchResults"] if x["resultTypeID"] != 1]
        if hh is not None and ha is not None:
            g["matchResults"].insert(0, {"resultTypeID": 1, "resultOrderID": 1, "pointsTeam1": hh, "pointsTeam2": ha})
        st = {k: num(r.get(c)) for k, c in (("s1", "HS"), ("s2", "AS"), ("t1", "HST"), ("t2", "AST"), ("c1", "HC"), ("c2", "AC"),
                                            ("f1", "HF"), ("f2", "AF"), ("y1", "HY"), ("y2", "AY"), ("r1", "HR"), ("r2", "AR"))}
        st = {k: v for k, v in st.items() if v is not None}
        if (r.get("Referee") or "").strip():
            st["ref"] = r["Referee"].strip()
        if st:
            g["stats"] = st
    print(f"{year}/{(year + 1) % 100:02d}: {len(done)} von {len(ms)} Spielen ergänzt")
    path.write_text(json.dumps(ms, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
if bad:
    print(f"{bad} Zeilen nicht zugeordnet (siehe oben)")

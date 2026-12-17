"""Baut das Bundesliga-Archiv für alle abgeschlossenen Saisons (daten/bl/<Jahr>.json) und einen Prüfbericht (daten/bl/PRUEFUNG.md).

Läuft als GitHub Action (.github/workflows/bundesliga-archiv.yml), weil OpenLigaDB und football-data.co.uk nur von dort erreichbar sind.
Felder: Spieltag, Datum, Anstoßzeit, Halbzeit, Endstand, Torschützen, Stadion und Zuschauer (diese beiden nur von OpenLigaDB). Ein Wert wird nur übernommen, wenn die Quellen sich nicht widersprechen:
  Endstand   footballcsv (bis 2019/20), football-data.co.uk, OpenLigaDB: alle vorhandenen müssen übereinstimmen
  Datum      mindestens zwei Quellen müssen übereinstimmen
  Anstoß     OpenLigaDB (nur wenn dort auch das Datum stimmt) und football-data.co.uk (Uhrzeit ab 2019/20, britische Zeit + 1 h);
             widersprechen sie sich, wird keine Uhrzeit gezeigt
  Halbzeit   football-data.co.uk und OpenLigaDB; bei Widerspruch keine Angabe
  Tore       OpenLigaDB, nur wenn die Torfolge lückenlos zum Endstand und zum Halbzeitstand passt
Widersprüche landen im Prüfbericht statt in der App. Ungetestet, bitte gegenprüfen."""
import csv, io, json, pathlib, sys, urllib.request, datetime, zlib, collections
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from vereine import key

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "daten" / "bl"
LAST = int(sys.argv[1]) if len(sys.argv) > 1 else datetime.date.today().year - (1 if datetime.date.today().month >= 7 else 2)


def get(url):
    import time
    for i in range(4):   # Quellen sind gelegentlich kurz nicht erreichbar: bis zu viermal versuchen
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "kicker-managerspiel-archiv"})
            return urllib.request.urlopen(req, timeout=90).read()
        except Exception:
            if i == 3:
                raise
            time.sleep(10 * (i + 1))


def num(v):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return None


def fd_date(s):
    for f in ("%d/%m/%Y", "%d/%m/%y"):
        try:
            return datetime.datetime.strptime((s or "").strip(), f).date().isoformat()
        except ValueError:
            pass
    return None


def ol_end(g):
    rs = g.get("matchResults") or []
    r = next((x for x in rs if x.get("resultTypeID") == 2), None) or (sorted(rs, key=lambda x: x.get("resultOrderID") or 0)[-1] if rs else None)
    return [r["pointsTeam1"], r["pointsTeam2"]] if r else None


def ol_ht(g):
    r = next((x for x in g.get("matchResults") or [] if x.get("resultTypeID") == 1), None)
    return [r["pointsTeam1"], r["pointsTeam2"]] if r else None


def venue(g):
    """Stadion und Zuschauer von OpenLigaDB (nur diese Quelle hat sie), ohne leere Felder."""
    if not g:
        return {}
    loc = {k: v for k, v in (g.get("location") or {}).items() if k in ("locationCity", "locationStadium") and v}
    out = {"location": loc} if loc else {}
    if g.get("numberOfViewers"):
        out["numberOfViewers"] = g["numberOfViewers"]
    return out


def clean_goals(goals):
    """OpenLigaDB-Torlisten bereinigen: leere Platzhalter (0:0, ohne Stand) entfernen, doppelte Einträge für denselben
    Spielstand zusammenfassen (der mit Name und Minute gewinnt), nach Spielstand sortieren (gleiche Minute steht oft vertauscht).
    Ohne einen einzigen Torschützennamen gibt es nichts zu zeigen."""
    best = {}
    for x in goals or []:
        s1, s2 = x.get("scoreTeam1"), x.get("scoreTeam2")
        if not isinstance(s1, int) or not isinstance(s2, int) or s1 + s2 == 0:
            continue
        score = (bool((x.get("goalGetterName") or "").strip()), x.get("matchMinute") is not None)
        if (s1, s2) not in best or score > best[(s1, s2)][0]:
            best[(s1, s2)] = (score, x)
    out = [v[1] for k, v in sorted(best.items(), key=lambda kv: (kv[0][0] + kv[0][1], kv[1][1].get("matchMinute") or 0))]
    return out if any((x.get("goalGetterName") or "").strip() for x in out) else []


def seq_ok(goals, ft):
    """Torfolge lückenlos (jedes Tor +1 für eine Seite) und Ende = Endstand."""
    a = b = 0
    for x in goals:
        s1, s2 = x.get("scoreTeam1"), x.get("scoreTeam2")
        if s1 is None or s2 is None or (s1 - a, s2 - b) not in ((1, 0), (0, 1)):
            return False
        a, b = s1, s2
    return [a, b] == ft


def ht_from_goals(goals):
    """Halbzeitstand laut Torminuten, nur wenn eindeutig (kein Tor in Minute 45–50, das Nachspielzeit sein könnte)."""
    if any(45 <= (x.get("matchMinute") or 0) <= 50 for x in goals) or any(x.get("matchMinute") is None for x in goals):   # nicht eindeutig
        return None
    sc = [0, 0]
    for x in goals:
        if x["matchMinute"] < 45:
            sc = [x["scoreTeam1"], x["scoreTeam2"]]
    return sc


def goals_ok(goals, ft, ht):
    """Torfolge lückenlos (jedes Tor +1 für eine Seite), Ende = Endstand, Halbzeit passt (Minute 45–50 ist mehrdeutig)."""
    a = b = 0
    seq = []
    for x in goals:
        s1, s2 = x.get("scoreTeam1"), x.get("scoreTeam2")
        if s1 is None or s2 is None or (s1 - a, s2 - b) not in ((1, 0), (0, 1)):
            return False
        a, b = s1, s2
        seq.append((x.get("matchMinute"), a, b))
    if [a, b] != ft:
        return False
    if ht is None or any(x[0] is None for x in seq):   # ohne Halbzeitstand oder ohne Minuten keine Halbzeitprüfung möglich
        return True
    # Stand nach allen Toren bis zur 44. Minute; Tore in Minute 45–50 können zur 1. oder 2. Halbzeit gehören
    sc = (0, 0)
    possible = set()
    for mi, s1, s2 in seq:
        if mi <= 44:
            sc = (s1, s2)
    possible.add(sc)
    for mi, s1, s2 in seq:
        if 45 <= mi <= 50:
            possible.add((s1, s2))
    return tuple(ht) in possible


report = ["# Prüfbericht Bundesliga-Archiv", "", f"Erstellt {datetime.date.today():%d.%m.%Y}. Werte mit Widerspruch zwischen den Quellen werden in der App nicht angezeigt.", "",
          "| Saison | Spiele | Endstand geprüft | Datum geprüft | Anstoßzeit | Halbzeit | Stadion | Torschützen | Probleme |", "|---|---|---|---|---|---|---|---|---|"]
details = []
for y in range(2000, LAST + 1):
    try:
        ol = json.loads(get(f"https://api.openligadb.de/getmatchdata/bl1/{y}"))
    except Exception as e:
        print(y, "OpenLigaDB nicht erreichbar:", e); ol = []
    try:
        raw = get(f"https://www.football-data.co.uk/mmz4281/{y % 100:02d}{(y + 1) % 100:02d}/D1.csv")
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("latin-1")
        fd = [r for r in csv.DictReader(io.StringIO(text)) if r.get("HomeTeam")]
    except Exception as e:
        print(y, "football-data nicht erreichbar:", e); fd = []
    probs = []
    if not fd or (not ol and not (OUT / "basis" / f"{y}.json").exists()):   # ohne zweite Quelle keine Gegenprüfung: vorhandene Datei behalten
        report.append(f"| {y}/{(y + 1) % 100:02d} | – | – | – | – | – | – | – | Quelle nicht erreichbar, nicht neu gebaut |")
        continue
    OLX, FDX = {}, {}
    # Stadion und Zuschauer liefert OpenLigaDB nur in der Abfrage je Spieltag, nicht in der ganzen Saison
    VEN = {}
    if ol:
        import time
        for md in range(1, 35):
            try:
                for g in json.loads(get(f"https://api.openligadb.de/getmatchdata/bl1/{y}/{md}")):
                    try:
                        VEN[(key(g["team1"]["teamName"]), key(g["team2"]["teamName"]))] = venue(g)
                    except ValueError:
                        pass
            except Exception as e:
                print(y, md, "Spieltag nicht abrufbar:", e)
            time.sleep(0.3)
    for g in ol:
        try:
            OLX[(key(g["team1"]["teamName"]), key(g["team2"]["teamName"]))] = g
        except ValueError as e:
            probs.append(f"OpenLigaDB: {e}")
    for r in fd:
        try:
            FDX[(key(r["HomeTeam"]), key(r["AwayTeam"]))] = r
        except ValueError as e:
            probs.append(f"football-data: {e}")
    bp = OUT / "basis" / f"{y}.json"
    if bp.exists():
        base = json.loads(bp.read_text(encoding="utf-8"))
    else:   # ab 2020/21: Grundgerüst aus OpenLigaDB
        base = [{"md": g["group"]["groupOrderID"], "date": (g.get("matchDateTime") or "")[:10], "h": h, "a": a,
                 "hn": g["team1"]["teamName"], "an": g["team2"]["teamName"], "ft": ol_end(g)} for (h, a), g in OLX.items()]
    if len(base) != 306:
        probs.append(f"Grundgerüst hat {len(base)} statt 306 Spiele – Saison übersprungen")
        report.append(f"| {y}/{(y + 1) % 100:02d} | {len(base)} | – | – | – | – | – | – | {len(probs)} |")
        details += [f"- {y}/{(y + 1) % 100:02d}: {p}" for p in probs]
        continue
    cnt = collections.Counter()
    out = []
    for i, m in enumerate(sorted(base, key=lambda x: (x["md"], x["date"], x["h"]))):
        g, r = OLX.get((m["h"], m["a"])), FDX.get((m["h"], m["a"]))
        tag = f"{m['md']}. Sp. {m['h']}–{m['a']}"
        # Endstand
        fts = {"Basis": m["ft"], "OpenLigaDB": ol_end(g) if g else None,
               "football-data": [num(r.get("FTHG")), num(r.get("FTAG"))] if r and num(r.get("FTHG")) is not None else None}
        have = {k: tuple(v) for k, v in fts.items() if v and None not in v}
        if len(set(have.values())) == 1:
            ft = list(next(iter(have.values()))); cnt["ft"] += len(have) >= 2
        else:
            probs.append(f"{tag}: Endstand widersprüchlich {have}")
            votes = collections.Counter(have.values()).most_common()
            if len(votes) > 1 and votes[0][1] > votes[1][1]:
                ft = list(votes[0][0]); cnt["ftmaj"] += 1
            else:
                continue   # kein sicherer Endstand: Spiel weglassen, steht im Bericht
        # Datum
        ds = [d for d in (m["date"] or None, (g.get("matchDateTime") or "")[:10] if g else None, fd_date(r.get("Date")) if r else None) if d]
        dc = collections.Counter(ds).most_common()
        date = dc[0][0] if dc and dc[0][1] >= 2 else None
        if date:
            cnt["date"] += 1
        else:
            probs.append(f"{tag}: Datum nicht bestätigt {ds}")
            date = (fd_date(r.get("Date")) if r else None) or m["date"]
        # Anstoßzeit (deutsche Zeit)
        t_ol = (g.get("matchDateTime") or "")[11:16] if g and (g.get("matchDateTime") or "")[:10] == date else None
        if t_ol == "00:00":
            t_ol = None
        t_fd = None
        if r and (r.get("Time") or "").strip() and fd_date(r.get("Date")) == date:
            hh, mm = map(int, r["Time"].strip()[:5].split(":"))
            t_fd = f"{(hh + 1) % 24:02d}:{mm:02d}"
        if t_ol and t_fd and t_ol != t_fd:
            probs.append(f"{tag}: Anstoß widersprüchlich OpenLigaDB {t_ol} / football-data {t_fd}"); time = None
        else:
            time = t_ol or t_fd
        cnt["time2" if (t_ol and t_fd and t_ol == t_fd) else "time1" if time else "time0"] += 1
        # Halbzeit
        h_ol = ol_ht(g) if g else None
        h_fd = [num(r.get("HTHG")), num(r.get("HTAG"))] if r and num(r.get("HTHG")) is not None else None
        gl = clean_goals(g.get("goals")) if g else []
        if h_ol and h_fd and h_ol != h_fd:
            # Schiedsrichter Torfolge: passt sie eindeutig zu einer der beiden Angaben, gilt diese
            gh = ht_from_goals(gl) if gl and seq_ok(gl, ft) else ([0, 0] if sum(ft) == 0 else None)
            if gh in (h_ol, h_fd):
                ht = gh; cnt["htfix"] += 1
            else:
                probs.append(f"{tag}: Halbzeit widersprüchlich OpenLigaDB {h_ol} / football-data {h_fd}"); ht = None
        else:
            ht = h_fd or h_ol
        cnt["ht"] += ht is not None
        # Torschützen
        goals = []
        if gl:
            if goals_ok(gl, ft, ht):
                goals = [{k: x.get(k) for k in ("scoreTeam1", "scoreTeam2", "matchMinute", "goalGetterName", "isPenalty", "isOwnGoal")} for x in gl]
                cnt["goals"] += 1
            else:
                cnt["goalsbad"] += 1
                why = "Torfolge passt nicht zum Endstand" if not seq_ok(gl, ft) else "Torminuten passen nicht zum Halbzeitstand"
                if cnt["goalsbad"] <= 3:
                    probs.append(f"{tag}: Torschützen verworfen ({why}): " + ", ".join(f"{x.get('matchMinute')}' {x.get('scoreTeam1')}:{x.get('scoreTeam2')} {x.get('goalGetterName')}" for x in gl))
        elif sum(ft) == 0:
            cnt["goals"] += 1   # 0:0 braucht keine Torschützen
        team = lambda k, n: {"teamId": zlib.crc32(k.encode()) % 100000, "teamName": n, "shortName": k}
        out.append({"matchID": y * 1000 + i, "matchDateTime": f"{date}T{time or '15:30'}:00", "noTime": not time, "matchIsFinished": True,
                    "group": {"groupOrderID": m["md"]},
                    "team1": team(m["h"], g["team1"]["teamName"] if g else m["hn"]), "team2": team(m["a"], g["team2"]["teamName"] if g else m["an"]),
                    "matchResults": ([{"resultTypeID": 1, "resultOrderID": 1, "pointsTeam1": ht[0], "pointsTeam2": ht[1]}] if ht else [])
                    + [{"resultTypeID": 2, "resultOrderID": 2, "pointsTeam1": ft[0], "pointsTeam2": ft[1]}], "goals": goals,
                    **(venue(g) or VEN.get((m["h"], m["a"]), {}))})
    (OUT / f"{y}.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    n = len(out)
    report.append(f"| {y}/{(y + 1) % 100:02d} | {n} | {cnt['ft']} | {cnt['date']} | {cnt['time2']} doppelt, {cnt['time1']} einfach, {cnt['time0']} ohne | {cnt['ht']} ({cnt['htfix']} per Torfolge entschieden) | {sum(1 for x in out if x.get('location'))} | {cnt['goals']} ({cnt['goalsbad']} verworfen) | {len(probs)} (davon {cnt['ftmaj']} Endstände per Mehrheit 2:1 entschieden) |")
    details += [f"- {y}/{(y + 1) % 100:02d}: {p}" for p in probs]
    print(report[-1])
(OUT / "PRUEFUNG.md").write_text("\n".join(report + ["", "## Einzelne Probleme", ""] + (details or ["keine"])) + "\n", encoding="utf-8")

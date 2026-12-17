"""Baut index.html (die Auswertungsseite).

Nach einem Spieltag mit Achims neuer Excel:
    python build.py "14_14._Spieltag.xlsx"
  -> liest die Excel, speichert daten/aktuell.json (ohne E-Mail-Adressen) und baut index.html

Nur die Seite neu bauen (z. B. nach Änderungen an vorlage.html):
    python build.py

Die Excel selbst gehört NICHT ins Repository (darin stehen die E-Mail-Adressen aller Mitspieler)."""
import sys, json, pathlib, warnings
warnings.filterwarnings("ignore")
from season import ALIAS

SAISON = "2026/27"
# Familienwertung: Familie = Nachname des Managers (Spitznamen über ALIAS in season.py). Ausnahmen hier eintragen.
FAMILIE = {}

if __name__ == "__main__":
    here = pathlib.Path(__file__).parent
    cur_path = here / "daten" / "aktuell.json"
    if len(sys.argv) > 1:
        from season import read_season
        cur_path.parent.mkdir(exist_ok=True)
        cur_path.write_text(json.dumps(read_season(sys.argv[1], SAISON), ensure_ascii=False), encoding="utf-8")
    current = json.loads(cur_path.read_text(encoding="utf-8"))

    arch = here / "daten" / "archiv.json"
    archive = json.loads(arch.read_text(encoding="utf-8")) if arch.exists() else {"seasons": [], "ewige": {"cols": [], "people": []}}

    # Eigene Wappen im Ordner wappen/: Dateiname ohne Endung = Vereinsschlüssel (siehe README)
    wappen = {f.stem: f.name for f in sorted((here / "wappen").glob("*")) if f.suffix.lower() in (".svg", ".png", ".webp", ".jpg", ".jpeg")}
    # Eigenes Logo für die geteilten Bilder: Datei bild-logo.png (oder .jpg/.webp) im Hauptordner, sonst App-Symbol
    bildlogo = next((f.name for f in sorted(here.glob("bild-logo.*")) if f.suffix.lower() in (".png", ".webp", ".jpg", ".jpeg")), None)

    # Angezeigter Managername: Spitznamen durch den echten Namen ersetzen
    NAMEN = {"Hans Albers": "Dirk Probst", "Jackson Irvine": "Dirk Probst"}
    for season in [current] + archive["seasons"]:
        for t in season["teams"]:
            t["manager"] = NAMEN.get(t["manager"], t["manager"])

    # Saisons ohne Excel-Daten (nur Endpunkte in der ewigen Tabelle): als Platzhalter, damit man sie auswählen kann
    have = {s["saison"] for s in [current] + archive["seasons"]}
    for c in reversed(archive["ewige"]["cols"]):   # Spalten wie "00/01"
        y = 2000 + int(c[:2]) if int(c[:2]) < 90 else 1900 + int(c[:2])
        saison = f"{y}/{str(y + 1)[2:]}"
        if saison not in have:
            archive["seasons"].append({"saison": saison, "stub": True, "spieltag": 34, "budget": None, "teams": [], "players": []})

    # Winterwechsel aus Achims Bemerkungen den Spielerzeilen zuordnen
    from wechsel import annotate_season
    for season in [current] + archive["seasons"]:
        annotate_season(season)

    data = {"seasons": [current] + archive["seasons"], "ewige": archive["ewige"], "alias": {k: v for k, v in ALIAS.items() if k not in NAMEN}, "familie": FAMILIE, "wappen": wappen, "bildlogo": bildlogo,
            "gewinne": json.loads((here / "daten" / "gewinne.json").read_text(encoding="utf-8")) if (here / "daten" / "gewinne.json").exists() else {}}
    from icons import make_icons
    data["iconv"] = make_icons(here)   # eigenes App-Symbol aus app-icon.* (falls vorhanden)
    tpl = (here / "vorlage.html").read_text(encoding="utf-8")
    tpl = tpl.replace("__ICONV__", data["iconv"])
    import hashlib
    logov = hashlib.sha1((here / bildlogo).read_bytes()).hexdigest()[:8] if bildlogo else data["iconv"]
    data["logov"] = logov
    tpl = tpl.replace("__HLOGO__", (bildlogo or "icon-192.png") + "?v=" + logov)
    (here / "index.html").write_text(tpl.replace("__DATA__", json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")), encoding="utf-8")
    print(f"{current['saison']}: {current['spieltag']}. Spieltag, {len(current['teams'])} Teams · Archiv: {len(archive['seasons'])} Saisons -> index.html")

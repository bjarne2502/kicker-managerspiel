# Kicker-Managerspiel – Auswertung

Auswertungsseite für unser privates Kicker-Managerspiel (Spielleitung: Achim Boss).
Die Seite ist `index.html` und läuft über GitHub Pages.

## Automatisch aus der E-Mail (empfohlen)

`.github/workflows/aktualisieren.yml` schaut montags und dienstags stündlich, sonst einmal täglich, ins Postfach.
Kommt eine Mail von Achim mit einer neueren Spieltags-Excel, baut sie die Seite neu und lädt nur
`daten/aktuell.json` und `index.html` hoch. Die Excel selbst landet nie im Repository.

Einmalig unter Settings → Secrets and variables → Actions → „New repository secret“ anlegen:
`MAIL_HOST` (z. B. imap.gmx.net), `MAIL_USER`, `MAIL_PASSWORD` (App-Passwort), `MAIL_FROM` (Achims Adresse).
Testen: Actions → „Seite aus E-Mail aktualisieren“ → „Run workflow“.

## Von Hand nach einem Spieltag

Achims neue Excel-Datei lokal in diesen Ordner legen (sie wird durch `.gitignore` nicht hochgeladen) und ausführen:

```
pip install openpyxl
python build.py "14_14._Spieltag.xlsx"
```

Das aktualisiert `daten/aktuell.json` und `index.html`. Beides committen und pushen.

## Dateien

- `vorlage.html` – Aufbau und Aussehen der Seite, die Daten werden beim Bauen eingesetzt
- `build.py` – baut `index.html` aus `daten/aktuell.json` und `daten/archiv.json`
- `season.py` – liest Achims Excel, enthält `ALIAS` (Spitznamen → Name in der ewigen Tabelle)
- `archiv.py` – baut `daten/archiv.json` aus Achims alten Saisonordnern (`pip install xlrd`), nur nach Saisonende nötig
- `daten/` – ausgelesene Daten ohne E-Mail-Adressen
- `wechsel.py` – ordnet die Winterwechsel aus Achims Bemerkungen („Wechsel zur Winterpause: … für …“) den Spielerzeilen zu
- `sw.js` – sorgt dafür, dass die App sofort startet und ohne Netz die zuletzt geladene Fassung zeigt. Bei Änderungen an `sw.js` die Versionsnummer in `CACHE` hochzählen.

## Eigenes Logo in den geteilten Bildern

Spieltagsbericht und Elf des Spieltags zeigen oben rechts das App-Symbol. Für ein eigenes Logo eine Datei `bild-logo.png` (oder `.jpg` / `.webp`) in den Hauptordner des Repositorys legen. GitHub baut die Seite danach automatisch neu. Das Bild wird mit weißem Hintergrund eingesetzt, das Seitenverhältnis bleibt erhalten. Achtung: Alles im Repository ist öffentlich abrufbar.

## Eigenes App-Symbol

Ein quadratisches Bild (mindestens 512 × 512 px) als `app-icon.png` (oder `.jpg` / `.webp`) in den Hauptordner legen. GitHub erzeugt daraus automatisch alle Größen (`icons.py`) und baut die Seite neu.

## Bundesliga-Archiv

Abgeschlossene Saisons ab 2000/01 liegen geprüft in `daten/bl/<Jahr>.json`. Gebaut werden sie vom Workflow „Bundesliga-Archiv aufbauen“ (`scripts/bl_archiv.py`, von Hand oder jedes Jahr Anfang Juli) aus drei freien Quellen: OpenLigaDB, football-data.co.uk und footballcsv (Grundgerüst bis 2019/20 in `daten/bl/basis`). Gezeigt werden Spieltag, Datum, Anstoßzeit, Halbzeit, Endstand, Torschützen sowie Stadion und Zuschauer, und nur wenn sich die Quellen nicht widersprechen. Was nicht passt, steht in `daten/bl/PRUEFUNG.md`. Die laufende Saison kommt live von OpenLigaDB.

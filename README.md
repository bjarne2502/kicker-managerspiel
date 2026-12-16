# Kicker-Managerspiel – Auswertung

Auswertungsseite für unser privates Kicker-Managerspiel (Spielleitung: Achim Boss).
Die Seite ist `index.html` und läuft über GitHub Pages.

## Nach jedem Spieltag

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

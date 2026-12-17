"""Prüft ein E-Mail-Postfach auf Achims neue Spieltags-Excel und baut damit die Seite neu.

Läuft als GitHub Action (.github/workflows/aktualisieren.yml). Zugangsdaten kommen nur aus
GitHub-Secrets, nie aus dem Repository:
  MAIL_HOST      IMAP-Server, z. B. imap.gmx.net, imap.web.de, imap.gmail.com
  MAIL_USER      Login (E-Mail-Adresse) des Postfachs
  MAIL_PASSWORD  Passwort bzw. App-Passwort des Postfachs
  MAIL_FROM      Absenderadresse von Achim (optional)
  MAIL_FOLDER    Ordner im Postfach (optional, Standard: Posteingang)
Die Excel wird nur in einen temporären Ordner außerhalb des Repositorys gespeichert und nie committet.
Ungetestet, bitte gegenprüfen."""
import os, sys, json, imaplib, email, tempfile, subprocess, datetime, pathlib, warnings
from email.header import decode_header, make_header
warnings.filterwarnings("ignore")
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from season import read_season
from build import SAISON  # noqa: E402  (build.py läuft beim Import nicht, siehe __main__-Schutz)

def out(key, val):
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(f"{key}={val}\n")

current = json.loads((ROOT / "daten" / "aktuell.json").read_text(encoding="utf-8"))
have = current["spieltag"] if current.get("saison") == SAISON else 0

host, user, pw, sender = (os.environ.get(k, "").strip() for k in ("MAIL_HOST", "MAIL_USER", "MAIL_PASSWORD", "MAIL_FROM"))
# Nur ob etwas eingetragen ist, nie die Werte selbst
for k, v in (("MAIL_HOST", host), ("MAIL_USER", user), ("MAIL_PASSWORD", pw), ("MAIL_FROM", sender), ("MAIL_FOLDER", os.environ.get("MAIL_FOLDER", "").strip())):
    print(f"{k}: {'eingetragen' if v else 'leer'}")
if not (host and user and pw):   # Secrets noch nicht eingerichtet: still beenden statt Fehler
    print("Zugangsdaten fehlen (Secrets MAIL_HOST, MAIL_USER, MAIL_PASSWORD) – nichts zu tun.")
    out("updated", "false")
    sys.exit(0)
since = (datetime.date.today() - datetime.timedelta(days=21)).strftime("%d-%b-%Y")
imap = imaplib.IMAP4_SSL(host, 993)
imap.login(user, pw)
folder = os.environ.get("MAIL_FOLDER", "").strip() or "INBOX"   # optional: nur diesen Ordner lesen (z. B. per Filterregel befüllt)
typ, _ = imap.select(f'"{folder}"', readonly=True)   # nur lesen, nichts markieren oder löschen
if typ != "OK":
    print(f"Ordner „{folder}“ nicht gefunden. Vorhandene Ordner:")
    for line in imap.list()[1]:
        print("  ", line.decode(errors="replace"))
    sys.exit(1)
# MAIL_FROM ist optional: ohne Absender werden alle Mails der letzten 3 Wochen geprüft (nur Excel mit Spieltagsdaten zählt)
_, data = imap.search(None, "FROM", f'"{sender}"', "SINCE", since) if sender else imap.search(None, "SINCE", since)
ids = data[0].split()[::-1]                   # neueste zuerst
print(f"{len(ids)} Mail(s){f' von {sender}' if sender else ''} seit {since}, Seite steht auf Spieltag {have}")

tmp = pathlib.Path(os.environ.get("RUNNER_TEMP", tempfile.gettempdir())) / "achim"
tmp.mkdir(parents=True, exist_ok=True)
best = None
for mid in ids:
    _, msg_data = imap.fetch(mid, "(RFC822)")
    msg = email.message_from_bytes(msg_data[0][1])
    names = [str(make_header(decode_header(p.get_filename()))) for p in msg.walk() if p.get_filename()]
    print(f"- Mail vom {msg.get('Date', '?')[:16]}: Anhänge {names or 'keine'}")
    for part in msg.walk():
        name = part.get_filename()
        if not name:
            continue
        name = str(make_header(decode_header(name)))
        if not name.lower().endswith((".xlsx", ".xlsm")):
            print(f"  übersprungen: {name} (keine .xlsx-Datei)")
            continue
        path = tmp / f"{mid.decode()}_{pathlib.Path(name).name}"
        path.write_bytes(part.get_payload(decode=True))
        try:
            md = read_season(str(path), SAISON)["spieltag"]
        except Exception as e:  # z. B. Gewinnverteilung oder andere Excel
            print(f"  übersprungen: {name} ({e.__class__.__name__})")
            continue
        print(f"  gefunden: {name} -> {md}. Spieltag")
        if md and md > have and (best is None or md > best[0]):
            best = (md, path)
    if best:
        break
imap.logout()

if not best:
    print("Nichts Neues.")
    out("updated", "false")
    sys.exit(0)

subprocess.run([sys.executable, str(ROOT / "build.py"), str(best[1])], check=True, cwd=ROOT)
out("updated", "true")
out("spieltag", str(best[0]))

"""Erzeugt alle App-Symbole aus einem eigenen Bild app-icon.png (oder .jpg/.webp) im Hauptordner.
Wird von build.py aufgerufen. Gibt eine Versionskennung zurück, damit Browser das neue Symbol laden."""
import hashlib, json, pathlib

SIZES = {"icon-192.png": 192, "icon-512.png": 512, "apple-touch-icon.png": 180, "favicon-64.png": 64}


def make_icons(here: pathlib.Path):
    src = next((f for f in sorted(here.glob("app-icon.*")) if f.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")), None)
    files = [here / n for n in [*SIZES, "icon-maskable-512.png"]]
    if src:
        from PIL import Image
        im = Image.open(src).convert("RGBA")
        s = min(im.size)   # auf ein Quadrat aus der Mitte zuschneiden
        im = im.crop(((im.width - s) // 2, (im.height - s) // 2, (im.width + s) // 2, (im.height + s) // 2))
        bg = im.getpixel((2, 2))
        bg = bg[:3] if bg[3] > 200 else (14, 90, 54)   # Hintergrund: Farbe der Bildecke, bei Transparenz Rasengrün
        for name, px in SIZES.items():
            out = Image.new("RGB", (px, px), bg)
            r = im.resize((px, px), Image.LANCZOS); out.paste(r, (0, 0), r)
            out.save(here / name)
        # „maskable“: Android schneidet den Rand ab, daher Bild auf 80 % verkleinert in die Mitte
        corner = im.getpixel((2, 2))[3] > 200
        if corner:   # Bild füllt das ganze Quadrat: so übernehmen, Android schneidet nur den Rand ab
            out = Image.new("RGB", (512, 512), bg); r = im.resize((512, 512), Image.LANCZOS); out.paste(r, (0, 0), r)
        else:
            out = Image.new("RGB", (512, 512), bg); r = im.resize((410, 410), Image.LANCZOS); out.paste(r, (51, 51), r)
        out.save(here / "icon-maskable-512.png")
    h = hashlib.sha1(b"".join(f.read_bytes() for f in files if f.exists())).hexdigest()[:8]
    # Manifest mit Versionskennung, sonst behalten Handys das alte Symbol
    man = json.loads((here / "manifest.webmanifest").read_text(encoding="utf-8"))
    for ic in man.get("icons", []):
        ic["src"] = ic["src"].split("?")[0] + "?v=" + h
    (here / "manifest.webmanifest").write_text(json.dumps(man, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return h

"""Vereinsnamen aus allen Quellen (OpenLigaDB, football-data.co.uk, footballcsv) auf die Schlüssel der App abbilden."""
import unicodedata

TOKENS = [("1860", ["1860"]), ("Bayern", ["bayern"]), ("Dortmund", ["dortmund"]), ("HSV", ["hamburg"]), ("Bielefeld", ["bielefeld"]),
          ("Leverkusen", ["leverkusen"]), ("Mainz", ["mainz"]), ("Bochum", ["bochum"]), ("Gladbach", ["gladbach"]), ("Frankfurt", ["frankfurt"]),
          ("Cottbus", ["cottbus"]), ("Schalke", ["schalke"]), ("Hannover", ["hannover"]), ("Rostock", ["rostock"]), ("Hertha", ["hertha"]),
          ("Karlsruhe", ["karlsruh"]), ("Duisburg", ["duisburg"]), ("Freiburg", ["freiburg"]), ("Unterhaching", ["unterhaching"]),
          ("Hoffenheim", ["hoffenheim"]), ("Stuttgart", ["stuttgart"]), ("Wolfsburg", ["wolfsburg"]), ("Bremen", ["bremen", "werder"]),
          ("Kaiserslautern", ["kaiserslautern"]), ("Köln", ["koln", "koeln", "cologne"]), ("Nürnberg", ["nurnberg", "nuernberg"]),
          ("Aachen", ["aachen"]), ("Pauli", ["pauli"]), ("Augsburg", ["augsburg"]), ("Fürth", ["furth", "fuerth"]), ("Paderborn", ["paderborn"]),
          ("Darmstadt", ["darmstadt"]), ("Ingolstadt", ["ingolstadt"]), ("Leipzig", ["leipzig"]), ("Union", ["union"]),
          ("Heidenheim", ["heidenheim"]), ("Holstein", ["holstein", "kiel"]), ("Braunschweig", ["braunschweig"]),
          ("Düsseldorf", ["dusseldorf", "duesseldorf"]), ("Elversberg", ["elversberg"])]


def norm(s):
    return unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()


def key(name):
    n = norm(name)
    hits = [k for k, toks in TOKENS if any(t in n for t in toks)]
    if len(hits) != 1:
        raise ValueError(f"Verein nicht eindeutig zuzuordnen: {name!r} -> {hits}")
    return hits[0]

"""Winterwechsel aus Achims Bemerkungen lesen ("Wechsel zur Winterpause: Neu (Verein, 1,5 Mio €) für Alt (Verein) und ...")
und den Spielerzeilen des Teams zuordnen. Ergebnis je Team: t["wechsel"] = [{"rein": Index, "raus": Index}, ...]
(Index in t["players"]); [] = keine Wechsel; fehlt der Schlüssel, steht (noch) nichts in den Bemerkungen."""
import re, unicodedata, difflib

PAAR = re.compile(r"\s*(?:(?:und|&)\s+)*(.+?)\s*\(([^()]*)\)\s*für\s+(.+?)(?:\s*\(([^()]*)\))?\s*(?=(?:\bund|&)\s|$)")


def norm(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return " ".join(sorted(re.findall(r"[a-z]+", s)))


def best(name, cands):
    """Index des ähnlichsten Spielers (Namensteile sortiert, damit 'S. Sané' = 'Sané, S.')."""
    n = norm(name)
    sc = [(difflib.SequenceMatcher(None, n, norm(p["name"])).ratio(), i) for i, p in cands]
    for i, p in cands:   # Nachname allein ("Götze" -> "Götze, M.")
        if n and n in norm(p["name"]).split() + [norm(p["name"])]:
            sc.append((0.95, i))
    sc.sort(reverse=True)
    return sc[0][1] if sc and sc[0][0] >= 0.72 else None


def annotate(team):
    notes = team.get("notes") or []
    if any(re.search(r"kein(e)? Wechsel", n) for n in notes):
        team["wechsel"] = []
        return
    note = " und ".join(n.split(":", 1)[1] for n in notes if "Winterpause" in n and "für" in n and ":" in n)
    if not note:
        return
    P = team["players"]
    used = set()
    res = []
    for m in PAAR.finditer(note):
        free = [(i, p) for i, p in enumerate(P) if i not in used]
        rein = best(m.group(1), [x for x in free if not x[1].get("out")]) 
        if rein is None:   # Achim hat dem Neuzugang versehentlich keine Nummer gegeben
            rein = best(m.group(1), free)
        if rein is None:
            continue
        outs = [x for x in free if x[1].get("out") and x[0] != rein]
        raus = best(m.group(3), outs)
        if raus is None and len(outs) == 1:   # Name in der Bemerkung passt nicht zur Excel: die Excel zählt
            raus = outs[0][0]
        if raus is None:
            continue
        P[rein]["out"] = False
        res.append({"rein": rein, "raus": raus})
        used |= {rein, raus}
    team["wechsel"] = res


def annotate_season(season):
    """Wechsel je Team eintragen und season["wechselAb"] = erster Spieltag (Index) mit den Neuzugängen."""
    first = []
    for t in season["teams"]:
        annotate(t)
        for w in t.get("wechsel") or []:
            p = t["players"][w["rein"]]
            act = [m for m, (o, x) in enumerate(zip(p["on"], p["pts"])) if o or x]
            if act:
                first.append(act[0])
    if first:
        season["wechselAb"] = min(first)

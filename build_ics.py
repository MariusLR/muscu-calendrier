#!/usr/bin/env python3
"""Génère muscu.ics à partir de suivi.json (export de l'onglet « Suivi séances »).

suivi.json : liste de lignes [sem, date "AAAA-MM-JJ", séance, exercice, charge, s1, s2, s3, s4, notes]
Aucune dépendance externe (stdlib uniquement).
"""
import json, re, datetime, pathlib

ROOT = pathlib.Path(__file__).parent

# Séries et repos par exercice (onglet « Programme »). Clé = nom sans la fourchette.
PROGRAMME = {
    "Développé incliné haltères": (3, "2-3 min"),
    "Tirage vertical prise neutre": (3, "2 min"),
    "Rowing poitrine appuyée": (3, "2 min"),
    "Développé couché machine": (2, "2 min"),
    "Élévations latérales poulie": (3, "1 min 30"),
    "Curl incliné haltères": (2, "1 min 30"),
    "Extension triceps corde": (2, "1 min 30"),
    "Squat Smith / hack squat": (3, "3 min"),
    "Soulevé de terre roumain haltères": (3, "2-3 min"),
    "Leg curl assis": (3, "1 min 30"),
    "Fentes bulgares": (2, "2 min"),
    "Mollets debout": (3, "1 min 30"),
    "Crunch poulie": (3, "1 min"),
    "Shrugs haltères": (2, "1 min 30"),
    "Développé épaules machine": (3, "2-3 min"),
    "Tirage vertical unilatéral": (3, "1 min 30"),
    "Rowing assis poulie": (3, "2 min"),
    "Écarté pecs poulie / pec deck": (3, "1 min 30"),
    "Oiseau machine": (3, "1 min 30"),
    "Élévations latérales haltères": (3, "1 min"),
    "Curl marteau": (2, "1 min 30"),
    "Extension triceps unilatérale": (2, "1 min 30"),
    "Presse à cuisses": (3, "2-3 min"),
    "Hyperextensions 45°": (3, "1 min 30"),
    "Leg extension": (3, "1 min 30"),
    "Leg curl allongé": (3, "1 min 30"),
    "Mollets assis": (3, "1 min"),
    "Relevés de genoux": (3, "1 min"),
    "Curl inversé poulie": (2, "1 min"),
}
# Semaines 5 à 8 : +1 série sur les priorités esthétiques (onglet « Planning 10 sem. »)
PLUS_UN = {"Développé incliné haltères", "Élévations latérales poulie",
           "Élévations latérales haltères", "Écarté pecs poulie / pec deck"}
TITRES = {"Haut A": "Haut A (pecs, dos, épaules, bras)", "Bas A": "Bas A (jambes, fessiers)",
          "Haut B": "Haut B (épaules, dos, pecs, bras)", "Bas B": "Bas B (jambes, avant-bras)"}


def series(nom, sem):
    base = PROGRAMME.get(nom, (None, None))[0]
    if base is None:
        return None
    if sem == 1:
        return max(2, base - 1)
    if sem == 9:
        return max(1, (base + 1) // 2)
    if 5 <= sem <= 8 and nom in PLUS_UN:
        return base + 1
    return base


def fmt(v):
    if v is None or v == "":
        return None
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).replace(".", ",") if isinstance(v, float) else str(v)


def esc(t):
    return t.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def fold(line):
    out, cur = [], b""
    for ch in line:
        b = ch.encode("utf-8")
        if len(cur) + len(b) > (75 if not out else 74):
            out.append(cur.decode("utf-8"))
            cur = b""
        cur += b
    out.append(cur.decode("utf-8"))
    return "\r\n ".join(out)


def main():
    rows = json.loads((ROOT / "suivi.json").read_text(encoding="utf-8"))
    seances = {}
    for r in rows:
        r = (list(r) + [None] * 10)[:10]
        sem, date, seance, exo = r[0], r[1], r[2], r[3]
        if not date or not seance or not exo:
            continue
        seances.setdefault((date, seance), {"sem": int(sem or 0), "exos": []})["exos"].append(r)

    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//King//Muscu//FR", "CALSCALE:GREGORIAN",
             "METHOD:PUBLISH", "X-WR-CALNAME:Muscu", "X-WR-TIMEZONE:Europe/Paris",
             "REFRESH-INTERVAL;VALUE=DURATION:PT1H", "X-PUBLISHED-TTL:PT1H"]
    for (date, seance), s in sorted(seances.items()):
        d = datetime.date.fromisoformat(date)
        fait = any(any(fmt(x) for x in e[5:9]) for e in s["exos"])
        passe = d < datetime.date.today()
        desc = [f"Semaine {s['sem']}"]
        if passe and not fait:
            desc.append("Séance non faite.")
        desc.append("")
        for i, e in enumerate(s["exos"], 1):
            nom_complet = e[3]
            m = re.match(r"^(.*?)\s*\(([^)]*)\)\s*$", nom_complet)
            nom, fourchette = (m.group(1), m.group(2)) if m else (nom_complet, "?")
            n = series(nom, s["sem"])
            repos = PROGRAMME.get(nom, (None, None))[1]
            charge = fmt(e[4])
            reps = [fmt(x) for x in e[5:9] if fmt(x)]
            ligne = f"{i}. {nom} : {n or '?'} × {fourchette} reps"
            ligne += f" · {charge} kg" if charge else " · charge à trouver"
            if repos:
                ligne += f" · repos {repos}"
            desc.append(ligne)
            if reps:
                desc.append("   Fait : " + " / ".join(reps))
            note = fmt(e[9])
            if note:
                desc.append("   → " + note)
        titre = ("✅ " if fait else "") + "Muscu · " + TITRES.get(seance, seance)
        uid = f"{date}-{seance.replace(' ', '')}@muscu-calendrier"
        lines += ["BEGIN:VEVENT", f"UID:{uid}", f"DTSTAMP:{now}", f"LAST-MODIFIED:{now}",
                  f"DTSTART;VALUE=DATE:{d.strftime('%Y%m%d')}",
                  f"DTEND;VALUE=DATE:{(d + datetime.timedelta(days=1)).strftime('%Y%m%d')}",
                  fold("SUMMARY:" + esc(titre)), fold("DESCRIPTION:" + esc("\n".join(desc))),
                  "TRANSP:TRANSPARENT", "END:VEVENT"]
    lines.append("END:VCALENDAR")
    (ROOT / "muscu.ics").write_text("\r\n".join(lines) + "\r\n", encoding="utf-8", newline="")


if __name__ == "__main__":
    main()

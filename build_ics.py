#!/usr/bin/env python3
"""Génère muscu.ics à partir de suivi.json (export de l'onglet « Suivi séances »).

suivi.json : liste de lignes [sem, date "AAAA-MM-JJ", séance, exercice, charge, s1, s2, s3, s4, notes]
Aucune dépendance externe (stdlib uniquement).
"""
import json, re, math, datetime, pathlib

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


# Lieu : Basic-Fit Puilboreau (La Rochelle)
LAT, LON = 46.185, -1.115
TRAJET_MIN = 40  # trajet jusqu'au Basic-Fit (séances de muscu seulement)
DEBUT_PROGRAMME = datetime.date(2026, 11, 30)  # lundi de la semaine 1

# Footing (onglet « Planning 10 sem. ») : minutes de course par semaine
FOOTING = {1: (20, "20 min en alternant 2 min de course / 1 min de marche"),
           2: (25, "25 min à allure facile"), 3: (30, "25-30 min à allure facile"),
           4: (30, "30 min à allure facile"), 5: (30, "30 min à allure facile"),
           6: (30, "30 min à allure facile"), 7: (35, "30-35 min à allure facile"),
           8: (30, "30 min à allure facile"), 9: (25, "20-30 min à allure facile (semaine de décharge)"),
           10: (30, "30 min à allure facile")}
TROIS_FOOTINGS = {5, 6, 7, 10}


def lever_soleil_utc(d):
    """Heure de lever du soleil (UTC) à LAT/LON, algorithme NOAA simplifié (précision ~1-2 min)."""
    n = d.timetuple().tm_yday
    g = 2 * math.pi / 365 * (n - 1)
    eqt = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g)
                    - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g))
    decl = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g)
            + 0.000907 * math.sin(2 * g) - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
    lat = math.radians(LAT)
    ha = math.degrees(math.acos(math.cos(math.radians(90.833)) / (math.cos(lat) * math.cos(decl))
                                - math.tan(lat) * math.tan(decl)))
    minutes = 720 - 4 * (LON + ha) - eqt
    return datetime.datetime.combine(d, datetime.time(0), datetime.timezone.utc) + datetime.timedelta(minutes=minutes)


def debut_seance(d):
    """1 h après le lever du soleil, arrondi au quart d'heure supérieur."""
    t = lever_soleil_utc(d) + datetime.timedelta(hours=1)
    reste = (15 - t.minute % 15) % 15
    return (t + datetime.timedelta(minutes=reste)).replace(second=0, microsecond=0)


def minutes_repos(txt):
    if not txt:
        return 1.5
    nums = [float(x) for x in re.findall(r"\d+", txt)]
    if "-" in txt and len(nums) >= 2:
        return (nums[0] + nums[1]) / 2
    if len(nums) >= 2:
        return nums[0] + nums[1] / 60
    return nums[0]


def duree_muscu(exos, sem):
    """Échauffement 10 min + pour chaque exo : séries × 45 s + repos entre séries + 2 min de changement."""
    total = 10.0
    for e in exos:
        nom = re.sub(r"\s*\([^)]*\)\s*$", "", e[3])
        n = series(nom, sem) or 3
        unilat = "unilatéral" in nom or "Fentes" in nom
        total += n * 0.75 * (2 if unilat else 1) + (n - 1) * minutes_repos(PROGRAMME.get(nom, (0, None))[1]) + 2
    return int(math.ceil(total / 5) * 5)


def vevent(uid, debut, duree_min, titre, desc, now, trajet_min=0, alerte_avant_min=0):
    """trajet_min : temps de trajet affiché par Calendrier iOS (propriété Apple).
    alerte_avant_min : notification X minutes avant le début (0 = au début)."""
    fin = debut + datetime.timedelta(minutes=duree_min)
    z = "%Y%m%dT%H%M%SZ"
    ev = ["BEGIN:VEVENT", f"UID:{uid}", f"DTSTAMP:{now}", f"LAST-MODIFIED:{now}",
          f"DTSTART:{debut.strftime(z)}", f"DTEND:{fin.strftime(z)}",
          fold("SUMMARY:" + esc(titre)), fold("DESCRIPTION:" + esc("\n".join(desc)))]
    if trajet_min:
        ev.append(f"X-APPLE-TRAVEL-DURATION;VALUE=DURATION:PT{trajet_min}M")
    ev += ["BEGIN:VALARM", "ACTION:DISPLAY",
           fold("DESCRIPTION:" + esc(("C'est l'heure de partir : " if alerte_avant_min else "C'est parti : ") + titre)),
           f"TRIGGER:-PT{alerte_avant_min}M" if alerte_avant_min else "TRIGGER:PT0M",
           "END:VALARM", "END:VEVENT"]
    return ev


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
    today = datetime.date.today()
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//King//Muscu//FR", "CALSCALE:GREGORIAN",
             "METHOD:PUBLISH", "X-WR-CALNAME:Muscu", "X-WR-TIMEZONE:Europe/Paris",
             "REFRESH-INTERVAL;VALUE=DURATION:PT1H", "X-PUBLISHED-TTL:PT1H"]

    # Séances de musculation
    for (date, seance), s in sorted(seances.items()):
        d = datetime.date.fromisoformat(date)
        fait = any(any(fmt(x) for x in e[5:9]) for e in s["exos"])
        duree = duree_muscu(s["exos"], s["sem"])
        desc = [f"Semaine {s['sem']} · durée estimée {duree} min (échauffement compris)"]
        if d < today and not fait:
            desc.append("Séance non faite.")
        desc.append("")
        for i, e in enumerate(s["exos"], 1):
            m = re.match(r"^(.*?)\s*\(([^)]*)\)\s*$", e[3])
            nom, fourchette = (m.group(1), m.group(2)) if m else (e[3], "?")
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
        titre = ("✅ " if fait else "❌ " if d < today else "") + "Muscu · " + TITRES.get(seance, seance)
        uid = f"{date}-{seance.replace(' ', '')}@muscu-calendrier"
        lines += vevent(uid, debut_seance(d), duree, titre, desc, now, trajet_min=TRAJET_MIN, alerte_avant_min=TRAJET_MIN)

    # Footings : onglet « Footing » (footing.json) ; à défaut, planning par défaut mardi/samedi
    fichier = ROOT / "footing.json"
    footings = []
    if fichier.exists():
        for r in json.loads(fichier.read_text(encoding="utf-8")):
            r = (list(r) + [None] * 7)[:7]
            if r[1] and r[2] not in (None, ""):
                footings.append(r)
    else:
        dern_sem = max((s["sem"] for s in seances.values()), default=0)
        for sem in range(1, dern_sem + 1):
            if sem not in FOOTING:
                continue
            lundi = DEBUT_PROGRAMME + datetime.timedelta(days=7 * (sem - 1))
            jours = [(1, None), (5, "Ou repos si fatigué")] + ([(2, "3e footing, optionnel")] if sem in TROIS_FOOTINGS else [])
            for dec, note in jours:
                footings.append([sem, (lundi + datetime.timedelta(days=dec)).isoformat(), FOOTING[sem][0], None, None, None, note])
    for sem, date, prevu, fait, dist, ressenti, note in footings:
        d = datetime.date.fromisoformat(date)
        prevu_n = float(re.findall(r"\d+(?:[.,]\d+)?", str(prevu))[0].replace(",", ".")) if re.findall(r"\d+", str(prevu)) else 30
        fait_txt = fmt(fait)
        desc = [f"Semaine {fmt(sem) or '?'}", "", f"Course prévue : {fmt(prevu)} min à allure facile (tu dois pouvoir parler en courant).",
                "5 min de marche rapide avant, 5 min de marche + étirements légers après.",
                "Ajoute ~150-250 kcal à ta journée."]
        if fmt(note):
            desc.append("→ " + fmt(note))
        if fait_txt:
            bilan = f"Fait : {fait_txt} min"
            if fmt(dist):
                bilan += f" · {fmt(dist)} km"
            if fmt(ressenti):
                bilan += f" · ressenti : {fmt(ressenti)}"
            desc.insert(1, bilan)
        elif d < today:
            desc.insert(1, "Footing non fait.")
        try:
            duree_course = float(str(fait).replace(",", ".")) if fait_txt else prevu_n
        except ValueError:
            duree_course = prevu_n
        titre = ("✅ " if fait_txt else "❌ " if d < today else "") + f"Footing · {fmt(prevu)} min"
        uid = f"{d.isoformat()}-Footing@muscu-calendrier"
        lines += vevent(uid, debut_seance(d), int(duree_course) + 10, titre, desc, now)

    lines.append("END:VCALENDAR")
    (ROOT / "muscu.ics").write_text("\r\n".join(lines) + "\r\n", encoding="utf-8", newline="")


if __name__ == "__main__":
    main()

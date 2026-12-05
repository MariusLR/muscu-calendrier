# muscu-calendrier

Calendrier de musculation de King, auquel l'iPhone est abonné.

- `muscu.ics` : le calendrier (abonnement : `webcal://raw.githubusercontent.com/MariusLR/muscu-calendrier/main/muscu.ics`)
- `suivi.json` : export de l'onglet « Suivi séances » du tableau de suivi
- `footing.json` : export de l'onglet « Footing » ([sem, date, prévu, fait, distance, ressenti, notes])
- `build_ics.py` : génère `muscu.ics` à partir de `suivi.json` (`python3 build_ics.py`)

Mis à jour automatiquement après chaque séance.

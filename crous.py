"""Alerte logements CROUS à Metz. Aucune librairie à installer."""
import json
import os
import re
import urllib.parse
import urllib.request

TOPIC = os.environ.get("NTFY_TOPIC", "")  # secret GitHub
# Colle ici le lien de ta recherche (ville + numéro de campagne)
LIEN = "https://trouverunlogement.lescrous.fr/tools/48/search?bounds=-0.6386987_44.9161806_-0.5336838_44.8107826&locationName=Bordeaux"
FICHIER = "vus.json"

SITE = "https://trouverunlogement.lescrous.fr"

adresse_lien = urllib.parse.urlparse(LIEN)
TOOL_ID = int(re.search(r"/tools/(\d+)/", adresse_lien.path).group(1))
VILLE = urllib.parse.parse_qs(adresse_lien.query)["locationName"][0].split("(")[0]


OUEST, NORD, EST, SUD = map(float, urllib.parse.parse_qs(adresse_lien.query)["bounds"][0].split("_"))


def dans_la_zone(logement):
    point = logement.get("residence", {}).get("location") or {}
    if "lat" not in point or "lon" not in point:
        return True  # pas de coordonnées : on se fie au filtre du site
    return SUD <= float(point["lat"]) <= NORD and OUEST <= float(point["lon"]) <= EST


def chercher():
    """Retourne {id: logement} pour tous les logements situés dans la zone de la carte."""
    trouves = {}
    total = 0
    for page in range(1, 31):
        corps = {
            "idTool": TOOL_ID, "need_aggregation": True, "page": page,
            "pageSize": 100, "sector": None, "occupationModes": ["alone"],
            "location": [{"lon": OUEST, "lat": NORD}, {"lon": EST, "lat": SUD}], "residence": None, "precision": None,
            "equipment": None, "price": {"max": 1000000},
            "area": {"min": 0}, "adaptedPmr": False,
        }
        requete = urllib.request.Request(
            f"{SITE}/api/fr/search/{TOOL_ID}",
            data=json.dumps(corps).encode(),
            headers={"Content-Type": "application/json", "Accept": "application/json"},
        )
        with urllib.request.urlopen(requete, timeout=20) as reponse:
            articles = json.load(reponse)["results"]["items"]
        total += len(articles)
        for a in articles:
            if dans_la_zone(a):
                trouves[a["id"]] = a
        if len(articles) < 100:
            break
    print(f"{total} logement(s) reçus du site, avant contrôle de la zone")
    return trouves


def notifier(message, lien=SITE):
    requete = urllib.request.Request(
        f"https://ntfy.sh/{TOPIC}",
        data=message.encode("utf-8"),
        headers={"Title": "Logement CROUS", "Priority": "urgent", "Click": lien},
    )
    urllib.request.urlopen(requete, timeout=20).close()


def main():
    if not TOPIC:
        raise SystemExit("Le secret NTFY_TOPIC est absent.")
    if os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch":
        notifier("Test : la surveillance fonctionne")

    try:
        with open(FICHIER) as f:
            deja_vus = set(json.load(f))
    except FileNotFoundError:
        deja_vus = set()

    logements = chercher()
    for ident, a in logements.items():
        if ident not in deja_vus:
            residence = a.get("residence", {})
            notifier(
                f"{residence.get('label', '?')} - {a.get('label', '?')}\n"
                f"{residence.get('address', '')}",
                f"{SITE}/tools/{TOOL_ID}/accommodations/{ident}",
            )

    with open(FICHIER, "w") as f:
        json.dump(sorted(logements), f)
    print(f"{len(logements)} logement(s) à {VILLE}")


if __name__ == "__main__":
    main()

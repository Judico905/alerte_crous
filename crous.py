"""Alerte logements CROUS à Metz. Aucune librairie à installer."""
import json
import os
import re
import urllib.request

TOPIC = os.environ.get("NTFY_TOPIC", "")  # secret GitHub
TOOL_ID = 48  # le nombre dans l'adresse du site : /tools/47/search
FICHIER = "vus.json"

SITE = "https://trouverunlogement.lescrous.fr"


def chercher():
    """Retourne {id: logement} pour tous les logements situés à Metz."""
    trouves = {}
    for page in range(1, 31):
        corps = {
            "idTool": TOOL_ID, "need_aggregation": True, "page": page,
            "pageSize": 100, "sector": None, "occupationModes": ["alone"],
            "location": None, "residence": None, "precision": None,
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
        for a in articles:
            adresse = a.get("residence", {}).get("address", "")
            if re.search(r"\b57\d{3}\s+METZ", adresse, re.IGNORECASE):
                trouves[a["id"]] = a
        if len(articles) < 100:
            break
    return trouves


def notifier(message, lien=SITE):
    requete = urllib.request.Request(
        f"https://ntfy.sh/{TOPIC}",
        data=message.encode("utf-8"),
        headers={"Title": "Logement CROUS Metz", "Priority": "urgent", "Click": lien},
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
    print(f"{len(logements)} logement(s) à Metz")


if __name__ == "__main__":
    main()

"""Prépare le contenu du dépôt GitHub public (README avec avancement, historique des pourcentages, guide pour aider,
liste des voix, code source du setup) dans le dossier depot\\ (clone git). N'envoie rien : publier.py fait le push.
python depot.py"""
import json, os, shutil, subprocess, sys
import moteur

ICI = os.path.dirname(os.path.abspath(__file__))
DEPOT_LOCAL = os.path.join(ICI, "depot")
HISTO = os.path.join(ICI, "historique-versions.json")  # une ligne par version publiée (ne pas supprimer)
SOURCES = ["moteur.py", "setup_vf.py", "construire_manifeste.py", "construire.py", "composer_musique.py",
           "test_copie.py", "publier.py", "depot.py", "version.txt", "icone.ico"]
DOCS = {"setup.png": os.path.join(ICI, "..", "presentation", "setup.png"),  # image et vidéo montrées sur la page
        "presentation.mp4": os.path.join(ICI, "..", "presentation", "Doublage-FR-presentation.mp4")}  # musique originale, pas MKW
COUT = os.path.join(ICI, "cout.txt")  # ce que le doublage a coûté, écrit par The king 3 (texte libre)

# personnages principaux -> voix ElevenLabs (bibliothèque, jamais de clonage de vraies personnes)
PERSONNAGES = [
    ("Jason", "Jason A3 retouche 1", "KPYhy0CCAtxdsldx4nG3", "voix créée par The king 3"),
    ("Lucia", "Anna P - Podcast", "cuo3D4C6LVenyV7b2Kpd", ""),
    ("Brian", "Paul K - French Ad & Trailer", "ecxPjiGTvAfpGEams6ec", ""),
    ("Donnie", "Callum - Husky Trickster", "N2lVS1w4EtoT3dr4eOWO", ""),
    ("Cal", "Leon", "5hs4q0PzlPQREPpq7uQ9", ""),
    ("Lori", "Charlotte - Premium French, Comedy", "1TLYDjqJQ2RtnaajKcoY", ""),
    ("Stefanie Gates", "Stefanie Gates FR (créée)", "ZRd1wxw2S4pDnYRmnuuV", "voix créée par The king 3, 2 demi-tons plus grave"),
    ("Mattia", "Liam", "TX3LPaxmHKxFdv7VOQHJ", ""),
    ("Kat", "Laura", "FGY2WhTYpPnrIDTdsKH5", ""),
    ("Andy", "Philippine - Animation Creator", "Yx2a8qp2EqI9c5i8MzBo", ""),
    ("Rhonda", "Melanie - Storyteller", "GoEy5CmodqJy0T9AxjLk", ""),
]


def pct(f, t):
    return round(100 * f / t) if t else 0


def noter_version(m, tag):
    """Ajoute (une fois) la version à l'historique des pourcentages."""
    h = json.load(open(HISTO, encoding="utf-8")) if os.path.isfile(HISTO) else []
    if any(x["tag"] == tag for x in h):
        return h
    cv = m["couverture"]
    principales = [x for x in cv if x["total"] and "opt" not in x["titre"] and "ensemble" not in x["titre"]]
    h.append({"tag": tag, "date": m["date"],
              "histoire": pct(sum(x["faites"] for x in principales), sum(x["total"] for x in principales)),
              "total": pct(sum(x["faites"] for x in cv), sum(x["total"] for x in cv)),
              "voix": sum(len(a["entrees"]) for a in m["archives"].values())})
    json.dump(h, open(HISTO, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return h


def readme(m, h):
    phrase, _ = moteur.resume_couverture(m)
    L = ["# Doublage français de GTA VI — The king 3 - Congolais RDC", "",
         "> ⚠️ **Projet EN COURS : tout le jeu n'est pas encore doublé en français.** Chaque nouvelle version ajoute des voix.",
         "> Le setup le dit lui-même et montre, mission par mission, ce qui est fait et ce qui reste.", "",
         f"**Où on en est (version du {m['date']}) :** {phrase}", "",
         "![Le setup](docs/setup.png)", "",
         "🎬 **[Regarder la présentation (vidéo, voix de Lucia)](docs/presentation.mp4)**", "",
         "## Installer", "",
         "1. Télécharge `Setup-Doublage-FR-GTA-VI.exe` dans la [dernière version](../../releases/latest).",
         "2. Ferme le jeu, lance le setup : il trouve le jeu tout seul (sinon « Parcourir »).",
         "3. « Installer les voix FR ». Tes fichiers d'origine sont gardés : « Retour arrière » remet l'anglais.", "",
         "Déjà installé ? Clique sur **« Mise à jour »** : seules les **nouvelles** voix sont ajoutées, "
         "celles déjà en français ne sont pas touchées.", "",
         "Le setup ne contient **aucun fichier de Rockstar Games** : seulement nos voix françaises.",
         "Windows peut afficher « Éditeur inconnu » : le setup est signé « The king 3 - Congolais RDC » avec un certificat gratuit, "
         "pas un certificat payant reconnu par Windows.", "",
         "## Avancement mission par mission", "",
         "| Partie | Mission | Voix en français | Reste |", "|---|---|---|---|"]
    for x in m["couverture"]:
        if x["total"]:
            q = pct(x["faites"], x["total"])
            etat = "✅" if q >= 95 else "🟡" if q > 0 else "⬜"
            L.append(f"| {x['partie']} | {x['titre']} | {etat} {q} % ({x['faites']}/{x['total']}) | {100 - q} % |")
    L += ["", "## Évolution du projet (chaque version)", "",
          "| Version | Date | Histoire principale | Tout le jeu (chap. 1-2) | Voix dans le setup |", "|---|---|---|---|---|"]
    for x in reversed(h):
        L.append(f"| {x['tag']} | {x['date']} | {x['histoire']} % | {x['total']} % | {x['voix']} |")
    L += ["", "## Ce que le doublage a coûté", ""]
    L += [open(COUT, encoding="utf-8").read().strip()] if os.path.isfile(COUT) else ["(à compléter)"]
    L += ["", "## Aider le projet", "",
          "Tout le monde peut aider : écouter et signaler, proposer des textes, générer des voix. "
          "Voir **[CONTRIBUER.md](CONTRIBUER.md)** et la liste des voix **[VOIX.md](VOIX.md)**.", "",
          "## Code source", "",
          "Le code du setup est dans [`setup/`](setup/) (Python : `moteur.py` = vérifie / installe / retour arrière, "
          "`setup_vf.py` = fenêtre, `composer_musique.py` = musique originale).", ""]
    return "\n".join(L)


CONTRIBUER = """# Aider le doublage français de GTA VI

Merci ! Le projet n'est pas fini : il reste beaucoup de voix en anglais (voir le tableau du [README](README.md)).

## 1. Écouter et signaler (le plus simple)
Joue avec le doublage et ouvre une **[Issue](../../issues/new)** pour chaque souci :
- la mission et le moment (ex. « 17 Permission de sortie, quand Jason parle au garde ») ;
- ce qui ne va pas : voix encore en anglais, mauvais ton, voix trop basse / « sous l'eau », mot mal prononcé, réplique coupée.

## 2. Proposer des textes français
Pour une réplique encore anglaise : propose la phrase française dans une Issue.
Règle : elle doit **durer comme l'anglais** (mots courts, synonymes) et garder **le ton et l'émotion de l'anglais**.

## 3. Générer des voix (ElevenLabs)
- On garde **les mêmes voix** pour chaque personnage : voir [VOIX.md](VOIX.md) (voix de la bibliothèque ElevenLabs).
- Jason et Stefanie sont des voix **créées par The king 3** : pour eux, envoie le texte, The king 3 génère.
- **Jamais de clonage de la voix d'une vraie personne.**
- Envoie tes mp3 (nommés comme la réplique) dans une Issue ou une Pull Request ; The king 3 les écoute, les règle
  (volume, aigus, durée) et les intègre au jeu, puis publie une nouvelle version.

## Règles du dépôt
- **Aucun fichier de Rockstar Games** (ni son d'origine, ni archive du jeu) : seulement nos voix et notre code.
- Respect, et on écoute avant de juger : c'est l'oreille qui décide.
"""


def voix_md():
    L = ["# Voix utilisées (ElevenLabs)", "",
         "Pour que le doublage reste cohérent, chaque personnage garde **toujours la même voix**.", "",
         "| Personnage | Voix ElevenLabs | Identifiant | Note |", "|---|---|---|---|"]
    L += [f"| {p} | {v} | `{i}` | {n} |" for p, v, i, n in PERSONNAGES]
    L += ["", "Modèle : `eleven_v4_turbo` (joue les balises d'émotion `[angry]`, `[calm]`…). "
          "Les figurants utilisent d'autres voix françaises de la bibliothèque.", ""]
    return "\n".join(L)


def preparer(m, tag):
    if not os.path.isdir(os.path.join(DEPOT_LOCAL, ".git")):
        subprocess.run(["gh", "repo", "clone", moteur.DEPOT, DEPOT_LOCAL], check=True)
    subprocess.run(["git", "-C", DEPOT_LOCAL, "pull", "--ff-only"], check=True)
    h = noter_version(m, tag)
    os.makedirs(os.path.join(DEPOT_LOCAL, "setup"), exist_ok=True)
    os.makedirs(os.path.join(DEPOT_LOCAL, "docs"), exist_ok=True)
    for nom, src in DOCS.items():
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(DEPOT_LOCAL, "docs", nom))
    for f in SOURCES:
        shutil.copy2(os.path.join(ICI, f), os.path.join(DEPOT_LOCAL, "setup", f))
    for nom, texte in (("README.md", readme(m, h)), ("CONTRIBUER.md", CONTRIBUER), ("VOIX.md", voix_md())):
        open(os.path.join(DEPOT_LOCAL, nom), "w", encoding="utf-8").write(texte)
    open(os.path.join(DEPOT_LOCAL, ".gitignore"), "w").write("build/\ndist/\n__pycache__/\n*.zst\n*.wav\n")


def recompter(m, tag):
    """Pourcentages refaits avec le calcul actuel (rires/« hmm » restés anglais = faits), pour la MÊME version publiée :
    refusé si le jeu a changé depuis le paquet (il compterait des voix que le paquet n'a pas)."""
    import construire_manifeste, reste_reel
    if os.path.getmtime(reste_reel.JEU) > os.path.getmtime(os.path.join(ICI, "build", "manifeste.json")):
        sys.exit("le jeu a changé depuis le paquet : refaire un paquet (construire.py) plutôt que recompter")
    if os.path.isfile(HISTO):
        h = [x for x in json.load(open(HISTO, encoding="utf-8")) if x["tag"] != tag]
        json.dump(h, open(HISTO, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return {**m, "couverture": construire_manifeste.couverture()}


if __name__ == "__main__":
    m = json.load(open(os.path.join(ICI, "build", "manifeste.json"), encoding="utf-8"))
    tag = next((a for a in sys.argv[1:] if not a.startswith("--")), "v" + m["date"].replace("-", ".").replace(" ", "-").replace(":", "h"))
    preparer(recompter(m, tag) if "--recompter" in sys.argv else m, tag)
    print("prêt (rien envoyé) :", DEPOT_LOCAL)

"""Publie la version actuelle sur GitHub (dépôt PUBLIC triskel1990/Doublage-FR-GTA-VI) : les setups des joueurs la
trouvent avec le bouton « Mise à jour ». À lancer APRÈS construire.py et test_copie.py.
python publier.py"""
import json, os, subprocess, sys
import moteur

ICI = os.path.dirname(os.path.abspath(__file__)); os.chdir(ICI)
m = json.load(open(r"build\manifeste.json", encoding="utf-8"))
assert moteur.manifeste_valide(m), "manifeste non signé : refaire construire.py"
tag = "v" + m["date"].replace("-", ".").replace(" ", "-").replace(":", "h")
phrase, detail = moteur.resume_couverture(m)
if subprocess.run(["gh", "repo", "view", moteur.DEPOT], capture_output=True).returncode:
    subprocess.run(["gh", "repo", "create", moteur.DEPOT, "--public", "--add-readme", "--description",
                    "Doublage français de GTA VI — The king 3 - Congolais RDC. Ne contient aucun fichier de Rockstar Games."],
                   check=True)
# notes-version.md : ce qui est corrigé / ajouté dans CETTE version, écrit à la main avant de publier
nouveautes = open("notes-version.md", encoding="utf-8").read() if os.path.isfile("notes-version.md") else ""
notes = (f"Voix françaises du {m['date']} — signé {m['signature']}.\n\n{phrase}\n\n{nouveautes}\n\n## Avancement\n\n"
         + "\n".join(f"- {l}" for l in detail if l))
subprocess.run(["gh", "release", "create", tag, r"dist\Setup-Doublage-FR-GTA-VI.exe", r"build\manifeste.json",
                r"build\voix-fr.zst", "--repo", moteur.DEPOT, "--title", f"Voix FR du {m['date']}", "--notes", notes],
               check=True)
print("publié :", f"https://github.com/{moteur.DEPOT}/releases/tag/{tag}")
# page du dépôt : description « en cours », avancement, historique des %, guide pour aider, code source
import depot
depot.preparer(m, tag)
subprocess.run(["git", "-C", depot.DEPOT_LOCAL, "add", "-A"], check=True)
if subprocess.run(["git", "-C", depot.DEPOT_LOCAL, "diff", "--cached", "--quiet"]).returncode:
    subprocess.run(["git", "-C", depot.DEPOT_LOCAL, "commit", "-m", f"Voix FR du {m['date']} : avancement et code du setup"], check=True)
    subprocess.run(["git", "-C", depot.DEPOT_LOCAL, "push"], check=True)

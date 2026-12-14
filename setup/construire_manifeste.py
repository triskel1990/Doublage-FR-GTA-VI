"""Construit le manifeste maître + le paquet de voix FR pour le setup redistributeur.

Réunit TOUTES les listes a-installer*.txt du doublage (story000.rpf : cinématiques + prison + reste ;
audio.rpf : gameplay, liste a-installer-audio.txt). Pour chaque zone citée (position + taille du fichier),
compare le jeu installé chez nous à l'original Rockstar : seules les zones qui diffèrent (= notre FR) partent
dans le paquet. De l'original on ne garde qu'une empreinte sha256 (jamais les octets Rockstar).

python construire_manifeste.py [--stats]   (--stats : compte seulement, n'écrit rien)
Jeu fermé de préférence (lecture seule, mais une install en cours fausserait la photo).
"""
import glob, hashlib, json, os, subprocess, sys, time
import zstandard

BLOC = 4096  # on ne livre que les blocs de 4 Kio où le FR diffère de l'original (pas d'en-têtes ni de sons Rockstar)

DOUBLAGE = r"D:\Build\fusion\doublage-fr"
JEU = r"D:\GTA VI"
ORIG_STORY = r"H:\01\doublage-fr\original-avant-doublage\story000.rpf"
SORTIE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "build")
SIGNATURE = "The king 3 - Congolais RDC"
LISTE_AUDIO = "a-installer-audio.txt"  # seule liste qui vise audio.rpf (son en-tête le dit)
HISTORIQUE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "historique-fr.json")  # FR de chaque setup déjà construit
sys.path.insert(0, os.path.join(DOUBLAGE, "outils"))

ARCHIVES = {
    "story000": {"chemin": r"pack\story000\story000.rpf", "orig": ORIG_STORY},
    "audio": {"chemin": "audio.rpf", "orig": None},  # pas de copie d'origine : l'original vient de la colonne 2 des listes
}


def taille_fichier(liste, nom):
    for base in (os.path.dirname(liste), DOUBLAGE):
        p = os.path.join(base, nom.replace("\\", os.sep))
        if os.path.isfile(p):
            return p, os.path.getsize(p)
    return None, None


def lire_listes():
    zones = {"story000": {}, "audio": {}}  # pos -> (taille, fichier col2)
    versions = {"story000": {}, "audio": {}}  # pos -> tous les fichiers (col2/col3) qui ont été à cette place
    manquants, nb_listes = [], 0
    for liste in sorted(glob.glob(os.path.join(DOUBLAGE, "**", "a-installer*.txt"), recursive=True)):
        arch = "audio" if os.path.basename(liste) == LISTE_AUDIO else "story000"
        nb_listes += 1
        for l in open(liste, encoding="utf-8-sig"):
            l = l.strip()
            if not l or l.startswith("#"):
                continue
            pos, o, n = l.split(";")[:3]
            po, to = taille_fichier(liste, o)
            pn, tn = taille_fichier(liste, n)
            t = tn or to
            if not t:
                manquants.append(f"{liste}: {n}")
                continue
            pos = int(pos, 16)
            versions[arch].setdefault(pos, set()).update(x for x in (po, pn) if x)
            old = zones[arch].get(pos)
            zones[arch][pos] = (max(t, old[0]) if old else t, po if po and to == t else (old[1] if old else None))
    return zones, versions, manquants, nb_listes


def fusionner(z):
    """Zones triées, celles qui se chevauchent fusionnées."""
    res = []
    for pos in sorted(z):
        t, src = z[pos]
        if res and pos < res[-1][0] + res[-1][1]:
            p0, t0, s0 = res[-1]
            res[-1] = (p0, max(t0, pos + t - p0), None)
        else:
            res.append((pos, t, src))
    return res


def blocs_differents(orig, fr):
    """[[début, longueur], ...] des suites de blocs où fr diffère de orig."""
    runs = []
    for i in range(0, len(fr), BLOC):
        if fr[i:i + BLOC] != orig[i:i + BLOC]:
            fin = min(i + BLOC, len(fr))
            if runs and runs[-1][0] + runs[-1][1] == i:
                runs[-1][1] = fin - runs[-1][0]
            else:
                runs.append([i, fin - i])
    return runs


def couverture():
    """Avancement réel mission par mission (outils/reste_reel.py : jeu installé comparé à l'original, voix par voix)."""
    import reste_reel
    out = []
    for m in reste_reel.avancement():
        out.append({"partie": m["partie"], "titre": m["titre"], "faites": m["repliques_faites"], "total": m["repliques"]})
    return out


def main():
    stats = "--stats" in sys.argv
    if "vodka.exe" in subprocess.run(["tasklist"], capture_output=True).stdout.decode("cp850", "replace").lower():
        sys.exit("le jeu (vodka.exe) est ouvert : photo du jeu refusée, le fermer d'abord")
    zones, versions, manquants, nb_listes = lire_listes()
    historique = json.load(open(HISTORIQUE)) if os.path.isfile(HISTORIQUE) else {}
    print(f"{nb_listes} listes lues ; fichiers introuvables : {len(manquants)}")
    for m in manquants[:10]:
        print("  ", m)
    os.makedirs(SORTIE, exist_ok=True)
    manifeste = {"signature": SIGNATURE, "titre": "Doublage français GTA VI", "date": time.strftime("%Y-%m-%d %H:%M"),
                 "archives": {}}
    paquet = None if stats else open(os.path.join(SORTIE, "voix-fr.zst"), "wb")
    comp = None if stats else zstandard.ZstdCompressor(level=10, threads=-1).stream_writer(paquet, closefd=False)
    h_paquet = hashlib.sha256()
    total = livre = 0
    for arch, info in ARCHIVES.items():
        rpf = os.path.join(JEU, info["chemin"])
        entrees, pareil, sans_orig = [], 0, 0
        fo = open(info["orig"], "rb") if info["orig"] else None
        with open(rpf, "rb") as fj:
            for pos, t, src in fusionner(zones[arch]):
                fj.seek(pos); fr = fj.read(t)
                if fo:
                    fo.seek(pos); orig = fo.read(t)
                elif src:
                    orig = open(src, "rb").read()
                else:
                    sans_orig += 1
                    continue
                if fr == orig:
                    pareil += 1
                    continue
                blocs = blocs_differents(orig, fr)
                h_orig, h_fr = hashlib.sha256(orig).hexdigest(), hashlib.sha256(fr).hexdigest()
                # anciennes versions FR de cette voix : un joueur qui les a déjà garde son français (on n'y touche pas)
                anciens = set(historique.get(arch, {}).get(str(pos), []))
                for v in versions[arch].get(pos, ()):
                    if os.path.getsize(v) == t:
                        anciens.add(hashlib.sha256(open(v, "rb").read()).hexdigest())
                anciens -= {h_orig, h_fr}
                entrees.append({"pos": pos, "taille": t, "orig": h_orig, "fr": h_fr, "anciens": sorted(anciens), "blocs": blocs})
                total += t
                for d, n in blocs:
                    livre += n
                    if comp:
                        comp.write(fr[d:d + n]); h_paquet.update(fr[d:d + n])
        if fo:
            fo.close()
        manifeste["archives"][arch] = {"chemin": info["chemin"], "taille_fichier": os.path.getsize(rpf), "entrees": entrees}
        print(f"{arch}: {len(entrees)} zones FR, {pareil} zones identiques à l'original (ignorées), {sans_orig} sans original")
    print(f"zones FR : {total / 1e9:.2f} Go ; livré (blocs différents seulement) : {livre / 1e9:.2f} Go")
    if stats:
        return
    comp.close(); paquet.close()
    manifeste["couverture"] = couverture()
    for arch, a in manifeste["archives"].items():  # garde le FR de ce setup pour reconnaître les prochaines mises à jour
        h = historique.setdefault(arch, {})
        for e in a["entrees"]:
            h[str(e["pos"])] = sorted(set(h.get(str(e["pos"]), [])) | {e["fr"]})
    json.dump(historique, open(HISTORIQUE, "w"))
    manifeste["paquet_sha256"] = h_paquet.hexdigest()
    manifeste["paquet_octets"] = livre
    corps = json.dumps(manifeste, ensure_ascii=False, sort_keys=True).encode()
    manifeste["empreinte_signee"] = hashlib.sha256(corps + SIGNATURE.encode()).hexdigest()
    json.dump(manifeste, open(os.path.join(SORTIE, "manifeste.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"paquet compressé : {os.path.getsize(os.path.join(SORTIE, 'voix-fr.zst')) / 1e9:.2f} Go")


if __name__ == "__main__":
    main()

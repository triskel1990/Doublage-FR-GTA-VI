"""Moteur du setup : trouve le jeu, vérifie, sauvegarde, écrit le doublage FR, relit ; et retour arrière.
Mêmes règles que outils/installer_liste.py : tout vérifier avant d'écrire, chaque zone doit être l'original
(sera remplacé) ou déjà le FR (laissé tel quel), relecture après écriture, refus si le jeu tourne.
Seuls les blocs FR (entrée["blocs"]) sont dans le paquet ; jamais les octets Rockstar."""
import hashlib, json, os, re, string, subprocess, tempfile, time, urllib.request
import zstandard

SIGNATURE = "The king 3 - Congolais RDC"
EXE_JEU = re.compile(r"game_scarlett.*\.exe$", re.I)  # game_scarlett_master.exe et variantes
DOSSIER_SAUVEGARDE = "doublage-fr-sauvegarde"
PROCESS_JEU = ("vodka.exe", "game_scarlett")
DEPOT = "triskel1990/Doublage-FR-GTA-VI"  # les mises à jour = dernière « release » de ce dépôt GitHub public
CHEMINS_AUTORISES = {"pack\\story000\\story000.rpf", "audio.rpf"}  # le setup n'écrit jamais ailleurs


class Refus(Exception):
    pass


def manifeste_valide(m):
    """Signature juste ET contenu sain (un manifeste téléchargé ne peut écrire que dans les 2 archives, dans leurs bornes)."""
    try:
        for a in m["archives"].values():
            if a["chemin"] not in CHEMINS_AUTORISES:
                return False
            for e in a["entrees"]:
                if not (0 <= e["pos"] and e["pos"] + e["taille"] <= a["taille_fichier"]):
                    return False
                if any(d < 0 or n <= 0 or d + n > e["taille"] for d, n in e["blocs"]):
                    return False
    except (KeyError, TypeError, ValueError):
        return False
    corps = {k: v for k, v in m.items() if k != "empreinte_signee"}
    attendu = hashlib.sha256(json.dumps(corps, ensure_ascii=False, sort_keys=True).encode() + SIGNATURE.encode()).hexdigest()
    return m.get("signature") == SIGNATURE and m.get("empreinte_signee") == attendu


def jeu_ouvert():
    out = subprocess.run(["tasklist"], capture_output=True, creationflags=0x08000000).stdout.decode("cp850", "replace").lower()
    return next((p for p in PROCESS_JEU if p in out), None)


def est_dossier_jeu(d):
    try:
        exe = any(EXE_JEU.match(f) for f in os.listdir(d))
    except OSError:
        return False
    return exe and os.path.isfile(os.path.join(d, "audio.rpf")) and os.path.isfile(os.path.join(d, "pack", "story000", "story000.rpf"))


def trouver_jeux():
    """Cherche sur tous les disques : racine, 2 niveaux, et 3 niveaux sous les dossiers qui sentent le jeu
    (GTA 6, gta 6, GTA VI, gta vi, Grand Theft Auto VI, Games, XboxGames...)."""
    pistes = re.compile(r"gta|grand.?theft|rockstar|games|jeux|xbox|steam|epic", re.I)
    trouves = []
    for lettre in string.ascii_uppercase:
        racine = f"{lettre}:\\"
        if not os.path.exists(racine):
            continue
        a_voir = [(racine, 0)]
        while a_voir:
            d, prof = a_voir.pop()
            if est_dossier_jeu(d):
                trouves.append(d)
                continue
            if prof >= 3 or (prof == 2 and not pistes.search(d)):
                continue
            try:
                for e in os.scandir(d):
                    if e.is_dir(follow_symlinks=False) and not e.name.startswith(("$", ".")) and e.name.lower() != "windows":
                        a_voir.append((e.path, prof + 1))
            except OSError:
                pass
    return trouves


def _sha_zone(f, e):
    f.seek(e["pos"])
    return hashlib.sha256(f.read(e["taille"])).hexdigest()


def _controles(dossier, m):
    if not manifeste_valide(m):
        raise Refus(f"Le paquet n'est pas signé « {SIGNATURE} » ou a été modifié.")
    p = jeu_ouvert()
    if p:
        raise Refus(f"Le jeu est ouvert ({p}). Ferme-le puis recommence.")
    if not est_dossier_jeu(dossier):
        raise Refus("Ce dossier n'est pas celui du jeu (game_scarlett_master.exe, audio.rpf, pack\\story000 introuvables).")


def verifier(dossier, m):
    """Ne modifie rien. Classe chaque voix du paquet :
    - anglaise d'origine        -> à poser (plan)
    - déjà notre FR actuel      -> rien à faire (deja)
    - une ancienne version FR   -> à corriger : installer() la remet d'origine depuis la sauvegarde du joueur puis pose la nouvelle (anciens)
    - autre chose (modifiée par autre chose que nous) -> laissée telle quelle (inconnus)
    Renvoie {"plan": {arch: [index]}, "deja": n, "anciens": n, "a_corriger": {(chemin, pos)}, "inconnus": n} ;
    lève Refus si quoi que ce soit cloche."""
    _controles(dossier, m)
    plan, deja, anciens, inconnus, total, a_corriger = {}, 0, 0, 0, 0, set()
    for arch, a in m["archives"].items():
        rpf = os.path.join(dossier, a["chemin"])
        if os.path.getsize(rpf) != a["taille_fichier"]:
            raise Refus(f"{a['chemin']} n'a pas la bonne taille : autre version du jeu. Rien n'a été écrit.")
        plan[arch] = []
        with open(rpf, "rb") as f:
            for i, e in enumerate(a["entrees"]):
                h = _sha_zone(f, e)
                total += 1
                if h == e["orig"]:
                    plan[arch].append(i)
                elif h == e["fr"]:
                    deja += 1
                elif h in e.get("anciens", ()):
                    anciens += 1; a_corriger.add((a["chemin"], e["pos"]))
                else:
                    inconnus += 1
    if inconnus * 2 > total:  # la moitié des voix ne ressemble à rien de connu : autre version du jeu
        raise Refus("Ce jeu ne correspond pas à la version doublée (trop de voix inconnues). Rien n'a été écrit.")
    return {"plan": plan, "deja": deja, "anciens": anciens, "a_corriger": a_corriger, "inconnus": inconnus}


def a_faire(v):
    """Nombre de voix qu'une installation changerait : les anglaises + nos anciennes versions à corriger."""
    return sum(len(x) for x in v["plan"].values()) + v["anciens"]


def remettre_anciennes(dossier, cibles):
    """Nos anciennes versions FR (cibles = {(chemin, pos)}) remises à l'origine depuis les sauvegardes du joueur, pour
    recevoir la version corrigée. Sans sauvegarde qui redonne exactement l'original, la voix reste telle quelle."""
    cibles, fait = set(cibles), 0
    for rep in sauvegardes(dossier):
        idx = json.load(open(os.path.join(rep, "index.json")))["entrees"]
        if not any((x["chemin"], x["pos"]) in cibles for x in idx):
            continue
        with open(os.path.join(rep, "original.zst"), "rb") as fz:
            lecteur = zstandard.ZstdDecompressor().stream_reader(fz)
            morceaux = [[(d, _lire(lecteur, n)) for d, n in x["blocs"]] for x in idx]
        for x, mx in zip(idx, morceaux):
            if (x["chemin"], x["pos"]) not in cibles:
                continue
            with open(os.path.join(dossier, x["chemin"]), "r+b") as f:
                f.seek(x["pos"]); zone = bytearray(f.read(x["taille"]))
                for d, b in mx:
                    zone[d:d + len(b)] = b
                if hashlib.sha256(zone).hexdigest() != x["orig"]:
                    continue  # vérifié en mémoire avant d'écrire : cette sauvegarde ne redonne pas l'original
                f.seek(x["pos"]); f.write(zone); f.flush(); os.fsync(f.fileno())
            cibles.discard((x["chemin"], x["pos"])); fait += 1
    return fait


def _lire(lecteur, n):
    b = lecteur.read(n)
    while len(b) < n:
        s = lecteur.read(n - len(b))
        if not s:
            raise Refus("Le paquet de voix est incomplet. Retélécharge le setup.")
        b += s
    return b


def verifier_paquet(m, paquet):
    """Lit tout le paquet avant d'écrire : empreinte juste = paquet complet et intact."""
    h = hashlib.sha256()
    with open(paquet, "rb") as fp:
        lecteur = zstandard.ZstdDecompressor().stream_reader(fp)
        while True:
            b = lecteur.read(1 << 22)
            if not b:
                break
            h.update(b)
    if h.hexdigest() != m["paquet_sha256"]:
        raise Refus("Le paquet de voix est abîmé (empreinte fausse). Retélécharge le setup. Rien n'a été écrit.")


def installer(dossier, m, paquet, progres=lambda fait, total, texte: None):
    v = verifier(dossier, m)
    if v["a_corriger"]:
        verifier_paquet(m, paquet)  # avant de remettre quoi que ce soit en anglais : le paquet doit être entier
        if remettre_anciennes(dossier, v["a_corriger"]):
            v = verifier(dossier, m)
    plan = v["plan"]
    a_ecrire = sum(len(v) for v in plan.values())
    if not a_ecrire:
        return 0
    progres(0, 1, "Vérification du paquet de voix...")
    verifier_paquet(m, paquet)
    sauvegarder(dossier, m, plan)
    progres(0, a_ecrire, "Sauvegarde de tes fichiers d'origine faite")
    fait = 0
    with open(paquet, "rb") as fp:
        lecteur = zstandard.ZstdDecompressor().stream_reader(fp)
        for arch, a in m["archives"].items():
            choisis = set(plan[arch])
            with open(os.path.join(dossier, a["chemin"]), "r+b") as f:
                for i, e in enumerate(a["entrees"]):
                    morceaux = [(d, _lire(lecteur, n)) for d, n in e["blocs"]]
                    if i not in choisis:
                        continue
                    for d, b in morceaux:
                        f.seek(e["pos"] + d); f.write(b)
                    f.flush()
                    if _sha_zone(f, e) != e["fr"]:
                        raise Refus(f"Relecture différente à {e['pos']:#x}. Utilise « Retour arrière ».")
                    fait += 1
                    progres(fait, a_ecrire, f"Installation des voix : {fait}/{a_ecrire}")
                os.fsync(f.fileno())
    return fait


def sauvegarder(dossier, m, plan):
    """Garde chez le joueur ses propres octets d'origine des blocs remplacés (pour le retour arrière). Jamais écrasée."""
    rep = os.path.join(dossier, DOSSIER_SAUVEGARDE, time.strftime("%Y-%m-%d_%H%M%S"))
    os.makedirs(rep)
    index = []
    with open(os.path.join(rep, "original.zst"), "wb") as fz:
        w = zstandard.ZstdCompressor(level=3).stream_writer(fz, closefd=False)
        for arch, a in m["archives"].items():
            with open(os.path.join(dossier, a["chemin"]), "rb") as f:
                for i in plan[arch]:
                    e = a["entrees"][i]
                    for d, n in e["blocs"]:
                        f.seek(e["pos"] + d); w.write(f.read(n))
                    # index autonome : le retour arrière marche même avec un setup plus récent (autre manifeste)
                    index.append({"arch": arch, "chemin": a["chemin"], "pos": e["pos"], "taille": e["taille"],
                                  "orig": e["orig"], "blocs": e["blocs"]})
        w.close()
        os.fsync(fz.fileno())
    with open(os.path.join(rep, "index.json"), "w") as fi:
        json.dump({"date": time.strftime("%Y-%m-%d %H:%M"), "entrees": index}, fi)


def sauvegardes(dossier):
    """Sauvegardes pas encore remises, la plus récente d'abord."""
    rep = os.path.join(dossier, DOSSIER_SAUVEGARDE)
    if not os.path.isdir(rep):
        return []
    return sorted((os.path.join(rep, d) for d in os.listdir(rep)
                   if not d.endswith("_remise") and os.path.isfile(os.path.join(rep, d, "index.json"))), reverse=True)


def retour_arriere(dossier, m, progres=lambda fait, total, texte: None):
    """Remet les octets d'origine de toutes les sauvegardes. Vérifie tout avant (en mémoire : la remise doit
    redonner exactement l'original), écrit, relit après."""
    _controles(dossier, m)
    reps = sauvegardes(dossier)
    if not reps:
        raise Refus("Aucune sauvegarde trouvée : le doublage n'a pas été installé avec ce setup.")
    travail, vu = [], {}  # vu : état simulé d'une voix après les sauvegardes plus récentes
    for rep in reps:
        idx = json.load(open(os.path.join(rep, "index.json")))["entrees"]
        with open(os.path.join(rep, "original.zst"), "rb") as fz:
            lecteur = zstandard.ZstdDecompressor().stream_reader(fz)
            morceaux = [[(d, _lire(lecteur, n)) for d, n in x["blocs"]] for x in idx]
        for x, mx in zip(idx, morceaux):
            with open(os.path.join(dossier, x["chemin"]), "rb") as f:
                f.seek(x["pos"]); zone = bytearray(f.read(x["taille"]))
            for p, z in vu.get(x["chemin"], ()):  # ce qu'une sauvegarde plus récente aura déjà remis à cet endroit
                d, f_ = max(p, x["pos"]), min(p + len(z), x["pos"] + x["taille"])
                if d < f_:
                    zone[d - x["pos"]:f_ - x["pos"]] = z[d - p:f_ - p]
            if hashlib.sha256(zone).hexdigest() == x["orig"]:
                continue  # déjà d'origine
            for d, b in mx:
                zone[d:d + len(b)] = b
            vu.setdefault(x["chemin"], []).append((x["pos"], zone))
            if hashlib.sha256(zone).hexdigest() != x["orig"]:
                raise Refus(f"{x['chemin']} : la sauvegarde ne redonne pas l'original à {x['pos']:#x}. Rien n'a été écrit.")
        travail.append((rep, idx, morceaux))
    total = sum(len(i) for _, i, _ in travail); fait = 0
    for rep, idx, morceaux in travail:
        for x, mx in zip(idx, morceaux):
            with open(os.path.join(dossier, x["chemin"]), "r+b") as f:
                if _sha_zone(f, x) != x["orig"]:
                    for d, b in mx:
                        f.seek(x["pos"] + d); f.write(b)
                    f.flush()
                    if _sha_zone(f, x) != x["orig"]:
                        raise Refus(f"Relecture différente à {x['pos']:#x} pendant le retour arrière.")
            fait += 1
            progres(fait, total, f"Retour arrière : {fait}/{total}")
        os.rename(rep, rep + "_remise")  # gardée, jamais supprimée : juste marquée comme remise
    return fait


def resume_couverture(m):
    """(phrase courte, lignes du détail) sur ce que le paquet double, d'après m["couverture"]."""
    cv = m.get("couverture", [])
    if not cv:
        return "", []
    parties = {}
    for x in cv:
        p = parties.setdefault(x["partie"], [0, 0])
        p[0] += x["faites"]; p[1] += x["total"]
    pct = lambda f, t: round(100 * f / t) if t else 0
    faites, total = sum(p[0] for p in parties.values()), sum(p[1] for p in parties.values())
    principales = [x for x in cv if x["total"] and "opt" not in x["titre"] and "ensemble" not in x["titre"]]
    # on s'arrête avant les deux premières missions principales d'affilée doublées à moins de 50 %
    k = next((i for i in range(len(principales) - 1)
              if pct(principales[i]["faites"], principales[i]["total"]) < 50
              and pct(principales[i + 1]["faites"], principales[i + 1]["total"]) < 50), len(principales))
    if k:
        dern = principales[k - 1]
        hf = sum(x["faites"] for x in principales[:k]); ht = sum(x["total"] for x in principales[:k])
        phrase = (f"Histoire doublée de l'intro (Prologue) jusqu'à la mission « {dern['titre']} » ({dern['partie']}) : "
                  f"{pct(hf, ht)} % en français.")
    else:
        phrase = "Doublage commencé."
    if k < len(principales):
        phrase += f" Ensuite on s'arrête : « {principales[k]['titre']} » et la suite ne sont pas finies."
    phrase += (f" En tout (missions secondaires et ambiance comprises) : {pct(faites, total)} % des voix en français,"
               f" il reste {100 - pct(faites, total)} %.")
    lignes = [f"{n} : {pct(*p)} % en français ({p[0]} voix sur {p[1]}), reste {100 - pct(*p)} %" for n, p in parties.items()]
    lignes.append("")
    for x in cv:
        q = pct(x["faites"], x["total"])
        etat = "fini" if q >= 95 else "presque fini" if q >= 80 else "pas commencé" if q == 0 else "pas fini"
        if x["total"]:
            lignes.append(f"{x['partie']} — {x['titre']} : {q} % ({etat}, reste {100 - q} %)")
    return phrase, lignes


def _ouvrir(url, timeout=30):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "setup-doublage-fr"}), timeout=timeout)


def derniere_version():
    """(manifeste, url du paquet) de la dernière version publiée sur GitHub. Lève Refus si rien ou pas signée."""
    try:
        rel = json.load(_ouvrir(f"https://api.github.com/repos/{DEPOT}/releases/latest", 15))
        liens = {a["name"]: a["browser_download_url"] for a in rel["assets"]}
        m = json.load(_ouvrir(liens["manifeste.json"]))
    except (OSError, ValueError, KeyError) as x:
        raise Refus(f"Impossible de joindre les mises à jour sur GitHub ({x}). Vérifie Internet.")
    if not manifeste_valide(m):
        raise Refus("La mise à jour trouvée sur GitHub n'est pas signée correctement : ignorée.")
    return m, liens["voix-fr.zst"]


def telecharger(url, progres=lambda fait, total, texte: None):
    """Télécharge le paquet dans un fichier temporaire ; renvoie son chemin (à effacer par l'appelant)."""
    fd, chemin = tempfile.mkstemp(prefix="voix-fr-", suffix=".zst")
    with os.fdopen(fd, "wb") as f, _ouvrir(url, 60) as r:
        total, fait = int(r.headers.get("Content-Length") or 0), 0
        while True:
            b = r.read(1 << 20)
            if not b:
                break
            f.write(b); fait += len(b)
            progres(fait, total or fait, f"Téléchargement des nouvelles voix : {fait // 2**20} / {total // 2**20} Mo")
    return chemin

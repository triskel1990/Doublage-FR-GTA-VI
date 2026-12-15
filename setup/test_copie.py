"""Teste le moteur du setup sur une FAUSSE copie du jeu (fichiers creux de la vraie taille, seules les zones
d'origine remplies depuis l'original H:\\ et les colonnes 2 de la liste audio). Ne touche jamais D:\\GTA VI.
python test_copie.py [dossier_test]"""
import hashlib, json, os, shutil, subprocess, sys, time
import moteur

ICI = os.path.dirname(os.path.abspath(__file__))
DOUBLAGE = os.path.dirname(ICI)
TEST = sys.argv[1] if len(sys.argv) > 1 else r"D:\Build\_test-setup\GTA VI"
VRAI_JEU = r"D:\GTA VI"
ORIG_STORY = r"H:\01\doublage-fr\original-avant-doublage\story000.rpf"
m = json.load(open(os.path.join(ICI, "build", "manifeste.json"), encoding="utf-8"))
PAQUET = os.path.join(ICI, "build", "voix-fr.zst")


def creux(chemin, taille):
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    open(chemin, "wb").close()
    subprocess.run(["fsutil", "sparse", "setflag", chemin], check=True, capture_output=True)
    with open(chemin, "r+b") as f:  # pas truncate : sous Windows il remplit de zéros (45 Go par copie)
        f.seek(taille - 1); f.write(b"\0")


def fabriquer():
    assert os.path.abspath(TEST).lower() != os.path.abspath(VRAI_JEU).lower()
    # la fausse copie est réécrite sur place (fichiers creux, quelques Go) ; ses anciennes sauvegardes de test sont mises de côté
    sv = os.path.join(TEST, moteur.DOSSIER_SAUVEGARDE)
    if os.path.exists(sv):
        os.rename(sv, sv + time.strftime("-test-%H%M%S"))
    os.makedirs(TEST, exist_ok=True)
    open(os.path.join(TEST, "game_scarlett_master.exe"), "wb").write(b"faux")
    origine_audio = {}
    for l in open(os.path.join(DOUBLAGE, "a-installer-audio.txt"), encoding="utf-8-sig"):
        if l.strip() and not l.startswith("#"):
            p, o, _ = l.strip().split(";")
            origine_audio[int(p, 16)] = open(os.path.join(DOUBLAGE, o), "rb").read()
    for arch, a in m["archives"].items():
        rpf = os.path.join(TEST, a["chemin"])
        creux(rpf, a["taille_fichier"])
        with open(rpf, "r+b") as f:
            src = open(ORIG_STORY, "rb") if arch == "story000" else None
            for e in a["entrees"]:
                if src:
                    src.seek(e["pos"]); b = src.read(e["taille"])
                else:
                    b = origine_audio[e["pos"]][:e["taille"]]
                f.seek(e["pos"]); f.write(b)


def etat():
    """sha de chaque zone de la copie."""
    r = {}
    for arch, a in m["archives"].items():
        with open(os.path.join(TEST, a["chemin"]), "rb") as f:
            r[arch] = [moteur._sha_zone(f, e) for e in a["entrees"]]
    return r


def ancienne_version(nb):
    """Pose une ancienne version FR (fichier d'une liste) sur nb voix, comme un setup plus ancien : sauvegarde puis écriture."""
    import construire_manifeste as cm
    _, versions, _, _ = cm.lire_listes()
    choisis = {}
    for arch, a in m["archives"].items():
        for i, e in enumerate(a["entrees"]):
            if len(choisis) >= nb or not e["anciens"]:
                continue
            for f in versions[arch].get(e["pos"], ()):
                b = open(f, "rb").read()
                if len(b) == e["taille"] and hashlib.sha256(b).hexdigest() in e["anciens"]:
                    choisis[(arch, i)] = b
                    break
    assert len(choisis) == nb, len(choisis)
    vieux = {"archives": {arch: dict(a, entrees=[dict(e, blocs=[[0, e["taille"]]]) for e in a["entrees"]])
                          for arch, a in m["archives"].items()}}
    plan = {arch: [i for (x, i) in choisis if x == arch] for arch in m["archives"]}
    moteur.sauvegarder(TEST, vieux, plan)
    for (arch, i), b in choisis.items():
        e = m["archives"][arch]["entrees"][i]
        with open(os.path.join(TEST, m["archives"][arch]["chemin"]), "r+b") as f:
            f.seek(e["pos"]); f.write(b)
    return {k: hashlib.sha256(b).hexdigest() for k, b in choisis.items()}


def retour_anciens(anciens):
    """Le retour arrière du NOUVEAU setup remet aussi les voix posées par l'ancien (sauvegarde autonome)."""
    n = moteur.retour_arriere(TEST, m)
    assert all(h == e["orig"] for arch, a in m["archives"].items() for h, e in zip(etat()[arch], a["entrees"]))
    print(f"   retour arrière (2 sauvegardes, ancienne + nouvelle) : {n} voix remises, tout est d'origine")
    n = moteur.installer(TEST, m, PAQUET)
    assert n == sum(len(a["entrees"]) for a in m["archives"].values())
    print(f"   réinstallé sur jeu d'origine : {n} voix")


def _flip(arch, e):
    with open(os.path.join(TEST, m["archives"][arch]["chemin"]), "r+b") as f:
        f.seek(e["pos"] + 50); x = f.read(1); f.seek(e["pos"] + 50); f.write(bytes([x[0] ^ 0xFF]))


def test_mise_a_jour():
    """Bouton « Mise à jour » : GitHub simulé par des fichiers locaux (file://), rien n'est publié."""
    import io, pathlib
    rel = {"assets": [{"name": "manifeste.json", "browser_download_url": pathlib.Path(ICI, "build", "manifeste.json").as_uri()},
                      {"name": "voix-fr.zst", "browser_download_url": pathlib.Path(PAQUET).as_uri()}]}
    vrai = moteur._ouvrir
    moteur._ouvrir = lambda url, timeout=30: io.BytesIO(json.dumps(rel).encode()) if "api.github.com" in url else vrai(url, timeout)
    try:
        moteur.retour_arriere(TEST, m)
        m2, url = moteur.derniere_version()
        n = sum(len(x) for x in moteur.verifier(TEST, m2)["plan"].values())
        chemin = moteur.telecharger(url)
        assert moteur.installer(TEST, m2, chemin) == n == sum(len(a["entrees"]) for a in m2["archives"].values())
        os.remove(chemin)
        print(f"9. mise à jour (GitHub simulé) : téléchargée, {n} voix posées")
        n = sum(len(x) for x in moteur.verifier(TEST, m2)["plan"].values())
        assert n == 0
        print("   relancée : rien de nouveau, rien téléchargé à poser")
    finally:
        moteur._ouvrir = vrai
    # un manifeste piégé (écrire hors des 2 archives) est refusé même avec une signature recalculée
    piege = json.loads(json.dumps(m)); piege["archives"]["audio"]["chemin"] = "..\\..\\Windows\\x.dll"
    corps = {k: v for k, v in piege.items() if k != "empreinte_signee"}
    piege["empreinte_signee"] = hashlib.sha256(json.dumps(corps, ensure_ascii=False, sort_keys=True).encode()
                                               + moteur.SIGNATURE.encode()).hexdigest()
    assert not moteur.manifeste_valide(piege)
    print("10. manifeste piégé (écrire ailleurs que dans le jeu) : refusé")


def attend_refus(fn, mot):
    try:
        fn()
    except moteur.Refus as x:
        assert mot in str(x), x
        print(f"  refus attendu : {x}")
        return
    raise AssertionError(f"pas de refus ({mot})")


def main():
    t0 = time.time()
    assert moteur.manifeste_valide(m), "signature du manifeste"
    fabriquer()
    print(f"copie creuse prête ({time.time() - t0:.0f} s)")
    assert all(h == e["orig"] for arch, a in m["archives"].items() for h, e in zip(etat()[arch], a["entrees"]))

    # joueur qui a déjà une ANCIENNE version de notre FR sur 20 voix (posée par un setup plus ancien, avec sa sauvegarde)
    anciens = ancienne_version(20)
    v = moteur.verifier(TEST, m)
    assert v["anciens"] == 20 and v["deja"] == 0 and v["inconnus"] == 0, v
    n = moteur.installer(TEST, m, PAQUET)
    print(f"1. installé : {n} voix, dont {v['anciens']} anciennes FR remplacées par la version corrigée")
    assert n == sum(len(a["entrees"]) for a in m["archives"].values())
    for (arch, i), h in anciens.items():
        e = m["archives"][arch]["entrees"][i]
        with open(os.path.join(TEST, m["archives"][arch]["chemin"]), "rb") as f:
            assert moteur._sha_zone(f, e) == e["fr"] != h, "ancienne voix FR pas corrigée"
    print("   les 20 anciennes voix FR ont reçu la correction")
    retour_anciens(anciens)
    v = moteur.verifier(TEST, m)
    assert v["anciens"] == 0 and not any(v["plan"].values()), v
    # ancienne version FR SANS sauvegarde (posée à la main) : impossible de retrouver l'original, donc laissée telle quelle
    (arch, i), h = next(iter(anciens.items()))
    e = m["archives"][arch]["entrees"][i]
    vieux_fr = next(x for f in __import__("construire_manifeste").lire_listes()[1][arch][e["pos"]]
                    for x in [open(f, "rb").read()] if hashlib.sha256(x).hexdigest() == h)
    with open(os.path.join(TEST, m["archives"][arch]["chemin"]), "r+b") as f:
        f.seek(e["pos"]); avant = f.read(e["taille"]); f.seek(e["pos"]); f.write(vieux_fr)
    sv = os.path.join(TEST, moteur.DOSSIER_SAUVEGARDE)
    os.rename(sv, sv + "-ecartee")  # plus aucune sauvegarde utilisable
    assert moteur.installer(TEST, m, PAQUET) == 0 and moteur.verifier(TEST, m)["anciens"] == 1
    with open(os.path.join(TEST, m["archives"][arch]["chemin"]), "r+b") as f:
        assert moteur._sha_zone(f, e) == h
        f.seek(e["pos"]); f.write(avant)  # la copie de test reprend sa voix du setup pour la suite
    os.rename(sv + "-ecartee", sv)
    print("   ancienne voix FR sans sauvegarde : laissée telle quelle, rien écrit")
    photo = os.path.getmtime(os.path.join(ICI, "build", "manifeste.json"))
    for arch, a in m["archives"].items():  # identique au vrai jeu doublé, zone par zone
        if os.path.getmtime(os.path.join(VRAI_JEU, a["chemin"])) > photo:
            print(f"   ({arch} du vrai jeu changé depuis la photo : comparaison au vrai jeu sautée, relecture FR faite)")
            continue
        with open(os.path.join(VRAI_JEU, a["chemin"]), "rb") as fv:
            vrai = [moteur._sha_zone(fv, e) for e in a["entrees"]]
        assert etat()[arch] == vrai, f"{arch} : différent du vrai jeu"
    print("   chaque zone = celle du vrai jeu doublé")

    assert moteur.installer(TEST, m, PAQUET) == 0
    print("2. deuxième passage : rien à écrire, déjà en place")

    n = moteur.retour_arriere(TEST, m)
    assert all(h == e["orig"] for arch, a in m["archives"].items() for h, e in zip(etat()[arch], a["entrees"]))
    print(f"3. retour arrière : {n} zones remises à l'origine")
    assert moteur.installer(TEST, m, PAQUET) > 0
    print("   réinstallé")

    e = m["archives"]["story000"]["entrees"][5]
    rpf = os.path.join(TEST, m["archives"]["story000"]["chemin"])
    with open(rpf, "r+b") as f:
        f.seek(e["pos"] + 100); x = f.read(1); f.seek(e["pos"] + 100); f.write(bytes([x[0] ^ 0xFF]))
    avant = etat()
    v = moteur.verifier(TEST, m)
    assert v["inconnus"] == 1 and moteur.installer(TEST, m, PAQUET) == 0 and etat() == avant
    print("4. voix modifiée par autre chose : laissée telle quelle, rien écrit")
    with open(rpf, "r+b") as f:
        f.seek(e["pos"] + 100); f.write(x)
    avant = etat()
    retourne = lambda: [(_flip(arch, ee)) for arch, a in m["archives"].items() for ee in a["entrees"]]
    retourne()
    attend_refus(lambda: moteur.installer(TEST, m, PAQUET), "trop de voix inconnues")
    retourne()
    assert etat() == avant
    print("   autre version du jeu (toutes les voix inconnues) : refus, rien écrit")

    audio = os.path.join(TEST, "audio.rpf")
    with open(audio, "r+b") as f:
        f.truncate(m["archives"]["audio"]["taille_fichier"] + 1)
    attend_refus(lambda: moteur.installer(TEST, m, PAQUET), "bonne taille")
    with open(audio, "r+b") as f:
        f.truncate(m["archives"]["audio"]["taille_fichier"])
    print("5. mauvaise taille : refus")

    faux = os.path.join(os.environ["TEMP"], "faux-jeu-test", "vodka.exe")
    os.makedirs(os.path.dirname(faux), exist_ok=True)
    shutil.copy(r"C:\Windows\System32\PING.EXE", faux)
    p = subprocess.Popen([faux, "-n", "60", "127.0.0.1"], stdout=subprocess.DEVNULL)
    try:
        time.sleep(1)
        attend_refus(lambda: moteur.installer(TEST, m, PAQUET), "jeu est ouvert")
    finally:
        p.kill()  # notre faux vodka.exe (ping), pas le jeu
    print("6. jeu ouvert : refus")

    mauvais = dict(m, date="truquée")
    attend_refus(lambda: moteur.verifier(TEST, mauvais), "signé")
    print("7. manifeste modifié : refus")

    assert moteur.est_dossier_jeu(TEST)
    trouves = moteur.trouver_jeux()
    print(f"8. recherche du jeu : {trouves}")
    assert any(os.path.normcase(t) == os.path.normcase(VRAI_JEU) for t in trouves)
    test_mise_a_jour()
    print(f"TOUT EST BON ({time.time() - t0:.0f} s)")


if __name__ == "__main__":
    main()

"""Setup redistributeur du doublage français de GTA VI — The king 3 - Congolais RDC.
Interface (tkinter) au-dessus de moteur.py. Le paquet (manifeste.json, voix-fr.zst, musique.wav) est dans l'exe."""
import json, os, shutil, sys, threading, winsound
import tkinter as tk
from tkinter import filedialog, messagebox
import moteur

RES = getattr(sys, "_MEIPASS", os.path.join(os.path.dirname(os.path.abspath(__file__)), "build"))
L, H = 960, 600
ROSE, ORANGE, NUIT, BLANC, GRIS = "#ff3f8e", "#ffa23d", "#14081f", "#ffffff", "#b9a8cc"


def degrade(c, haut, bas, y0, y1):
    a = [int(haut[i:i + 2], 16) for i in (1, 3, 5)]; b = [int(bas[i:i + 2], 16) for i in (1, 3, 5)]
    for y in range(y0, y1):
        t = (y - y0) / max(1, y1 - y0 - 1)
        c.create_line(0, y, L, y, fill="#%02x%02x%02x" % tuple(int(a[k] + (b[k] - a[k]) * t) for k in range(3)))


class Setup:
    def __init__(self, root):
        self.root = root
        root.title("Doublage français — GTA VI · The king 3 - Congolais RDC")
        root.geometry(f"{L}x{H}"); root.resizable(False, False); root.configure(bg=NUIT)
        for ico in (os.path.join(RES, "icone.ico"), os.path.join(os.path.dirname(os.path.abspath(__file__)), "icone.ico")):
            if os.path.isfile(ico):
                root.iconbitmap(default=ico)  # aussi pour la fenêtre « Ce qui est doublé »
                break
        self.m = json.load(open(os.path.join(RES, "manifeste.json"), encoding="utf-8"))
        self.occupe = False
        c = self.c = tk.Canvas(root, width=L, height=H, highlightthickness=0, bg=NUIT)
        c.pack()
        degrade(c, "#1b0736", "#7a1f6e", 0, 200)
        degrade(c, "#7a1f6e", "#ff6a5a", 200, 330)
        degrade(c, "#ff6a5a", "#ffb347", 330, 360)
        # soleil couchant à bandes (ambiance Leonida)
        c.create_oval(L - 330, 150, L - 70, 410, fill="#ffcf5a", outline="")
        for i, y in enumerate(range(300, 360, 12)):
            c.create_rectangle(L - 340, y, L - 60, y + 3 + i, fill="#ff6a5a", outline="")
        c.create_rectangle(0, 360, L, H, fill=NUIT, outline="")
        c.create_line(0, 360, L, 360, fill=ROSE, width=3)
        c.create_text(48, 70, text="DOUBLAGE", anchor="w", font=("Arial Black", 46, "italic"), fill=BLANC)
        c.create_text(52, 130, text="FRANÇAIS", anchor="w", font=("Arial Black", 46, "italic"), fill=ROSE)
        c.create_text(56, 188, text="pour GTA VI  ·  voix françaises des cinématiques, de la prison et du jeu",
                      anchor="w", font=("Segoe UI", 12), fill=BLANC)
        c.create_text(56, 230, text="by The king 3 - Congolais RDC", anchor="w", font=("Segoe Script", 20, "bold"), fill="#ffe08a")
        self.couverture, self.detail = moteur.resume_couverture(self.m)
        self.t_couverture = c.create_text(56, 262, text=self.couverture, anchor="nw", width=560,
                                          font=("Segoe UI", 10, "bold"), fill=BLANC)
        c.create_text(L - 14, H - 12, text=f"paquet du {self.m['date']}  ·  signé {self.m['signature']}",
                      anchor="se", font=("Segoe UI", 8), fill=GRIS)

        c.create_text(48, 388, text="DOSSIER DU JEU", anchor="w", font=("Arial Black", 10), fill=ORANGE)
        self.dossier = tk.StringVar()
        e = tk.Entry(root, textvariable=self.dossier, font=("Segoe UI", 12), bg="#241336", fg=BLANC,
                     insertbackground=BLANC, relief="flat")
        c.create_window(48, 420, window=e, anchor="w", width=460, height=34)
        self.b_maj = self.bouton("MISE À JOUR", self.mise_a_jour, 520, 420, 132, petit=True, fond=ORANGE)
        self.b_chercher = self.bouton("CHERCHER", self.chercher, 664, 420, 110, petit=True)
        self.b_parcourir = self.bouton("PARCOURIR", self.parcourir, 786, 420, 126, petit=True)
        self.b_installer = self.bouton("INSTALLER LES VOIX FR", self.installer, 48, 482, 330)
        self.b_retour = self.bouton("RETOUR ARRIÈRE", self.retour, 392, 482, 190, petit=True, fond="#3a2552")
        self.bouton("CE QUI EST DOUBLÉ", self.montrer_detail, 596, 482, 132, petit=True, fond="#3a2552", taille=8)
        self.b_musique = self.bouton("♪  MUSIQUE : OUI", self.musique, 742, 482, 170, petit=True, fond="#3a2552")
        self.actions = (self.b_installer, self.b_retour, self.b_chercher, self.b_parcourir, self.b_maj)
        c.create_rectangle(48, 528, 912, 538, fill="#241336", outline="")
        self.barre = c.create_rectangle(48, 528, 48, 538, fill=ROSE, outline="")
        self.statut = c.create_text(48, 560, text="", anchor="w", font=("Segoe UI", 11), fill=BLANC, width=860)
        self.son = True
        self.jouer()
        root.protocol("WM_DELETE_WINDOW", self.quitter)
        self.chercher()

    def bouton(self, texte, cmd, x, y, w, petit=False, fond=ROSE, taille=None):
        b = tk.Button(self.root, text=texte, command=cmd, font=("Arial Black", taille or (10 if petit else 14)), bg=fond, fg=BLANC,
                      activebackground=ORANGE, activeforeground=NUIT, relief="flat", cursor="hand2", bd=0)
        self.c.create_window(x, y, window=b, anchor="w", width=w, height=34 if petit else 46)
        return b

    def dire(self, texte, couleur=BLANC):
        self.root.after(0, lambda: self.c.itemconfigure(self.statut, text=texte, fill=couleur))

    def avance(self, fait, total, texte):
        def maj():
            self.c.coords(self.barre, 48, 528, 48 + 864 * fait / max(1, total), 538)
            self.c.itemconfigure(self.statut, text=texte, fill=BLANC)
        self.root.after(0, maj)

    def en_fond(self, travail):
        """Lance un travail sans figer la fenêtre ; boutons grisés pendant ce temps."""
        if self.occupe:
            return
        self.occupe = True
        for b in self.actions:
            b.configure(state="disabled")

        def fil():
            try:
                travail()
            except moteur.Refus as x:
                self.dire(f"Refusé : {x}", "#ff8080")
            except Exception as x:  # erreur imprévue : montrée telle quelle
                self.dire(f"Erreur : {x!r}. Utilise « Retour arrière » si une installation était en cours.", "#ff8080")
            finally:
                self.occupe = False
                self.root.after(0, lambda: [b.configure(state="normal") for b in self.actions])
        threading.Thread(target=fil, daemon=True).start()

    def etat(self, d):
        v = moteur.verifier(d, self.m)
        n = moteur.a_faire(v)
        garde = v["deja"]
        gardes = f" {garde} voix déjà à jour sur ce jeu seront laissées telles quelles." if garde else ""
        if v["anciens"]:
            gardes += f" Dont {v['anciens']} voix françaises corrigées qui remplaceront les anciennes."
        if v["inconnus"]:
            gardes += f" {v['inconnus']} voix modifiées par autre chose : pas touchées."
        if n:
            self.dire(f"Jeu prêt : {n} voix françaises à poser.{gardes} Clique sur « Installer les voix FR ».")
        else:
            self.dire(f"Rien de nouveau à poser : ce jeu a déjà toutes les voix françaises de ce setup.{gardes} Bon jeu !", "#8dffb0")

    def non_posees(self, d, m):
        """Après une installation : dit clairement au joueur les voix que le setup n'a pas pu poser."""
        k = moteur.verifier(d, m)["inconnus"]
        return (f" ATTENTION : {k} voix n'ont pas pu être posées et restent comme avant (souvent en anglais) : "
                "à ces endroits ton jeu n'est pas identique au jeu d'origine." if k else "")

    def verifier_maj(self, d):
        """Au démarrage : regarde discrètement sur GitHub s'il y a des voix nouvelles pour ce jeu (ne télécharge rien)."""
        try:
            m, _ = moteur.derniere_version()
            n = moteur.a_faire(moteur.verifier(d, m))
        except moteur.Refus:
            return  # pas d'Internet ou rien de publié : le setup marche quand même
        if n:
            self.dire(f"Mise à jour disponible (voix du {m['date']}) : {n} nouvelles voix françaises. "
                      "Clique sur « Mise à jour ».", ORANGE)

    def mise_a_jour(self):
        d = self.dossier.get()
        if not d or not os.path.isdir(d):
            return self.dire("Choisis d'abord le dossier du jeu.", ORANGE)

        def t():
            self.dire("Recherche d'une mise à jour sur GitHub...")
            m, url = moteur.derniere_version()
            n = moteur.a_faire(moteur.verifier(d, m))
            if not n:
                self.dire(f"Tu as déjà toutes les voix de la dernière version (du {m['date']}). Rien à faire.", "#8dffb0")
                return
            if shutil.disk_usage(d).free < 2 * 1024 ** 3 or shutil.disk_usage(os.environ.get("TEMP", d)).free < 1024 ** 3:
                raise moteur.Refus("Pas assez de place (il faut 2 Go libres sur le disque du jeu et 1 Go pour le téléchargement).")
            chemin = moteur.telecharger(url, self.avance)
            try:
                fait = moteur.installer(d, m, chemin, self.avance)
            finally:
                os.remove(chemin)  # fichier temporaire téléchargé par le setup lui-même
            self.m = m
            self.couverture, self.detail = moteur.resume_couverture(m)
            self.root.after(0, lambda: self.c.itemconfigure(self.t_couverture, text=self.couverture))
            self.avance(1, 1, "")
            reste = self.non_posees(d, m)
            self.dire(f"Mise à jour faite : {fait} nouvelles voix françaises posées et relues. "
                      "Celles qui étaient déjà à jour n'ont pas été touchées." + reste, ORANGE if reste else "#8dffb0")
        self.en_fond(t)

    def montrer_detail(self):
        w = tk.Toplevel(self.root); w.title("Ce qui est doublé — The king 3 - Congolais RDC"); w.geometry("760x520")
        w.configure(bg=NUIT)
        t = tk.Text(w, bg="#241336", fg=BLANC, font=("Segoe UI", 10), relief="flat", wrap="word", padx=12, pady=10)
        sb = tk.Scrollbar(w, command=t.yview); t.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y"); t.pack(fill="both", expand=True)
        t.insert("end", self.couverture + "\n\n" + "\n".join(self.detail)); t.configure(state="disabled")

    def chercher(self):
        def t():
            self.dire("Recherche du jeu sur tes disques (game_scarlett_master.exe)...")
            jeux = moteur.trouver_jeux()
            if not jeux:
                self.dire("Jeu pas trouvé tout seul. Clique sur « Parcourir » et choisis le dossier du jeu.", ORANGE)
                return
            self.root.after(0, lambda: self.dossier.set(jeux[0]))
            self.etat(jeux[0])
            self.verifier_maj(jeux[0])
        self.en_fond(t)

    def parcourir(self):
        d = filedialog.askdirectory(title="Choisis le dossier du jeu (celui qui contient game_scarlett_master.exe)")
        if d:
            d = os.path.normpath(d)
            self.dossier.set(d)
            self.en_fond(lambda: self.etat(d))

    def installer(self):
        d = self.dossier.get()
        if not d or not os.path.isdir(d):
            return self.dire("Choisis d'abord le dossier du jeu.", ORANGE)
        if shutil.disk_usage(d).free < 2 * 1024 ** 3:
            return self.dire("Pas assez de place sur le disque du jeu (il faut 2 Go libres pour la sauvegarde).", "#ff8080")
        if not messagebox.askyesno("Installer les voix FR",
                                   f"Le setup va écrire les voix françaises dans :\n{d}\n\n"
                                   "Avant ça, il garde une copie de tes fichiers d'origine dans\n"
                                   f"{os.path.join(d, moteur.DOSSIER_SAUVEGARDE)}\n"
                                   "(« Retour arrière » remet tout comme avant).\n"
                                   "Les voix déjà à jour ne sont pas touchées. Les anciennes versions de nos voix sont remplacées par les corrigées.\n\n"
                                   f"{self.couverture}\n\nLe jeu doit être fermé. On y va ?"):
            return

        def t():
            n = moteur.installer(d, self.m, os.path.join(RES, "voix-fr.zst"), self.avance)
            self.avance(1, 1, "")
            reste = self.non_posees(d, self.m)
            self.dire((f"C'est fait : {n} nouvelles voix françaises posées et relues. Lance le jeu, bon jeu !" if n
                       else "Le doublage français était déjà installé. Rien à faire.") + reste, ORANGE if reste else "#8dffb0")
        self.en_fond(t)

    def retour(self):
        d = self.dossier.get()
        if not d or not messagebox.askyesno("Retour arrière", "Remettre les voix d'origine (anglais) à partir de ta sauvegarde ?"):
            return

        def t():
            n = moteur.retour_arriere(d, self.m, self.avance)
            self.dire(f"Retour arrière fait : {n} voix d'origine remises et relues. Ta sauvegarde est gardée.", "#8dffb0")
        self.en_fond(t)

    def jouer(self):
        wav = os.path.join(RES, "musique.wav")
        if self.son and os.path.isfile(wav):
            winsound.PlaySound(wav, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_LOOP)
        else:
            winsound.PlaySound(None, 0)

    def musique(self):
        self.son = not self.son
        self.b_musique.configure(text="♪  MUSIQUE : OUI" if self.son else "♪  MUSIQUE : NON")
        self.jouer()

    def quitter(self):
        if self.occupe and not messagebox.askyesno("Quitter", "Une opération est en cours. Quitter quand même ?"):
            return
        winsound.PlaySound(None, 0)
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    Setup(root)
    root.mainloop()

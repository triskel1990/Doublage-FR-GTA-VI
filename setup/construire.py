"""Construit dist/Setup-Doublage-FR-GTA-VI.exe : manifeste + paquet relus depuis les listes à jour, musique, exe.
python construire.py   (jeu fermé ; relancer après chaque nouvelle install de doublage)"""
import os, subprocess, sys
ICI = os.path.dirname(os.path.abspath(__file__)); os.chdir(ICI)
if "--exe-seul" not in sys.argv:  # --exe-seul : garde la photo du jeu déjà prise (build\manifeste.json)
    subprocess.run([sys.executable, "construire_manifeste.py"], check=True)
subprocess.run([sys.executable, "composer_musique.py", r"build\musique.wav"], check=True)  # musique originale (pas Justice)
subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--onefile", "--windowed", "--clean",
                "--name", "Setup-Doublage-FR-GTA-VI", "--version-file", os.path.join(ICI, "version.txt"), "--icon", os.path.join(ICI, "icone.ico"),
                "--add-data", os.path.join(ICI, "icone.ico") + ";.",
                "--workpath", r"build\pyi", "--specpath", r"build\pyi", "--distpath", "dist",
                "--add-data", os.path.join(ICI, r"build\manifeste.json") + ";.",
                "--add-data", os.path.join(ICI, r"build\voix-fr.zst") + ";.",
                "--add-data", os.path.join(ICI, r"build\musique.wav") + ";.",
                "setup_vf.py"], check=True)
print("exe :", os.path.join(ICI, "dist", "Setup-Doublage-FR-GTA-VI.exe"))
# signature gratuite « maison » (certificat CN=The king 3 - Congolais RDC du compte Windows, créé le 2026-12-14)
SIGNTOOL = r"C:\Program Files (x86)\Windows Kits\10\bin\10.0.26100.0\x64\signtool.exe"
subprocess.run([SIGNTOOL, "sign", "/n", "The king 3 - Congolais RDC", "/s", "My", "/fd", "SHA256",
                "/d", "Setup doublage FR GTA VI - The king 3 - Congolais RDC",
                os.path.join(ICI, "dist", "Setup-Doublage-FR-GTA-VI.exe")], check=True)

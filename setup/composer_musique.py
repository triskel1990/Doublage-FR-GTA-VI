"""Musique ORIGINALE du setup (remplace le morceau de Justice, protégé) : synthwave « coucher de soleil »,
composée ici note par note (104 BPM, ré mineur : Dm9 - Bbmaj7 - Gm7 - A7sus4, arpège + basse + nappe + batterie).
python composer_musique.py [sortie.wav]   -> build/musique.wav (32 kHz stéréo 16 bits, boucle propre)"""
import sys, wave
import numpy as np

SR, BPM = 32000, 104
TEMPS = 60 / BPM  # une noire
MESURE = 4 * TEMPS
rng = np.random.default_rng(1990)

# accords (notes MIDI) et basse de chaque mesure ; 4 mesures qui tournent
ACCORDS = [[62, 65, 69, 72, 76], [58, 62, 65, 69, 74], [55, 58, 62, 65, 70], [57, 62, 64, 67, 69]]
BASSES = [38, 34, 31, 33]
# mélodie de l'arpège (index dans l'accord) sur 16 doubles-croches
MOTIF = [0, 2, 4, 2, 1, 3, 4, 3, 0, 2, 3, 4, 2, 1, 3, 2]


def hz(n):
    return 440 * 2 ** ((n - 69) / 12)


def enveloppe(n, a, r):
    e = np.ones(n)
    na, nr = int(a * SR), int(r * SR)
    if na:
        e[:na] = np.linspace(0, 1, na)
    if nr:
        e[-nr:] *= np.linspace(1, 0, nr)
    return e


def scie(f, n, desacc=0.0):
    t = np.arange(n) / SR
    return sum(2 * ((t * f * (1 + d)) % 1) - 1 for d in (-desacc, 0, desacc)) / 3


def passe_bas(x, fc):
    """Passe-bas à sinus fenêtré (adoucit les aigus des scies), numpy seul."""
    k = np.arange(-31, 32)
    h = np.sinc(2 * fc / SR * k) * np.hamming(len(k))
    return np.convolve(x, h / h.sum(), mode="same")


def piste(nb_mesures):
    n = int(nb_mesures * MESURE * SR)
    g, d = np.zeros(n), np.zeros(n)

    def poser(son, debut, pan=0.0, vol=1.0):
        i = int(debut * SR); j = min(n, i + len(son))
        g[i:j] += son[:j - i] * vol * (1 - pan)
        d[i:j] += son[:j - i] * vol * (1 + pan)

    for m in range(nb_mesures):
        acc, b, t0 = ACCORDS[m % 4], BASSES[m % 4], m * MESURE
        # nappe : scies désaccordées, attaque lente
        nn = int(MESURE * SR)
        nappe = sum(scie(hz(x), nn, 0.004) for x in acc[:4]) / 4 * enveloppe(nn, 0.6, 0.5)
        poser(nappe, t0, -0.3, 0.16); poser(nappe, t0, 0.3, 0.16)
        # arpège : carré pincé en doubles-croches, à partir de la mesure 4
        if m >= 4:
            for k, idx in enumerate(MOTIF):
                nn = int(TEMPS / 4 * SR * 0.9)
                t = np.arange(nn) / SR
                note = np.sign(np.sin(2 * np.pi * hz(acc[idx] + 12) * t)) * np.exp(-t * 9)
                poser(note, t0 + k * TEMPS / 4, 0.4 if k % 2 else -0.4, 0.09)
        # basse : croches sur la fondamentale, octave une fois sur quatre
        if m >= 2:
            for k in range(8):
                nn = int(TEMPS / 2 * SR * 0.85)
                note = scie(hz(b + (12 if k % 4 == 3 else 0)), nn) * enveloppe(nn, 0.005, 0.05)
                poser(note, t0 + k * TEMPS / 2, 0, 0.22)
        # batterie à partir de la mesure 8 : grosse caisse 1 et 3, caisse claire 2 et 4, charleston en croches
        if m >= 8:
            for k in range(4):
                tk = t0 + k * TEMPS
                if k % 2 == 0:
                    nn = int(0.35 * SR); t = np.arange(nn) / SR
                    kick = np.sin(2 * np.pi * (45 * t + 90 / 18 * (1 - np.exp(-t * 18)))) * np.exp(-t * 7)
                    poser(kick, tk, 0, 0.55)
                else:
                    nn = int(0.25 * SR); t = np.arange(nn) / SR
                    snare = (rng.standard_normal(nn) * 0.7 + np.sin(2 * np.pi * 190 * t) * 0.5) * np.exp(-t * 16)
                    poser(snare, tk, 0, 0.28)
            for k in range(8):
                nn = int(0.05 * SR)
                hat = np.diff(rng.standard_normal(nn + 1)) * np.exp(-np.arange(nn) / SR * 80)
                poser(hat, t0 + k * TEMPS / 2, 0.2, 0.05 if k % 2 else 0.035)
    return g, d


def main():
    sortie = sys.argv[1] if len(sys.argv) > 1 else "build/musique.wav"
    g, d = piste(32)
    g, d = passe_bas(g, 6500), passe_bas(d, 6500)
    # écho léger (3/8 de temps) pour l'ambiance
    r = int(TEMPS * 0.75 * SR)
    g[r:] += 0.25 * d[:-r]; d[r:] += 0.25 * g[:-r]
    m = np.stack([g, d], 1)
    m = np.tanh(m / np.abs(m).max() * 1.4) * 0.85  # compresse doucement, jamais de saturation
    assert np.abs(m).max() <= 1
    with wave.open(sortie, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((m * 32767).astype("<i2").tobytes())
    print(f"{sortie} : {len(g) / SR:.0f} s")


if __name__ == "__main__":
    main()

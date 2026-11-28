#!/usr/bin/env python3
"""
Fabrique la banque de SFX du pack (asset-library/sfx) par synthèse.

Les 13 sons sont calculés ici, à partir de sinus, de bruit et de filtres : aucun
enregistrement, aucun échantillon venu d'ailleurs. Ils appartiennent donc au pack et
se redistribuent avec lui. Le script n'utilise que la bibliothèque standard de Python
et donne toujours les mêmes fichiers (hasard à graine fixe).

Usage :
    python scripts/make-sfx.py                 # refait les 13 sons
    python scripts/make-sfx.py pop ding        # seulement ceux-là
    python scripts/make-sfx.py --out dossier   # ailleurs que dans asset-library/sfx

Après toute modification : python scripts/measure-sfx.py, et reporter les volumes
dans asset-library/sfx/README.md.
"""
import argparse, math, os, random, struct, sys, wave

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SR = 44100
PI = math.pi
TAU = 2 * math.pi


# ---------------------------------------------------------------------------
# Briques de base
# ---------------------------------------------------------------------------
def ns(sec):
    return int(round(sec * SR))


def silence(sec):
    return [0.0] * ns(sec)


def white(count, rng):
    return [rng.uniform(-1.0, 1.0) for _ in range(count)]


def add(dst, src, at=0.0, gain=1.0):
    """Ajoute src dans dst à l'instant `at` (secondes), en allongeant dst au besoin."""
    start = ns(at)
    need = start + len(src) - len(dst)
    if need > 0:
        dst.extend([0.0] * need)
    for i, v in enumerate(src):
        dst[start + i] += v * gain
    return dst


def biquad(x, kind, f0, q=0.7071):
    """Filtre du second ordre (formules RBJ) : 'lp', 'hp' ou 'bp' (pic à 0 dB)."""
    w = TAU * min(f0, SR * 0.45) / SR
    cw, alpha = math.cos(w), math.sin(w) / (2 * q)
    if kind == "lp":
        b0, b1, b2 = (1 - cw) / 2, 1 - cw, (1 - cw) / 2
    elif kind == "hp":
        b0, b1, b2 = (1 + cw) / 2, -(1 + cw), (1 + cw) / 2
    else:
        b0, b1, b2 = alpha, 0.0, -alpha
    a0, a1, a2 = 1 + alpha, -2 * cw, 1 - alpha
    b0, b1, b2, a1, a2 = b0 / a0, b1 / a0, b2 / a0, a1 / a0, a2 / a0
    out, z1, z2 = [], 0.0, 0.0
    for v in x:
        y = b0 * v + z1
        z1 = b1 * v - a1 * y + z2
        z2 = b2 * v - a2 * y
        out.append(y)
    return out


def sweep(x, fc, q=1.0, mode="bp"):
    """Filtre à fréquence mobile (variable d'état, suréchantillonné 2×).
    fc : fonction du temps en secondes -> Hz."""
    low = band = 0.0
    damp = 1.0 / q
    out = []
    for i, v in enumerate(x):
        f = 2 * math.sin(PI * min(fc(i / SR), 9000.0) / (2 * SR))
        for _ in range(2):
            low += f * band
            high = v - low - damp * band
            band += f * high
        out.append(band if mode == "bp" else low if mode == "lp" else high)
    return out


def ping(freq, tau, dur=None, phase=0.0):
    """Sinus amorti : une résonance frappée."""
    dur = dur or tau * 7
    return [math.sin(TAU * freq * i / SR + phase) * math.exp(-i / (tau * SR)) for i in range(ns(dur))]


def burst(dur, tau, rng, hp=None, lp=None):
    """Petit paquet de bruit qui s'éteint : l'attaque d'un clic."""
    x = [v * math.exp(-i / (tau * SR)) for i, v in enumerate(white(ns(dur), rng))]
    if hp:
        x = biquad(x, "hp", hp)
    if lp:
        x = biquad(x, "lp", lp)
    return x


def fade(x, t_in=0.002, t_out=0.01):
    a, b = max(1, ns(t_in)), max(1, ns(t_out))
    n = len(x)
    for i in range(min(a, n)):
        x[i] *= i / a
    for i in range(min(b, n)):
        x[n - 1 - i] *= i / b
    return x


def normalize(x, peak_db):
    top = max((abs(v) for v in x), default=0.0)
    if top > 0:
        g = (10 ** (peak_db / 20)) / top
        x = [v * g for v in x]
    return x


def no_dc(x):
    """Retire la composante continue (et l'infra-grave) d'un son fait de clics."""
    return biquad(x, "hp", 35)


def soft(x, drive=1.0):
    """Saturation douce : épaissit sans écrêter."""
    return [math.tanh(v * drive) for v in x]


def reverb(x, tail=1.0, room=0.78, damp=0.35, wet=0.25):
    """Petite réverbération (peignes amortis en parallèle + passe-tout)."""
    src = x + [0.0] * ns(tail)
    combs = [(1116, 0.0), (1277, 0.0), (1422, 0.0), (1557, 0.0), (1617, 0.0)]
    bufs = [[0.0] * d for d, _ in combs]
    idx = [0] * len(combs)
    store = [0.0] * len(combs)
    aps = [556, 441, 225]
    abuf = [[0.0] * d for d in aps]
    aidx = [0] * len(aps)
    out = []
    for v in src:
        acc = 0.0
        for k in range(len(bufs)):
            b = bufs[k]
            j = idx[k]
            y = b[j]
            store[k] = y * (1 - damp) + store[k] * damp
            b[j] = v + store[k] * room
            idx[k] = j + 1 if j + 1 < len(b) else 0
            acc += y
        acc *= 0.2
        for k in range(len(abuf)):
            b = abuf[k]
            j = aidx[k]
            y = b[j]
            b[j] = acc + y * 0.5
            aidx[k] = j + 1 if j + 1 < len(b) else 0
            acc = y - acc
        out.append(v * (1 - wet) + acc * wet)
    return out


def write_wav(path, x):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(b"".join(struct.pack("<h", max(-32767, min(32767, int(round(v * 32767))))) for v in x))


# ---------------------------------------------------------------------------
# Les 13 sons
# ---------------------------------------------------------------------------
def make_click(rng):
    """Clic sec d'interface : une attaque de bruit, une résonance courte, un petit corps."""
    x = silence(0.12)
    add(x, burst(0.006, 0.0012, rng, hp=1800), 0.0, 1.0)
    add(x, ping(2300, 0.004), 0.0003, 0.6)
    add(x, ping(4100, 0.0025), 0.0003, 0.4)
    add(x, ping(420, 0.004), 0.0005, 0.1)
    return normalize(fade(no_dc(x), 0.0002, 0.02), -6)


def make_pop(rng):
    """Pop rond : un sinus qui descend très vite puis s'éteint."""
    dur = 0.34
    x, ph = [], 0.0
    for i in range(ns(dur)):
        t = i / SR
        f = 540 + 900 * math.exp(-t / 0.010)
        ph += TAU * f / SR
        env = min(1.0, t / 0.0012) * math.exp(-t / 0.045)
        x.append((math.sin(ph) + 0.28 * math.sin(2 * ph) + 0.08 * math.sin(3 * ph)) * env)
    add(x, burst(0.004, 0.0009, rng, hp=2500), 0.0, 0.3)
    return normalize(fade(x, 0.0003, 0.03), -3)


def bell(partials, dur):
    x = silence(dur)
    for freq, gain, tau in partials:
        add(x, ping(freq, tau, dur), 0.0, gain)
    return x


def make_ding(rng):
    """Ding clair : une lame de métal frappée (partiels inharmoniques), légère salle."""
    f0 = 1975.53
    x = bell([(f0, 1.0, 0.24), (f0 * 2.756, 0.3, 0.12), (f0 * 5.404, 0.06, 0.05)], 0.75)
    add(x, burst(0.004, 0.001, rng, hp=3000), 0.0, 0.22)
    x = reverb(fade(x, 0.0005, 0.05), tail=0.12, room=0.62, damp=0.3, wet=0.14)
    return normalize(fade(x, 0.0, 0.05), -3)


def make_ding_synth(rng):
    """Ding « tech » : deux notes pures qui montent, comme une notification d'app."""
    def note(freq, tau, dur):
        return [(math.sin(TAU * freq * i / SR) + 0.22 * math.sin(2 * TAU * freq * i / SR)
                 + 0.07 * math.sin(3 * TAU * freq * i / SR))
                * min(1.0, i / (0.004 * SR)) * math.exp(-i / (tau * SR)) for i in range(ns(dur))]
    x = silence(0.72)
    add(x, note(987.77, 0.11, 0.5), 0.0, 0.85)
    add(x, note(1318.51, 0.17, 0.62), 0.085, 1.0)
    return normalize(fade(x, 0.0005, 0.04), -3)


def make_whoosh(rng):
    """Balayage d'air : bruit filtré dont la fréquence monte puis retombe."""
    dur = 0.62
    def fc(t):
        u = t / dur
        return 160 * (1500 / 160) ** (u / 0.55) if u < 0.55 else 1500 * (380 / 1500) ** ((u - 0.55) / 0.45)
    def env(t):
        return math.sin(PI * min(1.0, t / dur)) ** 2.4
    src = white(ns(dur), rng)
    air = sweep(src, fc, q=2.2)
    veil = biquad(biquad(biquad(src, "hp", 250), "lp", 2400), "lp", 2400)
    body = biquad(white(ns(dur), rng), "lp", 300)
    x = [(a + 0.35 * v + 0.9 * b) * env(i / SR) for i, (a, v, b) in enumerate(zip(air, veil, body))]
    return normalize(fade(x, 0.01, 0.03), -3)


def make_whoosh_2(rng):
    """Balayage plus vif et plus clair : montée rapide, queue plus longue."""
    dur = 0.6
    def fc(t):
        u = t / dur
        return 420 * (2600 / 420) ** (u / 0.33) if u < 0.33 else 2600 * (700 / 2600) ** ((u - 0.33) / 0.67)
    def env(t):
        u = t / dur
        return (u / 0.33) ** 2 if u < 0.33 else max(0.0, 1 - (u - 0.33) / 0.67) ** 1.7
    src = white(ns(dur), rng)
    lo = sweep(src, fc, q=2.4)
    hi = sweep(src, lambda t: fc(t) * 1.5, q=1.8)
    veil = biquad(biquad(biquad(src, "hp", 600), "lp", 3600), "lp", 3600)
    low = biquad(white(ns(dur), rng), "lp", 320)
    x = [(a + 0.25 * b + 0.3 * v + 0.7 * w) * env(i / SR) for i, (a, b, v, w) in enumerate(zip(lo, hi, veil, low))]
    return normalize(fade(x, 0.006, 0.03), -3)


def make_impact(rng):
    """Impact grave : un coup sourd qui descend, du corps dans le médium (audible
    sur un téléphone), une attaque nette et une queue de salle."""
    dur = 1.5
    sub, ph = [], 0.0
    for i in range(ns(dur)):
        t = i / SR
        f = 40 + 75 * math.exp(-t / 0.055)
        ph += TAU * f / SR
        sub.append(math.sin(ph) * math.exp(-t / 0.42))
    sub = soft(sub, 2.2)
    x = silence(dur)
    add(x, sub, 0.0, 0.6)
    add(x, ping(98, 0.3, dur), 0.0, 0.45)
    add(x, ping(147, 0.22, dur), 0.0, 0.42)
    add(x, ping(196, 0.16, dur), 0.0, 0.3)
    add(x, biquad(burst(1.1, 0.27, rng, lp=750), "hp", 150), 0.0, 2.0)
    add(x, biquad(burst(0.12, 0.022, rng), "bp", 1900, 0.8), 0.0, 0.7)
    x = reverb(fade(x, 0.0005, 0.1), tail=1.0, room=0.86, damp=0.55, wet=0.22)
    x = biquad(x, "hp", 28)
    return normalize(fade(x, 0.0005, 0.35), -2)


def make_riser(rng):
    """Montée : le bruit s'éclaircit et grossit pendant 3,6 s, une note monte dessous,
    puis coupe nette. Le sommet est à la fin du fichier."""
    dur = 3.6
    def fc(t):
        return 180 * (2400 / 180) ** (t / dur)
    air = biquad(sweep(white(ns(dur), rng), fc, q=2.2), "lp", 5200)
    x, ph, trem = [], 0.0, 0.0
    for i in range(ns(dur)):
        t = i / SR
        u = t / dur
        level = 10 ** ((-38 + 38 * u ** 0.85) / 20)
        ph += TAU * (190 * 6 ** u) / SR
        trem += TAU * (4 + 13 * u * u) / SR
        tone = (math.sin(ph) + 0.3 * math.sin(2 * ph)) * (0.72 + 0.28 * math.sin(trem))
        x.append((air[i] + 0.55 * tone) * level)
    return normalize(fade(x, 0.05, 0.03), -3)


def make_buzzer(rng):
    """Buzzer d'erreur : deux notes graves presque voisines, qui frottent."""
    dur = 0.8
    x = silence(dur)
    for f0, gain in ((155.56, 1.0), (164.81, 0.85)):
        k = 1
        while f0 * k < 3600:
            amp = gain / k ** 0.8 * (1.0 if k % 2 else 0.6)
            for i in range(ns(dur)):
                x[i] += amp * math.sin(TAU * f0 * k * i / SR)
            k += 1
    x = biquad(soft([v * 0.35 for v in x], 1.6), "lp", 3000)
    hold = dur - 0.07
    x = [v * (min(1.0, (i / SR) / 0.008) if i / SR < hold else max(0.0, (dur - i / SR) / 0.07)) for i, v in enumerate(x)]
    return normalize(x, -3)


def make_cash(rng):
    """Caisse : deux claquements mécaniques, la clochette, quelques pièces qui tintent."""
    x = silence(1.45)
    for at, g in ((0.0, 0.8), (0.085, 1.0)):
        add(x, biquad(burst(0.02, 0.004, rng), "bp", 2200, 0.9), at, g * 0.9)
        add(x, ping(720, 0.012), at, g * 0.5)
    add(x, biquad(burst(0.09, 0.022, rng, lp=650), "hp", 130), 0.085, 1.6)
    f0 = 2637.02
    ring = bell([(f0, 1.0, 0.42), (f0 * 1.5, 0.55, 0.33), (f0 * 2.0, 0.45, 0.24), (f0 * 2.67, 0.2, 0.14)], 1.2)
    ring = [v * (0.86 + 0.14 * math.sin(TAU * 9 * i / SR)) for i, v in enumerate(ring)]
    add(x, ring, 0.17, 0.75)
    add(x, burst(0.004, 0.001, rng, hp=3500), 0.17, 0.3)
    for at in (0.31, 0.38, 0.47, 0.6):
        f = rng.uniform(4200, 6800)
        add(x, ping(f, 0.022), at, 0.2)
        add(x, ping(f * 1.47, 0.012), at, 0.1)
    x = reverb(fade(x, 0.0003, 0.2), tail=0.2, room=0.6, damp=0.25, wet=0.12)
    return normalize(fade(x, 0.0, 0.1), -3)


def make_shutter(rng):
    """Déclencheur d'appareil photo : clic, court glissement mécanique, clac plus grave."""
    x = silence(0.45)
    add(x, burst(0.03, 0.006, rng, hp=1000, lp=5200), 0.03, 0.75)
    add(x, ping(1500, 0.007), 0.03, 0.4)
    whirr = biquad(white(ns(0.1), rng), "bp", 2800, 1.0)
    whirr = [v * (0.55 + 0.45 * math.sin(TAU * 170 * i / SR)) * math.sin(PI * i / len(whirr)) ** 0.6 for i, v in enumerate(whirr)]
    add(x, whirr, 0.035, 0.42)
    add(x, burst(0.05, 0.011, rng, hp=600, lp=4500), 0.13, 1.0)
    add(x, ping(640, 0.012), 0.13, 0.26)
    add(x, ping(2500, 0.006), 0.13, 0.4)
    add(x, burst(0.02, 0.004, rng, hp=1500, lp=6000), 0.2, 0.3)
    return normalize(fade(no_dc(x), 0.001, 0.05), -3)


def keystroke(rng, heavy=False):
    k = silence(0.13)
    f = rng.uniform(1500, 2700)
    add(k, burst(0.004, 0.0009, rng, hp=1100, lp=7000), 0.0, 1.0)
    add(k, ping(f, 0.006), 0.0003, 0.6)
    add(k, ping(rng.uniform(170, 210) if heavy else rng.uniform(260, 360), 0.014 if heavy else 0.01), 0.0005,
        0.3 if heavy else 0.12)
    add(k, burst(0.003, 0.0007, rng, hp=2200), rng.uniform(0.055, 0.085), 0.2)
    return k


def make_typing(rng):
    """Frappe au clavier : environ 7 touches par seconde, irrégulières, avec des respirations."""
    dur = 6.4
    x = silence(dur)
    t, since_pause, until_pause = 0.12, 0, rng.randint(7, 13)
    while t < dur - 0.25:
        heavy = rng.random() < 0.14
        add(x, keystroke(rng, heavy), t, rng.uniform(0.55, 1.0) * (1.1 if heavy else 1.0))
        since_pause += 1
        if since_pause >= until_pause:
            t += rng.uniform(0.3, 0.5)
            since_pause, until_pause = 0, rng.randint(7, 13)
        else:
            t += rng.uniform(0.085, 0.18)
    return normalize(fade(no_dc(x[:ns(dur)]), 0.001, 0.05), -6)


def make_horloge(rng):
    """Tic-tac : quatre battements par seconde, deux hauteurs qui alternent. 10 s pile,
    pour boucler sans à-coup."""
    dur = 10.0
    x = silence(dur)
    def tick(freq, body):
        k = silence(0.12)
        add(k, burst(0.012, 0.0025, rng, hp=1400, lp=6000), 0.0, 0.8)
        add(k, ping(freq, 0.007), 0.0002, 0.7)
        add(k, ping(body, 0.02), 0.0004, 0.3)
        return k
    for i in range(int(dur * 4)):
        add(x, tick(2650, 430) if i % 2 == 0 else tick(1900, 380), i * 0.25 + 0.01, 1.0 if i % 2 == 0 else 0.8)
    return normalize(fade(no_dc(x[:ns(dur)]), 0.001, 0.02), -6)


SOUNDS = {
    "whoosh": (make_whoosh, 11),
    "whoosh-2": (make_whoosh_2, 12),
    "pop": (make_pop, 13),
    "click": (make_click, 14),
    "typing": (make_typing, 15),
    "shutter": (make_shutter, 16),
    "ding": (make_ding, 17),
    "ding-synth": (make_ding_synth, 18),
    "cash": (make_cash, 19),
    "impact": (make_impact, 20),
    "riser": (make_riser, 21),
    "buzzer": (make_buzzer, 22),
    "horloge": (make_horloge, 23),
}


def main():
    ap = argparse.ArgumentParser(description="Fabrique les SFX du pack par synthèse.")
    ap.add_argument("names", nargs="*", help="sons à refaire (défaut : tous)")
    ap.add_argument("--out", default=os.path.join(ROOT, "asset-library", "sfx"))
    args = ap.parse_args()
    unknown = [n for n in args.names if n not in SOUNDS]
    if unknown:
        sys.exit(f"Son inconnu : {', '.join(unknown)}. Connus : {', '.join(SOUNDS)}.")
    os.makedirs(args.out, exist_ok=True)
    for name in (args.names or SOUNDS):
        fn, seed = SOUNDS[name]
        x = fn(random.Random(seed))
        path = os.path.join(args.out, name + ".wav")
        write_wav(path, x)
        print(f"✓ {name}.wav  {len(x) / SR:.2f} s")


if __name__ == "__main__":
    main()

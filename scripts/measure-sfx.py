#!/usr/bin/env python3
"""
Mesure la banque de SFX (asset-library/sfx par défaut) et calcule le volume conseillé.

Pour chaque son : durée, zone active (du premier au dernier instant à moins de 30 dB
du pic, fenêtres de 10 ms), crête et RMS en dBFS (astats), M max en LUFS (ebur128,
fenêtre de 400 ms ; un son plus court est mesuré joué en boucle, pour mesurer le son
et non le silence qui l'entoure).

Volume conseillé (data-volume) = gain qui place le M max du son 15 dB sous une voix
à -19 LUFS — la règle du moteur : « SFX à -15 dB sous la voix maximum ». C'est un
maximum : on descend si le son se répète ou s'il couvre une syllabe.

Usage :
    python scripts/measure-sfx.py                 # tableau markdown
    python scripts/measure-sfx.py --json          # données brutes
    python scripts/measure-sfx.py --voice -19     # autre niveau de voix de référence
"""
import argparse, array, glob, json, math, os, re, subprocess, sys

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXTS = (".wav", ".mp3", ".flac", ".m4a", ".ogg")


def run(args):
    return subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace")


def measure(path, target_m):
    dur = float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                     "-of", "csv=p=0", path]).stdout.strip())
    st = run(["ffmpeg", "-hide_banner", "-nostdin", "-i", path, "-af",
              "astats=measure_perchannel=none", "-f", "null", "-"]).stderr
    overall = st[st.rfind("Overall"):] if "Overall" in st else st
    peak = float(re.search(r"Peak level dB:\s*(-?[\d.]+|-inf)", overall).group(1))
    rms = float(re.search(r"RMS level dB:\s*(-?[\d.]+|-inf)", overall).group(1))
    loop = ["-stream_loop", str(math.ceil(0.5 / max(dur, 0.01)))] if dur < 0.4 else []
    eb = run(["ffmpeg", "-hide_banner", "-nostdin", *loop, "-i", path, "-af",
              "ebur128=metadata=1,ametadata=print:key=lavfi.r128.M:file=-", "-f", "null", "-"]).stdout
    ms = [float(v) for v in re.findall(r"lavfi\.r128\.M=(-?[\d.]+)", eb) if float(v) > -120]
    m_max = max(ms) if ms else None
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", "8000", "-f", "s16le", "-"],
                         capture_output=True).stdout
    a = array.array("h")
    a.frombytes(raw[: len(raw) // 2 * 2])
    hop = 80
    lv = []
    for i in range(0, max(0, len(a) - hop), hop):
        r = math.sqrt(sum((x / 32768) ** 2 for x in a[i:i + hop]) / hop)
        lv.append(20 * math.log10(r) if r > 0 else -120.0)
    top = max(lv) if lv else -120.0
    act = [i for i, v in enumerate(lv) if v > top - 30]
    active = (round(act[0] * 0.01, 2), round((act[-1] + 1) * 0.01, 2)) if act else (0.0, round(dur, 2))
    volume = None if m_max is None else min(1.0, 10 ** ((target_m - m_max) / 20))
    return {"file": os.path.basename(path), "duration": round(dur, 2), "active": active,
            "peak_dbfs": round(peak, 1), "rms_dbfs": round(rms, 1),
            "m_max_lufs": None if m_max is None else round(m_max, 1),
            "looped": bool(loop), "volume": None if volume is None else round(volume, 2)}


def main():
    ap = argparse.ArgumentParser(description="Mesure la banque de SFX et calcule le volume conseillé.")
    ap.add_argument("folder", nargs="?", default=os.path.join(ROOT, "asset-library", "sfx"))
    ap.add_argument("--voice", type=float, default=-19.0, help="niveau de la voix en LUFS (défaut : -19)")
    ap.add_argument("--under", type=float, default=15.0, help="écart sous la voix en dB (défaut : 15)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    target = args.voice - args.under
    rows = [measure(p, target) for p in sorted(glob.glob(os.path.join(args.folder, "*")))
            if p.lower().endswith(EXTS)]
    if args.json:
        json.dump({"voice_lufs": args.voice, "target_m_lufs": target, "sounds": rows},
                  sys.stdout, ensure_ascii=False, indent=1)
        return
    print(f"Voix de référence {args.voice:g} LUFS, SFX à {args.under:g} dB dessous (M max cible {target:g} LUFS)\n")
    print("| Fichier | Durée | Zone active | Crête dBFS | RMS dBFS | M max LUFS | Volume conseillé |")
    print("| --- | --- | --- | --- | --- | --- | --- |")
    for r in rows:
        m = "—" if r["m_max_lufs"] is None else f"{r['m_max_lufs']:g}" + (" (boucle)" if r["looped"] else "")
        v = "—" if r["volume"] is None else f"{r['volume']:.2f}"
        print(f"| `{r['file']}` | {r['duration']:g} s | {r['active'][0]:g}–{r['active'][1]:g} s "
              f"| {r['peak_dbfs']:g} | {r['rms_dbfs']:g} | {m} | {v} |")


if __name__ == "__main__":
    main()

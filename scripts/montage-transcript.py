#!/usr/bin/env python3
"""
Transcript du MONTAGE à partir du transcript du rush et des coupes de la composition.

autoverify tire ses mots-sentinelles du transcript du montage (assets/transcript.json),
jamais de celui du rush : le rush contient les phrases coupées exprès. Ce script relit
les plans du A-roll dans index.html (<video … data-start, data-duration,
data-media-start>), garde les mots du rush qui tombent dans un plan, les recale sur la
timeline montée et écrit un transcript au format Scribe.

Usage :
    python scripts/montage-transcript.py video-projects/<slug>                 # rush auto
    python scripts/montage-transcript.py video-projects/<slug> --rush _work/take.json

Rush cherché par défaut, dans l'ordre : _work/<stem>.corrige.json (Scribe corrigé à la
main, quand une phrase dite deux fois a disparu du transcript complet), _work/<stem>.json
(Scribe de transcribe.py), transcript.json, _work/transcript.json, <stem>.words.json,
_work/<stem>.words.json — où <stem> est le nom de la vidéo des plans.

Plusieurs rushs parlés (A-roll en deux prises, par exemple) : chaque vidéo des plans
cherche son propre transcript ; une vidéo sans transcript (B-roll muet) est ignorée.
--rush et --text-from ne s'appliquent qu'à la vidéo principale (la plus utilisée).
"""
import argparse, json, os, re, sys

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

VIDEO_RE = re.compile(r"<video\b[^>]*>", re.I)
ATTR = lambda tag, name: (re.search(r'\b' + name + r'="([^"]*)"', tag) or [None, None])[1]


def segments(html):
    """Plans de chaque vidéo de la composition racine, la plus utilisée (A-roll) en premier."""
    tags = VIDEO_RE.findall(html)
    by_src = {}
    for t in tags:
        src = ATTR(t, "src")
        if src and ATTR(t, "data-start") and ATTR(t, "data-duration"):
            start, dur = float(ATTR(t, "data-start")), float(ATTR(t, "data-duration"))
            media = float(ATTR(t, "data-media-start") or 0)
            by_src.setdefault(src, []).append((start, dur, media))
    order = sorted(by_src, key=lambda k: -len(by_src[k]))
    return [(src, sorted(by_src[src])) for src in order]


def find_rush(proj, src, main):
    """Transcript du rush d'une vidéo ; les noms génériques ne valent que pour la principale."""
    stem = re.sub(r"_(1080|n|1080_n)$", "", os.path.splitext(os.path.basename(src))[0])
    stem = stem.split("_1080")[0]
    cands = [f"_work/{stem}.corrige.json", f"_work/{stem}.json"]
    if main:
        cands += ["transcript.json", "_work/transcript.json"]
    cands += [f"{stem}.words.json", f"_work/{stem}.words.json"]
    for cand in cands:
        if os.path.isfile(os.path.join(proj, cand)):
            return cand
    return None


def load_words(path):
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    words = data if isinstance(data, list) else data.get("words", [])
    out = []
    for w in words:
        if w.get("type", "word") != "word":
            continue
        text = str(w.get("text", w.get("word", ""))).strip()
        if text:
            out.append({"text": text, "start": float(w["start"]), "end": float(w["end"])})
    lang = None if isinstance(data, list) else (data.get("language_code") or data.get("language"))
    return out, lang


def main():
    ap = argparse.ArgumentParser(description="Transcript du montage (Scribe) depuis le rush et les coupes.")
    ap.add_argument("project", help="dossier du projet (video-projects/<slug>)")
    ap.add_argument("--rush", help="transcript du rush, relatif au projet ou absolu")
    ap.add_argument("--text-from", help="transcript du même rush dont on reprend l'orthographe "
                    "(noms propres corrigés), mot pour mot : même nombre de mots exigé")
    ap.add_argument("--out", default="assets/transcript.json", help="sortie, relative au projet")
    args = ap.parse_args()
    proj = os.path.abspath(args.project)

    with open(os.path.join(proj, "index.html"), encoding="utf-8") as fh:
        html = fh.read()
    plans = segments(html)
    if not plans:
        sys.exit("aucun plan vidéo (data-start / data-duration) dans index.html")

    sources = []  # (segs, words, chemin du transcript)
    lang = None
    for i, (src, segs) in enumerate(plans):
        main_src = i == 0
        rush = (args.rush if main_src else None) or find_rush(proj, src, main_src)
        if not rush:
            if main_src:
                sys.exit("transcript du rush introuvable : le donner avec --rush")
            print(f"{os.path.basename(src)} : pas de transcript, plans ignorés (B-roll muet ?)")
            continue
        rush_path = rush if os.path.isabs(rush) else os.path.join(proj, rush)
        words, rush_lang = load_words(rush_path)
        lang = lang or rush_lang
        if main_src and args.text_from:
            # Les timings viennent du rush aligné (transcribe.py), l'orthographe d'un
            # transcript corrigé à la main : mot pour mot, donc même découpage exigé.
            tf = args.text_from if os.path.isabs(args.text_from) else os.path.join(proj, args.text_from)
            spelled, _ = load_words(tf)
            if len(spelled) != len(words):
                sys.exit(f"--text-from : {len(spelled)} mots contre {len(words)} dans le rush, "
                         "impossible de reprendre l'orthographe mot pour mot")
            for w, s in zip(words, spelled):
                w["text"] = s["text"]
        sources.append((segs, words, rush_path))

    meta = {}
    try:
        with open(os.path.join(proj, "meta.json"), encoding="utf-8") as fh:
            meta = json.load(fh)
    except (OSError, ValueError):
        pass
    root = re.search(r'data-composition-id="[^"]*"[^>]*data-duration="([\d.]+)"', html)
    duration = float(root.group(1)) if root else max(s + d for _, segs in plans for s, d, _ in segs)

    kept = []
    for segs, words, _ in sources:
        for start, dur, media in segs:
            for w in words:
                mid = (w["start"] + w["end"]) / 2
                if media <= mid < media + dur:
                    kept.append({"text": w["text"],
                                 "start": round(max(start, w["start"] - media + start), 3),
                                 "end": round(min(start + dur, w["end"] - media + start), 3),
                                 "type": "word", "speaker_id": "speaker_0"})
    kept.sort(key=lambda w: w["start"])
    out_words = []
    for i, w in enumerate(kept):
        if i and w["start"] > kept[i - 1]["end"]:
            out_words.append({"text": " ", "start": kept[i - 1]["end"], "end": w["start"],
                              "type": "spacing", "speaker_id": "speaker_0"})
        out_words.append(w)
    lang = meta.get("language") or lang or "fr"
    if lang and lang.lower() == "french":
        lang = "fr"
    rushes = ", ".join(os.path.relpath(p, proj).replace("\\", "/") for _, _, p in sources)
    n_plans = sum(len(segs) for segs, _, _ in sources)
    n_words = sum(len(words) for _, words, _ in sources)
    result = {
        "language_code": lang,
        "text": " ".join(w["text"] for w in kept),
        "words": out_words,
        "audio_duration_secs": duration,
        "transcription_source": "montage : " + rushes + f" recalé sur {n_plans} plans de index.html",
    }
    out = os.path.join(proj, args.out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    print(f"{os.path.basename(proj)} : {len(kept)}/{n_words} mots gardés sur {n_plans} plans, "
          f"{duration:g} s -> {os.path.relpath(out, proj)} (rush : {rushes})")


if __name__ == "__main__":
    main()

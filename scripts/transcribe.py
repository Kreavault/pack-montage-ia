#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
transcribe.py - Transcription de vidéos avec horodatage par mot via l'API Groq (Whisper).

Étapes :
  1. extraction de la piste audio avec FFmpeg (16 kHz, mono, FLAC) ;
  2. envoi à l'API Groq (modèle whisper-large-v3 par défaut, response_format
     verbose_json, timestamp_granularities word + segment) ;
  3. écriture de deux fichiers à côté de la vidéo (ou dans --out-dir) :
     - <nom>.words.json : les mots tels que Groq les renvoie ({word, start, end}),
       importable par HyperFrames (npx hyperframes transcribe <nom>.words.json) ;
     - <nom>.json : le même transcript au format ElevenLabs Scribe, celui que lisent
       les agents du pack (cut-silences, cut-mistakes, verify-cuts…) :
       {language_code, text, words:[{text, start, end, type, speaker_id}],
        audio_duration_secs}, type valant "word" ou "spacing".

Passe d'alignement (fichier Scribe seulement, portée de transcribe-whisper.mjs) :
Whisper étire les mots sur les pauses au lieu de laisser des trous, et
cut-silences ne voit alors aucun blanc. On détecte les vrais silences
(silencedetect, -30 dB, 0,2 s par défaut), on ramène les bords des mots sur la
parole réelle, on recale les attaques tardives, puis on reconstruit les entrées
"spacing". --no-align la désactive.

Cache : chaque extrait envoyé est identifié par l'empreinte SHA-256 de son audio
(FLAC encodé en mode bitexact, donc stable) et par les paramètres de la requête.
Une réponse déjà obtenue est relue dans .cache/transcribe/ : jamais deux appels
Groq pour le même extrait.

Un audio plus gros que --max-mb (24 Mo par défaut, la limite Groq étant de
25 Mo en offre gratuite) est découpé en morceaux de durée égale, transcrits
séparément puis fusionnés en décalant les timestamps.

Prérequis : Python 3.10+, le paquet "requests", FFmpeg (winget install
Gyan.FFmpeg) et la variable d'environnement GROQ_API_KEY (jamais affichée).

Exemples :
    python scripts/transcribe.py ma_video.mp4 --language fr
    python scripts/transcribe.py ma_video.mp4 --language fr --prompt "HyperFrames, Claude Code, Groq"
    python scripts/transcribe.py rendu.mp4 --model whisper-large-v3-turbo   # passes de vérification
    python scripts/transcribe.py clips/*.mp4 --out-dir transcriptions --keep-audio --verbose

Codes de sortie : 0 succès, 1 usage/configuration, 2 FFmpeg, 3 API Groq.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import email.utils
import glob
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

try:
    import requests
except ImportError:  # signalé dans main() pour garder le module importable (tests)
    requests = None  # type: ignore[assignment]

__version__ = "1.0.0"

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

GROQ_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
DEFAULT_MODEL = "whisper-large-v3"
DEFAULT_MAX_MB = 24.0
DEFAULT_TIMEOUT = 600.0
CONNECT_TIMEOUT = 30.0
MAX_ATTEMPTS = 5
RETRY_STATUSES = frozenset({429, 500, 502, 503, 504})
RETRY_AFTER_CAP = 120.0
MAX_SPLIT_DEPTH = 4
MB = 1_000_000  # Groq exprime sa limite en Mo décimaux : 24 Mo < 25 000 000 octets
SAMPLE_RATE = 16000
USER_AGENT = f"transcribe.py/{__version__} (python-requests)"
DEFAULT_CACHE_DIR = str(Path(__file__).resolve().parent.parent / ".cache" / "transcribe")
BRANDS_DIR = Path(__file__).resolve().parent.parent / "brands"
PROMPT_MAX_CHARS = 800  # Groq plafonne le prompt à 224 tokens
DEFAULT_SILENCE_DB = -30.0
DEFAULT_SILENCE_MIN = 0.2
SPEAKER = "speaker_0"

# Passe d'alignement (valeurs de transcribe-whisper.mjs, mesurées par le pack)
PHANTOM_MIN_SILENCE = 0.8  # un mot entièrement dans un silence de 0,8 s+ est un fantôme
PHANTOM_DUR = 0.1          # … ramené à 0,1 s collé à la parole qui suit
MIN_WORD_DUR = 0.02

# Groq renvoie le nom de la langue (« French ») ; Scribe attend un code.
LANGUAGE_CODES = {
    "french": "fr", "english": "en", "spanish": "es", "german": "de", "italian": "it",
    "portuguese": "pt", "dutch": "nl", "arabic": "ar", "japanese": "ja", "chinese": "zh",
}

# Compteurs de la session (affichés en fin de traitement)
STATS = {"calls": 0, "requests": 0, "cache_hits": 0}

EXIT_OK = 0
EXIT_USAGE = 1
EXIT_FFMPEG = 2
EXIT_API = 3

MISSING_KEY_MSG = (
    "la variable d'environnement GROQ_API_KEY est introuvable (ni dans l'environnement "
    "du processus, ni dans le registre Windows).\n"
    "  Pour la définir de façon permanente, au choix :\n"
    "    - Paramètres Windows > Système > Informations système > Paramètres système avancés\n"
    "      > Variables d'environnement > Nouvelle... (variables utilisateur) ;\n"
    "    - ou dans un terminal : setx GROQ_API_KEY \"votre_cle\"\n"
    "  Puis fermez et rouvrez le terminal : une fenêtre déjà ouverte ne voit pas la nouvelle variable."
)

MISSING_FFMPEG_MSG = (
    "FFmpeg est introuvable (PATH, FFMPEG_PATH / FFMPEG_DIR, WinGet Links et Packages, C:\\ffmpeg\\bin).\n"
    "  Installez-le avec : winget install Gyan.FFmpeg\n"
    "  puis fermez et rouvrez le terminal pour que le PATH mis à jour soit pris en compte."
)

_NO_AUDIO_RE = re.compile(r"matches no streams|does not contain any stream", re.IGNORECASE)
_DURATION_RE = re.compile(r"Duration:\s*(\d+):(\d\d):(\d\d(?:\.\d+)?)")
_LANG_RE = re.compile(r"^[A-Za-z]{2}$")


# ---------------------------------------------------------------------------
# Erreurs et affichage
# ---------------------------------------------------------------------------


class TranscribeError(Exception):
    """Erreur attendue, avec le code de sortie associé."""

    def __init__(self, message: str, code: int = EXIT_USAGE) -> None:
        super().__init__(message)
        self.code = code


_VERBOSE = False


def info(message: str) -> None:
    print(message, flush=True)


def debug(message: str) -> None:
    if _VERBOSE:
        print("    " + message, flush=True)


def warn(message: str) -> None:
    print("  Attention : " + message, file=sys.stderr, flush=True)


def error(message: str) -> None:
    print("Erreur : " + message, file=sys.stderr, flush=True)


def configure_stdio() -> None:
    """Force l'UTF-8 sur la console (accents) sans jamais échouer."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except (ValueError, OSError):
                pass


def fmt_size(num_bytes: float) -> str:
    return f"{num_bytes / MB:.1f}".replace(".", ",") + " Mo"


def fmt_duration(seconds: float | None) -> str:
    if seconds is None:
        return "durée inconnue"
    total = int(round(seconds))
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


# ---------------------------------------------------------------------------
# Fonctions pures (sans E/S) : testables en important le module
# ---------------------------------------------------------------------------


def _to_float(value: Any) -> float | None:
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def chunk_count(size_bytes: int, max_bytes: int) -> int:
    """Nombre de morceaux nécessaires pour que chacun pèse au plus max_bytes."""
    if max_bytes <= 0:
        raise ValueError("max_bytes doit être strictement positif")
    return max(1, math.ceil(size_bytes / max_bytes))


def plan_chunks(duration: float, n_chunks: int) -> list[tuple[float, float]]:
    """Découpe [0, duration] en n_chunks intervalles (début, longueur) de durée égale.

    Le dernier intervalle absorbe l'arrondi pour couvrir exactement la durée totale.
    """
    if duration is None or duration <= 0:
        raise ValueError("la durée doit être strictement positive")
    count = max(1, int(n_chunks))
    length = duration / count
    plan: list[tuple[float, float]] = []
    for index in range(count):
        start = index * length
        end = duration if index == count - 1 else (index + 1) * length
        plan.append((start, end - start))
    return plan


def offset_words(words: list[dict], offset: float) -> list[dict]:
    """Retourne une copie des mots avec les timestamps décalés de `offset` secondes."""
    return [
        {"word": w["word"], "start": w["start"] + offset, "end": w["end"] + offset}
        for w in words
    ]


def offset_segments(segments: list[dict], offset: float) -> list[dict]:
    """Retourne une copie des segments avec les timestamps décalés de `offset` secondes."""
    return [
        {
            "id": s.get("id", index),
            "start": s["start"] + offset,
            "end": s["end"] + offset,
            "text": s.get("text", ""),
        }
        for index, s in enumerate(segments)
    ]


def words_from_segments(segments: list[dict]) -> list[dict]:
    """Approxime des timestamps par mot en répartissant linéairement chaque segment."""
    words: list[dict] = []
    for segment in segments:
        tokens = str(segment.get("text", "")).split()
        if not tokens:
            continue
        start = float(segment["start"])
        span = max(float(segment["end"]) - start, 0.0)
        step = span / len(tokens)
        for index, token in enumerate(tokens):
            words.append({"word": token, "start": start + index * step, "end": start + (index + 1) * step})
    return words


def normalize_response(payload: dict) -> dict:
    """Extrait texte, mots, segments, langue et durée d'une réponse verbose_json de Groq.

    Si la clé "words" est absente (mais pas si elle est vide), les mots sont
    approximés à partir des segments et "approximated" vaut True.
    """
    text = str(payload.get("text") or "").strip()

    segments: list[dict] = []
    raw_segments = payload.get("segments")
    if isinstance(raw_segments, list):
        for index, seg in enumerate(raw_segments):
            if not isinstance(seg, dict):
                continue
            start, end = _to_float(seg.get("start")), _to_float(seg.get("end"))
            if start is None or end is None:
                continue
            seg_id = seg.get("id")
            segments.append(
                {
                    "id": seg_id if isinstance(seg_id, int) else index,
                    "start": start,
                    "end": end,
                    "text": str(seg.get("text") or "").strip(),
                }
            )

    words: list[dict] = []
    approximated = False
    raw_words = payload.get("words")
    if isinstance(raw_words, list):
        for item in raw_words:
            if not isinstance(item, dict):
                continue
            token = item.get("word")
            if token is None:
                token = item.get("text")
            token = str(token or "").strip()
            start, end = _to_float(item.get("start")), _to_float(item.get("end"))
            if not token or start is None or end is None:
                continue
            words.append({"word": token, "start": start, "end": end})
    elif segments:
        words = words_from_segments(segments)
        approximated = True

    language = payload.get("language")
    return {
        "text": text,
        "words": words,
        "segments": segments,
        "language": str(language) if language else None,
        "duration": _to_float(payload.get("duration")),
        "approximated": approximated,
    }


def merge_results(parts: list[dict]) -> dict:
    """Fusionne des résultats (déjà décalés) : texte concaténé, mots triés, segments renumérotés."""
    texts: list[str] = []
    words: list[dict] = []
    segments: list[dict] = []
    language: str | None = None
    durations: list[float | None] = []
    approximated = False
    for part in parts:
        text = str(part.get("text") or "").strip()
        if text:
            texts.append(text)
        words.extend(part.get("words") or [])
        segments.extend(part.get("segments") or [])
        if language is None and part.get("language"):
            language = str(part["language"])
        durations.append(part.get("duration"))
        approximated = approximated or bool(part.get("approximated"))

    words = sorted(words, key=lambda w: (w["start"], w["end"]))
    segments = sorted(segments, key=lambda s: (s["start"], s["end"]))
    segments = [
        {"id": index, "start": s["start"], "end": s["end"], "text": s.get("text", "")}
        for index, s in enumerate(segments)
    ]
    duration: float | None = None
    if durations and all(d is not None for d in durations):
        duration = float(sum(d for d in durations if d is not None))
    return {
        "text": " ".join(texts),
        "words": words,
        "segments": segments,
        "language": language,
        "duration": duration,
        "approximated": approximated,
    }


def parse_retry_after(value: Any, now: _dt.datetime | None = None) -> float | None:
    """Interprète un en-tête Retry-After (secondes ou date HTTP) en secondes d'attente."""
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    seconds = _to_float(text)
    if seconds is not None:
        return max(0.0, seconds)
    try:
        when = email.utils.parsedate_to_datetime(text)
    except (TypeError, ValueError, IndexError):
        return None
    if when is None:
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=_dt.timezone.utc)
    current = now or _dt.datetime.now(_dt.timezone.utc)
    return max(0.0, (when - current).total_seconds())


def backoff_delay(attempt: int, retry_after: Any = None) -> float:
    """Délai avant la tentative suivante : 2, 4, 8, 16 s, ou Retry-After s'il est plus long, plafonné."""
    delay = float(2 ** max(1, attempt))
    parsed = parse_retry_after(retry_after)
    if parsed is not None:
        delay = max(delay, parsed)
    return min(delay, RETRY_AFTER_CAP)


def parse_ffmpeg_duration(text: str) -> float | None:
    """Lit la ligne 'Duration: HH:MM:SS.ms' de la sortie de ffmpeg -i."""
    match = _DURATION_RE.search(text or "")
    if not match:
        return None
    hours, minutes, seconds = match.groups()
    return int(hours) * 3600 + int(minutes) * 60 + float(seconds)


def round_floats(obj: Any, ndigits: int = 3) -> Any:
    """Arrondit récursivement tous les flottants d'une structure JSON."""
    if isinstance(obj, float):
        return round(obj, ndigits)
    if isinstance(obj, dict):
        return {key: round_floats(value, ndigits) for key, value in obj.items()}
    if isinstance(obj, list):
        return [round_floats(value, ndigits) for value in obj]
    return obj


def expand_inputs(patterns: list[str]) -> tuple[list[str], list[str]]:
    """Développe les jokers (utile sous cmd/PowerShell). Retourne (fichiers, motifs sans résultat)."""
    files: list[str] = []
    missing: list[str] = []
    for pattern in patterns:
        if any(ch in pattern for ch in "*?["):
            matches = sorted(glob.glob(pattern))
            if matches:
                files.extend(matches)
            else:
                missing.append(pattern)
        else:
            files.append(pattern)
    return files, missing


_NAMES_RE = re.compile(r"\s*-\s*Noms propres[^:]*:\s*(.*)")
_EXACT_RE = re.compile(r"\s*-\s*Nom exact[^:]*:\s*([^(]+?)\s*(?:\((.*)\))?\s*$")
_FIX_MIN_LEN = 6        # correction approchée : noms d'un seul mot, 6 lettres au moins
_FIX_MIN_RATIO = 0.85


def parse_brand_terms(text: str) -> tuple[list[str], dict[str, str]]:
    """Noms propres d'un brand.md et graphies fautives connues.

    Lit « - Noms propres … : a, b, c » (avec ses lignes de suite indentées) et
    « - Nom exact … : X (jamais « Y », « Z ») ». Renvoie (noms, {graphie fautive: nom}).
    """
    names: list[str] = []
    fixes: dict[str, str] = {}
    lines = (text or "").splitlines()
    for i, line in enumerate(lines):
        m = _NAMES_RE.match(line)
        if m:
            chunk = m.group(1)
            j = i + 1
            while j < len(lines) and lines[j][:1] in (" ", "\t") and not lines[j].lstrip().startswith("- "):
                chunk += " " + lines[j].strip()
                j += 1
            for part in chunk.split(","):
                name = part.strip().rstrip(".").strip()
                if name and not name.startswith("<") and name not in names:
                    names.append(name)
            continue
        m = _EXACT_RE.match(line)
        if m:
            exact = m.group(1).strip()
            if exact and not exact.startswith("<"):
                if exact not in names:
                    names.insert(0, exact)
                for wrong in re.findall(r"«\s*([^»]+?)\s*»", m.group(2) or ""):
                    fixes[wrong.lower()] = exact
    return names, fixes


def brand_prompt(user_prompt: str | None, names: list[str]) -> str | None:
    """Le prompt envoyé à Groq : celui de l'utilisateur, puis les noms propres de la marque."""
    parts = [p for p in (user_prompt, ", ".join(names)) if p]
    prompt = ". ".join(parts)
    return prompt[:PROMPT_MAX_CHARS] or None


def fix_token(token: str, names: list[str], fixes: dict[str, str]) -> str:
    """Corrige un mot si c'est une graphie connue ou très proche d'un nom propre de la marque."""
    import difflib

    m = re.match(r"^(\W*)(.*?)(\W*)$", token, re.S)
    lead, core, tail = m.group(1), m.group(2), m.group(3)
    elided = re.match(r"^([A-Za-z]{1,2}['’])(.+)$", core)  # l'…, d'…, qu'…
    if elided:
        lead, core = lead + elided.group(1), elided.group(2)
    low = core.lower()
    if not low:
        return token
    if low in fixes:
        return lead + fixes[low] + tail
    for name in names:
        if " " in name:
            continue
        if low == name.lower():
            return lead + name + tail  # bonne orthographe, casse de la marque
        if len(name) >= _FIX_MIN_LEN and difflib.SequenceMatcher(None, low, name.lower()).ratio() >= _FIX_MIN_RATIO:
            return lead + name + tail
    return token


def apply_brand_fixes(merged: dict, names: list[str], fixes: dict[str, str]) -> int:
    """Corrige mots et texte en place ; renvoie le nombre de mots corrigés."""
    changed = 0
    for w in merged.get("words") or []:
        new = fix_token(w["word"], names, fixes)
        if new != w["word"]:
            w["word"] = new
            changed += 1
    merged["text"] = " ".join(fix_token(t, names, fixes) for t in str(merged.get("text") or "").split(" "))
    return changed


def find_project_brand(*paths: str | None) -> str | None:
    """La marque du projet : champ « brand » du premier meta.json trouvé en remontant."""
    for start in paths:
        if not start:
            continue
        cur = Path(start).resolve()
        if cur.is_file() or not cur.exists():
            cur = cur.parent
        for folder in (cur, *cur.parents):
            meta = folder / "meta.json"
            if meta.is_file():
                try:
                    brand = json.loads(meta.read_text(encoding="utf-8")).get("brand")
                except (OSError, ValueError, AttributeError):
                    brand = None
                if brand:
                    return str(brand)
                break
    return None


def language_code(value: str | None) -> str | None:
    """« French » ou « fr » -> « fr » ; une valeur inconnue est rendue en minuscules."""
    if not value:
        return None
    low = str(value).strip().lower()
    if _LANG_RE.match(low):
        return low
    return LANGUAGE_CODES.get(low, low)


_SIL_START_RE = re.compile(r"silence_start:\s*(-?[\d.]+)")
_SIL_END_RE = re.compile(r"silence_end:\s*(-?[\d.]+)")


def parse_silences(log: str) -> list[tuple[float, float]]:
    """Intervalles (début, fin) lus dans la sortie de silencedetect.

    Comme transcribe-whisper.mjs : un silence ouvert jusqu'à la fin du fichier
    (sans silence_end) est ignoré.
    """
    ranges: list[tuple[float, float]] = []
    open_start: float | None = None
    for line in (log or "").splitlines():
        s = _SIL_START_RE.search(line)
        if s:
            open_start = _to_float(s.group(1))
        e = _SIL_END_RE.search(line)
        if e and open_start is not None:
            end = _to_float(e.group(1))
            if end is not None and end > open_start:
                ranges.append((open_start, end))
            open_start = None
    return ranges


def align_words(spoken: list[dict], silences: list[tuple[float, float]]) -> list[dict]:
    """Ramène les bords des mots sur la parole réelle (port de transcribe-whisper.mjs 279-375).

    `spoken` : mots {text, start, end, ...}, modifiés en place et renvoyés.
    """
    # 1. Bords des mots tirés hors des silences ; un mot entièrement dans un long
    #    silence est un fantôme (Whisper a garé un mot étiré sur une pause) :
    #    rien n'y est audible, on le recolle contre la parole qui suit.
    for w in spoken:
        for s, e in silences:
            if w["end"] <= s or w["start"] >= e:
                continue
            if w["start"] >= s and w["end"] <= e:
                if e - s >= PHANTOM_MIN_SILENCE:
                    w["start"] = max(s, e - PHANTOM_DUR)
                    w["end"] = e
                break
            if w["start"] < s and w["end"] > e:
                w["end"] = s          # a avalé une pause entière : finit à son début
            elif s < w["end"] <= e:
                w["end"] = s          # la fin déborde dans le silence
            elif s <= w["start"] < e:
                w["start"] = e        # le début est dans le silence

    # 2. Attaque tardive : le début d'un mot revient au vrai début de parole. Ne fait
    #    qu'avancer un début, donc peut allonger un mot gardé, jamais en rogner un.
    for i, w in enumerate(spoken):
        floor = spoken[i - 1]["end"] if i > 0 else 0.0
        onset = None
        for _s, e in silences:
            if floor <= e <= w["start"] and (onset is None or e > onset):
                onset = e
        if onset is not None and onset < w["start"]:
            w["start"] = max(floor, onset)

    # 3. Mots monotones, sans chevauchement, de durée positive.
    for i, w in enumerate(spoken):
        if i > 0 and w["start"] < spoken[i - 1]["end"]:
            w["start"] = spoken[i - 1]["end"]
        if w["end"] < w["start"] + MIN_WORD_DUR:
            w["end"] = w["start"] + MIN_WORD_DUR
        nxt = spoken[i + 1] if i + 1 < len(spoken) else None
        if nxt and w["end"] > nxt["start"] and nxt["start"] > w["start"] + MIN_WORD_DUR:
            w["end"] = nxt["start"]
    return spoken


def with_spacing(spoken: list[dict]) -> list[dict]:
    """Intercale les entrées "spacing" de Scribe entre les mots séparés par un blanc."""
    out: list[dict] = []
    for i, w in enumerate(spoken):
        prev = spoken[i - 1] if i > 0 else None
        if prev and w["start"] > prev["end"]:
            out.append({"text": " ", "start": prev["end"], "end": w["start"],
                        "type": "spacing", "speaker_id": w.get("speaker_id", SPEAKER)})
        out.append(w)
    return out


def build_scribe(words: list[dict], language: str | None, duration: float | None,
                 model: str, silences: list[tuple[float, float]] | None) -> dict:
    """Transcript au format ElevenLabs Scribe, aligné sur les silences si fournis."""
    spoken = [
        {"text": str(w["word"]).strip(), "start": float(w["start"]), "end": float(w["end"]),
         "type": "word", "speaker_id": SPEAKER}
        for w in words if str(w.get("word", "")).strip()
    ]
    spoken.sort(key=lambda w: (w["start"], w["end"]))
    if silences is not None:
        align_words(spoken, silences)
    if duration is None and spoken:
        duration = spoken[-1]["end"]
    return {
        "language_code": language_code(language),
        "language_probability": 1,
        "text": " ".join(w["text"] for w in spoken),
        "words": with_spacing(spoken),
        "audio_duration_secs": duration,
        "transcription_source": "groq",
        "model": model,
        "aligned": silences is not None,
    }


# ---------------------------------------------------------------------------
# Découverte de FFmpeg et de la clé API
# ---------------------------------------------------------------------------


def _exe(name: str) -> str:
    return name + ".exe" if os.name == "nt" else name


def _candidate_paths(name: str):
    """Chemins possibles pour un exécutable FFmpeg, dans l'ordre de priorité."""
    exe = _exe(name)
    yield shutil.which(name)
    for var in ("FFMPEG_PATH", "FFMPEG_DIR"):
        value = os.environ.get(var, "").strip()
        if not value:
            continue
        value = os.path.expandvars(os.path.expanduser(value))
        if os.path.isfile(value):
            if Path(value).name.lower() == exe.lower():
                yield value
            else:
                yield os.path.join(os.path.dirname(value), exe)
        else:
            yield os.path.join(value, exe)
            yield os.path.join(value, "bin", exe)
    local_appdata = os.environ.get("LOCALAPPDATA", "").strip()
    if local_appdata:
        yield os.path.join(local_appdata, "Microsoft", "WinGet", "Links", exe)
        pattern = os.path.join(local_appdata, "Microsoft", "WinGet", "Packages", "Gyan.FFmpeg*", "**", "bin", exe)
        matches = glob.glob(pattern, recursive=True)

        def _mtime(path: str) -> float:
            try:
                return os.path.getmtime(path)
            except OSError:
                return 0.0

        matches.sort(key=_mtime, reverse=True)
        yield from matches
    yield os.path.join("C:\\", "ffmpeg", "bin", exe)


def find_tool(name: str) -> str | None:
    for candidate in _candidate_paths(name):
        if candidate and os.path.isfile(candidate):
            return os.path.abspath(candidate)
    return None


def find_ffmpeg() -> str | None:
    return find_tool("ffmpeg")


def find_ffprobe(ffmpeg_path: str | None = None) -> str | None:
    found = find_tool("ffprobe")
    if found:
        return found
    if ffmpeg_path:
        sibling = os.path.join(os.path.dirname(ffmpeg_path), _exe("ffprobe"))
        if os.path.isfile(sibling):
            return os.path.abspath(sibling)
    return None


def read_env_from_registry(name: str) -> tuple[str | None, str | None]:
    """Lit une variable d'environnement dans le registre Windows (utilisateur puis machine).

    Utile quand la variable a été définie après l'ouverture du terminal.
    """
    if os.name != "nt":
        return None, None
    try:
        import winreg
    except ImportError:
        return None, None
    locations = (
        (winreg.HKEY_CURRENT_USER, r"Environment", "registre utilisateur"),
        (
            winreg.HKEY_LOCAL_MACHINE,
            r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment",
            "registre machine",
        ),
    )
    for hive, subkey, label in locations:
        try:
            with winreg.OpenKey(hive, subkey) as key:
                value, _kind = winreg.QueryValueEx(key, name)
        except OSError:
            continue
        if isinstance(value, str):
            value = os.path.expandvars(value).strip()
            if value:
                return value, label
    return None, None


def find_api_key() -> tuple[str | None, str | None]:
    """Retourne (clé, source) sans jamais afficher la clé."""
    value = os.environ.get("GROQ_API_KEY", "").strip()
    if value:
        return value, "environnement du processus"
    return read_env_from_registry("GROQ_API_KEY")


# ---------------------------------------------------------------------------
# Paramètres
# ---------------------------------------------------------------------------


@dataclass
class Settings:
    api_key: str = field(repr=False)
    ffmpeg: str
    ffprobe: str | None
    model: str
    language: str | None
    prompt: str | None
    temperature: float
    timeout: float
    max_mb: float
    cache_dir: str | None = None
    align: bool = True
    silence_db: float = DEFAULT_SILENCE_DB
    silence_min: float = DEFAULT_SILENCE_MIN
    brand: str | None = None  # None : marque du projet (meta.json) ; "" : aucune

    @property
    def max_bytes(self) -> int:
        return int(self.max_mb * MB)


# ---------------------------------------------------------------------------
# FFmpeg / ffprobe
# ---------------------------------------------------------------------------


def run_command(cmd: list[str], what: str) -> tuple[int, str, str]:
    """Exécute une commande (liste d'arguments, jamais shell=True). Retourne (code, stdout, stderr)."""
    debug("$ " + subprocess.list2cmdline(cmd))
    try:
        proc = subprocess.run(
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
    except FileNotFoundError as exc:
        raise TranscribeError(f"{what} introuvable : {cmd[0]}", EXIT_FFMPEG) from exc
    except OSError as exc:
        raise TranscribeError(f"impossible de lancer {what} : {exc}", EXIT_FFMPEG) from exc
    return (
        proc.returncode,
        proc.stdout.decode("utf-8", errors="replace"),
        proc.stderr.decode("utf-8", errors="replace"),
    )


# FLAC reproductible à l'octet près (ni métadonnées ni version d'encodeur) :
# c'est ce qui rend l'empreinte SHA-256 du cache stable d'un passage à l'autre.
BITEXACT = ["-map_metadata", "-1", "-fflags", "+bitexact", "-flags:a", "+bitexact"]


def extract_audio(settings: Settings, video: str, out_flac: str) -> None:
    """Extrait la première piste audio en FLAC 16 kHz mono."""
    cmd = [
        settings.ffmpeg, "-hide_banner", "-nostdin", "-loglevel", "error", "-y",
        "-i", video,
        "-vn", "-map", "0:a:0", "-ac", "1", "-ar", str(SAMPLE_RATE), "-c:a", "flac",
        *BITEXACT, out_flac,
    ]
    code, _out, err = run_command(cmd, "FFmpeg")
    if code != 0:
        if _NO_AUDIO_RE.search(err):
            raise TranscribeError("la vidéo ne contient aucune piste audio : rien à transcrire.", EXIT_FFMPEG)
        detail = err.strip() or "(aucun message)"
        raise TranscribeError(f"FFmpeg a échoué (code {code}) pendant l'extraction audio :\n{detail}", EXIT_FFMPEG)
    if not os.path.isfile(out_flac) or os.path.getsize(out_flac) == 0:
        raise TranscribeError("FFmpeg n'a produit aucun fichier audio exploitable.", EXIT_FFMPEG)


def cut_audio(settings: Settings, src_flac: str, dst_flac: str, start: float, length: float) -> None:
    """Réencode un intervalle [start, start+length] du FLAC en un nouveau FLAC 16 kHz mono."""
    cmd = [
        settings.ffmpeg, "-hide_banner", "-nostdin", "-loglevel", "error", "-y",
        "-ss", f"{start:.3f}", "-t", f"{length:.3f}", "-i", src_flac,
        "-ac", "1", "-ar", str(SAMPLE_RATE), "-c:a", "flac",
        *BITEXACT, dst_flac,
    ]
    code, _out, err = run_command(cmd, "FFmpeg")
    if code != 0 or not os.path.isfile(dst_flac) or os.path.getsize(dst_flac) == 0:
        detail = err.strip() or "(aucun message)"
        raise TranscribeError(f"FFmpeg a échoué (code {code}) pendant le découpage audio :\n{detail}", EXIT_FFMPEG)


def probe_duration(settings: Settings, audio_path: str) -> float | None:
    """Durée en secondes via ffprobe, sinon via la sortie de ffmpeg -i."""
    if settings.ffprobe:
        cmd = [
            settings.ffprobe, "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            audio_path,
        ]
        code, out, err = run_command(cmd, "ffprobe")
        first_line = out.strip().splitlines()[0] if out.strip() else ""
        value = _to_float(first_line) if code == 0 else None
        if value is not None and value > 0:
            return value
        debug(f"ffprobe n'a pas donné de durée exploitable ({err.strip() or first_line or 'vide'}), repli sur ffmpeg -i")
    # ffmpeg -i sans sortie termine en erreur mais affiche la ligne "Duration:".
    _code, _out, err = run_command([settings.ffmpeg, "-hide_banner", "-nostdin", "-i", audio_path], "FFmpeg")
    return parse_ffmpeg_duration(err)


def detect_silences(settings: Settings, audio_path: str) -> list[tuple[float, float]]:
    """Silences réels de l'audio (ffmpeg silencedetect), pour la passe d'alignement."""
    cmd = [
        settings.ffmpeg, "-hide_banner", "-nostdin", "-i", audio_path,
        "-af", f"silencedetect=n={settings.silence_db:g}dB:d={settings.silence_min:g}",
        "-f", "null", "-",
    ]
    code, _out, err = run_command(cmd, "FFmpeg")
    if code != 0:
        raise TranscribeError(f"silencedetect a échoué (code {code}) :\n{err.strip()}", EXIT_FFMPEG)
    return parse_silences(err)


# ---------------------------------------------------------------------------
# API Groq
# ---------------------------------------------------------------------------


def extract_api_message(response: Any) -> str:
    """Message d'erreur renvoyé par Groq ({"error": {"message": ...}}), sans la clé API."""
    try:
        payload = response.json()
    except ValueError:
        payload = None
    if isinstance(payload, dict):
        err = payload.get("error")
        if isinstance(err, dict) and err.get("message"):
            return str(err["message"])
        if isinstance(err, str) and err:
            return err
        if payload.get("message"):
            return str(payload["message"])
    text = (getattr(response, "text", "") or "").strip()
    if text:
        return text[:500]
    return str(getattr(response, "reason", "") or "réponse vide")


def api_error(response: Any) -> TranscribeError:
    status = response.status_code
    message = extract_api_message(response)
    if status == 401:
        return TranscribeError(
            "clé invalide : l'API Groq a refusé GROQ_API_KEY (HTTP 401). "
            "Vérifiez la clé sur https://console.groq.com/keys puis rouvrez le terminal.",
            EXIT_API,
        )
    if status == 413:
        return TranscribeError(
            f"fichier trop volumineux pour l'API Groq (HTTP 413). Relancez avec une valeur "
            f"--max-mb plus basse (par exemple --max-mb 20). Détail : {message}",
            EXIT_API,
        )
    if status == 429:
        return TranscribeError(
            f"limite de débit Groq toujours atteinte après {MAX_ATTEMPTS} tentatives (HTTP 429) : {message}",
            EXIT_API,
        )
    if 400 <= status < 500:
        return TranscribeError(f"l'API Groq a rejeté la requête (HTTP {status}) : {message}", EXIT_API)
    return TranscribeError(
        f"erreur serveur Groq (HTTP {status}) après {MAX_ATTEMPTS} tentatives : {message}", EXIT_API
    )


def call_groq(settings: Settings, audio_path: str) -> dict:
    """Envoie un FLAC à Groq et retourne la réponse verbose_json (dict), avec nouvelles tentatives."""
    headers = {"Authorization": f"Bearer {settings.api_key}", "User-Agent": USER_AGENT}
    data: dict[str, Any] = {
        "model": settings.model,
        "response_format": "verbose_json",
        "timestamp_granularities[]": ["word", "segment"],
        "temperature": f"{settings.temperature:g}",
    }
    if settings.language:
        data["language"] = settings.language
    if settings.prompt:
        data["prompt"] = settings.prompt
    filename = os.path.basename(audio_path)

    for attempt in range(1, MAX_ATTEMPTS + 1):
        started = time.monotonic()
        STATS["requests"] += 1
        try:
            with open(audio_path, "rb") as handle:
                response = requests.post(
                    GROQ_URL,
                    headers=headers,
                    files={"file": (filename, handle, "audio/flac")},
                    data=data,
                    timeout=(CONNECT_TIMEOUT, settings.timeout),
                )
        except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as exc:
            reason = "délai dépassé" if isinstance(exc, requests.exceptions.Timeout) else "erreur de connexion"
            if attempt >= MAX_ATTEMPTS:
                raise TranscribeError(
                    f"{reason} vers l'API Groq après {MAX_ATTEMPTS} tentatives ({exc.__class__.__name__}). "
                    "Vérifiez la connexion réseau ou augmentez --timeout.",
                    EXIT_API,
                ) from exc
            delay = backoff_delay(attempt)
            info(f"  {reason.capitalize()} ({exc.__class__.__name__}) : nouvelle tentative {attempt + 1}/{MAX_ATTEMPTS} dans {delay:.0f} s...")
            time.sleep(delay)
            continue
        except requests.exceptions.RequestException as exc:
            raise TranscribeError(f"échec de la requête vers l'API Groq : {exc.__class__.__name__} : {exc}", EXIT_API) from exc

        elapsed = time.monotonic() - started
        debug(f"HTTP {response.status_code} en {elapsed:.1f} s"
              + (f" (requêtes restantes : {response.headers['x-ratelimit-remaining-requests']})"
                 if "x-ratelimit-remaining-requests" in response.headers else ""))

        if response.status_code == 200:
            try:
                payload = response.json()
            except ValueError as exc:
                raise TranscribeError("l'API Groq a renvoyé une réponse qui n'est pas du JSON valide.", EXIT_API) from exc
            if not isinstance(payload, dict):
                raise TranscribeError("l'API Groq a renvoyé un JSON inattendu (objet attendu).", EXIT_API)
            return payload

        if response.status_code in RETRY_STATUSES and attempt < MAX_ATTEMPTS:
            delay = backoff_delay(attempt, response.headers.get("Retry-After"))
            label = "limite de débit atteinte" if response.status_code == 429 else "erreur serveur temporaire"
            info(f"  {label.capitalize()} (HTTP {response.status_code}) : nouvelle tentative {attempt + 1}/{MAX_ATTEMPTS} dans {delay:.0f} s...")
            time.sleep(delay)
            continue

        raise api_error(response)

    raise TranscribeError("échec de l'appel à l'API Groq après plusieurs tentatives.", EXIT_API)


def cache_path(settings: Settings, audio_path: str) -> str | None:
    """Fichier de cache d'un extrait : empreinte SHA-256 de l'audio + empreinte des paramètres."""
    if not settings.cache_dir:
        return None
    digest = hashlib.sha256()
    with open(audio_path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    params = json.dumps(
        {"model": settings.model, "language": settings.language, "prompt": settings.prompt,
         "temperature": settings.temperature},
        sort_keys=True,
    )
    tag = hashlib.sha256(params.encode("utf-8")).hexdigest()[:12]
    return os.path.join(settings.cache_dir, f"{digest.hexdigest()}.{tag}.json")


def groq_payload(settings: Settings, audio_path: str) -> dict:
    """Réponse Groq pour un extrait : relue dans le cache si on l'a déjà, sinon un appel."""
    cached = cache_path(settings, audio_path)
    if cached and os.path.isfile(cached):
        try:
            with open(cached, encoding="utf-8") as handle:
                payload = json.load(handle)
            STATS["cache_hits"] += 1
            info(f"  Réponse en cache ({os.path.basename(cached)[:16]}…) : aucun appel Groq.")
            return payload
        except (OSError, ValueError):
            warn(f"cache illisible, nouvel appel : {cached}")
    payload = call_groq(settings, audio_path)
    STATS["calls"] += 1
    if cached:
        try:
            os.makedirs(os.path.dirname(cached), exist_ok=True)
            tmp = cached + ".tmp"
            with open(tmp, "w", encoding="utf-8") as handle:
                json.dump(payload, handle, ensure_ascii=False)
            os.replace(tmp, cached)
        except OSError as exc:
            warn(f"impossible d'écrire le cache ({exc})")
    return payload


# ---------------------------------------------------------------------------
# Transcription (avec découpage si nécessaire)
# ---------------------------------------------------------------------------


def transcribe_audio(
    settings: Settings,
    audio_path: str,
    workdir: str,
    offset: float = 0.0,
    depth: int = 0,
    duration: float | None = None,
) -> list[dict]:
    """Transcrit un FLAC ; s'il dépasse --max-mb, le découpe (récursion bornée) et décale les timestamps."""
    size = os.path.getsize(audio_path)
    if size <= settings.max_bytes:
        where = "" if depth == 0 else f" (morceau à partir de {fmt_duration(offset)})"
        info(f"  Extrait{where} : {fmt_size(size)}, modèle {settings.model}...")
        payload = groq_payload(settings, audio_path)
        part = normalize_response(payload)
        part["words"] = offset_words(part["words"], offset)
        part["segments"] = offset_segments(part["segments"], offset)
        debug(f"{len(part['words'])} mot(s), {len(part['segments'])} segment(s) reçus pour ce morceau")
        return [part]

    if depth >= MAX_SPLIT_DEPTH:
        raise TranscribeError(
            f"impossible de ramener l'audio sous {settings.max_mb:g} Mo après {MAX_SPLIT_DEPTH} niveaux de découpage.",
            EXIT_FFMPEG,
        )
    if duration is None:
        duration = probe_duration(settings, audio_path)
    if not duration or duration <= 0:
        raise TranscribeError("impossible de déterminer la durée de l'audio pour le découper.", EXIT_FFMPEG)

    count = chunk_count(size, settings.max_bytes)
    plan = plan_chunks(duration, count)
    info(
        f"  Audio trop volumineux pour l'API ({fmt_size(size)} > {settings.max_mb:g} Mo) : "
        f"découpage en {count} morceaux d'environ {fmt_duration(plan[0][1])}"
    )
    parts: list[dict] = []
    stem = Path(audio_path).stem
    for index, (start, length) in enumerate(plan):
        chunk_path = os.path.join(workdir, f"{stem}.d{depth}_{index:03d}.flac")
        info(f"  Morceau {index + 1}/{count} : {fmt_duration(offset + start)} -> {fmt_duration(offset + start + length)}")
        cut_audio(settings, audio_path, chunk_path, start, length)
        parts.extend(transcribe_audio(settings, chunk_path, workdir, offset + start, depth + 1))
        try:
            os.remove(chunk_path)
        except OSError:
            pass
    return parts


def build_output(video: str, settings: Settings, merged: dict, duration: float | None, size: int, chunks: int) -> dict:
    return {
        "source": video,
        "generated_at": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "model": settings.model,
        "language": merged.get("language") or settings.language,
        "duration": duration,
        "audio": {
            "sample_rate": SAMPLE_RATE,
            "channels": 1,
            "codec": "flac",
            "size_bytes": size,
            "chunks": chunks,
        },
        "text": merged["text"],
        "words": merged["words"],
        "segments": merged["segments"],
    }


def write_json(path: str, payload: dict) -> None:
    """Écriture atomique en UTF-8 (fichier temporaire puis remplacement)."""
    tmp_path = path + ".tmp"
    try:
        with open(tmp_path, "w", encoding="utf-8") as handle:
            json.dump(round_floats(payload), handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        os.replace(tmp_path, path)
    except OSError as exc:
        try:
            os.remove(tmp_path)
        except OSError:
            pass
        raise TranscribeError(f"impossible d'écrire {path} : {exc}", EXIT_USAGE) from exc


def process_video(settings: Settings, video_path: str, out_dir: str | None, keep_audio: bool) -> str:
    """Pipeline complet pour une vidéo. Retourne le chemin du JSON écrit."""
    video = os.path.abspath(video_path)
    if not os.path.isfile(video):
        raise TranscribeError(f"fichier introuvable : {video}", EXIT_USAGE)
    stem = Path(video).stem
    target_dir = out_dir or os.path.dirname(video)
    out_json = os.path.join(target_dir, f"{stem}.words.json")

    # Noms propres de la marque du projet (meta.json → brand → brands\<marque>\brand.md) :
    # passés en prompt à Groq, puis corrigés mot à mot s'il les écrit encore mal.
    names: list[str] = []
    fixes: dict[str, str] = {}
    brand = settings.brand if settings.brand is not None else find_project_brand(video, out_dir)
    if brand:
        brand_md = BRANDS_DIR / brand / "brand.md"
        if brand_md.is_file():
            names, fixes = parse_brand_terms(brand_md.read_text(encoding="utf-8"))
            settings = replace(settings, prompt=brand_prompt(settings.prompt, names))
            info(f"  Marque : {brand} ({len(names)} noms propres passés à Groq)")
        else:
            warn(f"marque « {brand} » sans {brand_md} : pas de noms propres")

    with tempfile.TemporaryDirectory(prefix="transcribe_") as workdir:
        flac_path = os.path.join(workdir, f"{stem}.16k.flac")
        extract_audio(settings, video, flac_path)
        size = os.path.getsize(flac_path)
        duration = probe_duration(settings, flac_path)
        info(f"  Audio extrait : FLAC {SAMPLE_RATE // 1000} kHz mono, {fmt_size(size)}, {fmt_duration(duration)}")

        parts = transcribe_audio(settings, flac_path, workdir, 0.0, 0, duration)
        merged = merge_results(parts)
        if names:
            fixed = apply_brand_fixes(merged, names, fixes)
            if fixed:
                info(f"  Noms propres corrigés après Groq : {fixed} mot{'s' if fixed > 1 else ''}")
        silences = detect_silences(settings, flac_path) if settings.align else None
        if silences is not None:
            info(f"  Silences détectés ({settings.silence_db:g} dB, {settings.silence_min:g} s+) : {len(silences)}")

        if keep_audio:
            kept = os.path.join(os.path.dirname(video), f"{stem}.16k.flac")
            try:
                if os.path.exists(kept):
                    os.remove(kept)
                shutil.move(flac_path, kept)
                info(f"  Audio conservé : {kept}")
            except OSError as exc:
                warn(f"impossible de conserver l'audio extrait ({exc})")

    if duration is None:
        duration = merged.get("duration")
    if duration is None and merged["words"]:
        duration = merged["words"][-1]["end"]

    language = merged.get("language") or settings.language or "inconnue"
    chunks = len(parts)
    info(f"  Mots reçus : {len(merged['words'])} (langue : {language}, {chunks} morceau{'x' if chunks > 1 else ''})")
    if merged.get("approximated"):
        warn("l'API n'a pas renvoyé d'horodatage par mot ; les timestamps ont été approximés à partir des segments.")
    if not merged["words"]:
        warn("aucun mot reconnu (silence ou audio inexploitable) ; le fichier est écrit avec une liste de mots vide.")

    write_json(out_json, build_output(video, settings, merged, duration, size, chunks))
    info(f"  Fichier écrit : {out_json}")

    # Format Scribe pour les agents du pack. La durée est celle de la SOURCE (pas
    # de l'audio extrait) : cut-silences doit voir la vraie queue morte.
    source_duration = probe_duration(settings, video) or duration
    scribe = build_scribe(merged["words"], settings.language or merged.get("language"),
                          source_duration, settings.model, silences)
    scribe_json = os.path.join(target_dir, f"{stem}.json")
    write_json(scribe_json, scribe)
    n_spacing = sum(1 for w in scribe["words"] if w["type"] == "spacing")
    info(f"  Fichier écrit : {scribe_json} (Scribe{', aligné' if silences is not None else ''}, "
         f"{n_spacing} blanc{'s' if n_spacing > 1 else ''})")
    return out_json


# ---------------------------------------------------------------------------
# Ligne de commande
# ---------------------------------------------------------------------------


class FrenchArgumentParser(argparse.ArgumentParser):
    """Messages d'erreur en français et code de sortie 1 (usage)."""

    def error(self, message: str) -> None:  # type: ignore[override]
        self.print_usage(sys.stderr)
        self.exit(EXIT_USAGE, f"{self.prog} : erreur : {message}\n")


def build_parser() -> argparse.ArgumentParser:
    parser = FrenchArgumentParser(
        prog="transcribe.py",
        add_help=False,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description=(
            "Transcrit une ou plusieurs vidéos avec l'API Groq (Whisper) et écrit <nom>.words.json\n"
            "contenant un timestamp de début et de fin pour chaque mot.\n"
            "L'audio est extrait avec FFmpeg en FLAC 16 kHz mono ; la clé est lue dans GROQ_API_KEY."
        ),
        epilog=(
            "Exemples :\n"
            "  python transcribe.py ma_video.mp4\n"
            "  python transcribe.py ma_video.mp4 --language fr --prompt \"HyperFrames, Claude Code, Groq\"\n"
            "  python transcribe.py clips/*.mp4 --out-dir transcriptions --keep-audio --verbose\n\n"
            "Codes de sortie : 0 succès, 1 usage/configuration, 2 FFmpeg, 3 API Groq."
        ),
    )
    parser.add_argument(
        "videos", metavar="VIDEO", nargs="+",
        help="fichier(s) vidéo à transcrire (les jokers * et ? sont acceptés)",
    )
    parser.add_argument("-h", "--help", action="help", help="affiche cette aide et quitte")
    parser.add_argument(
        "-l", "--language", metavar="CODE",
        help="langue de l'audio, code ISO-639-1 (ex. fr, en) ; par défaut : détection automatique",
    )
    parser.add_argument(
        "--prompt", metavar="TEXTE",
        help="contexte ou vocabulaire pour guider le modèle (noms propres, jargon), 224 tokens max",
    )
    parser.add_argument(
        "--model", default=DEFAULT_MODEL, metavar="NOM",
        help="modèle Groq (défaut : %(default)s pour les rushs ; whisper-large-v3-turbo pour les "
             "passes de vérification, plus rapide et moins cher)",
    )
    parser.add_argument(
        "--brand", metavar="MARQUE",
        help="marque dont les noms propres guident Groq (brands\\<marque>\\brand.md) ; "
             "par défaut, celle du meta.json du projet de la vidéo",
    )
    parser.add_argument(
        "--no-brand", action="store_true",
        help="n'utilise aucun nom propre de marque",
    )
    parser.add_argument(
        "--no-align", action="store_true",
        help="désactive la passe d'alignement sur les silences du fichier Scribe",
    )
    parser.add_argument(
        "--silence-db", type=float, default=DEFAULT_SILENCE_DB, metavar="DB",
        help="seuil de silence de la passe d'alignement (défaut : %(default)s dB)",
    )
    parser.add_argument(
        "--silence-min", type=float, default=DEFAULT_SILENCE_MIN, metavar="SEC",
        help="durée minimale d'un silence pour la passe d'alignement (défaut : %(default)s s)",
    )
    parser.add_argument(
        "--cache-dir", default=DEFAULT_CACHE_DIR, metavar="DOSSIER",
        help="cache des réponses Groq, par empreinte SHA-256 de l'audio (défaut : .cache/transcribe)",
    )
    parser.add_argument(
        "--no-cache", action="store_true",
        help="ignore le cache et force un nouvel appel Groq",
    )
    parser.add_argument(
        "--out-dir", metavar="DOSSIER",
        help="dossier de sortie des fichiers .words.json (défaut : à côté de chaque vidéo)",
    )
    parser.add_argument(
        "--keep-audio", action="store_true",
        help="conserve l'audio extrait à côté de la vidéo sous <nom>.16k.flac",
    )
    parser.add_argument(
        "--max-mb", type=float, default=DEFAULT_MAX_MB, metavar="MO",
        help="taille maximale envoyée par requête, en Mo ; au-delà l'audio est découpé "
             "(défaut : %(default)s ; limite Groq : 25 en offre gratuite, 100 en offre Developer)",
    )
    parser.add_argument(
        "--timeout", type=float, default=DEFAULT_TIMEOUT, metavar="SEC",
        help="délai maximal d'attente de la réponse de l'API, en secondes (défaut : %(default)s)",
    )
    parser.add_argument(
        "--temperature", type=float, default=0.0, metavar="T",
        help="température d'échantillonnage entre 0 et 1 (défaut : %(default)s, recommandé par Groq)",
    )
    parser.add_argument(
        "-v", "--verbose", action="store_true",
        help="affiche les commandes FFmpeg et le détail des appels API",
    )
    return parser


def validate_args(args: argparse.Namespace) -> str | None:
    """Retourne un message d'erreur, ou None si les options sont valides."""
    if not 0.0 <= args.temperature <= 1.0:
        return "--temperature doit être compris entre 0 et 1."
    if args.max_mb <= 0 or args.max_mb > 100:
        return "--max-mb doit être compris entre 0 (exclu) et 100 (limite de l'offre Developer de Groq)."
    if args.timeout <= 0:
        return "--timeout doit être strictement positif."
    if args.language is not None:
        args.language = args.language.strip().lower()
        if not _LANG_RE.match(args.language):
            return f"--language attend un code ISO-639-1 à deux lettres (ex. fr, en), reçu : {args.language!r}."
    if args.prompt is not None and not args.prompt.strip():
        args.prompt = None
    if not args.model.strip():
        return "--model ne peut pas être vide."
    args.model = args.model.strip()
    return None


# ---------------------------------------------------------------------------
# Point d'entrée
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    global _VERBOSE
    configure_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)
    _VERBOSE = bool(args.verbose)

    if requests is None:
        error("le paquet Python \"requests\" est introuvable. Installez-le avec : python -m pip install requests")
        return EXIT_USAGE

    problem = validate_args(args)
    if problem:
        error(problem)
        return EXIT_USAGE
    if args.max_mb > 25:
        warn("--max-mb supérieur à 25 : nécessite l'offre Developer de Groq (25 Mo maximum en offre gratuite).")

    api_key, key_source = find_api_key()
    if not api_key:
        error(MISSING_KEY_MSG)
        return EXIT_USAGE
    info(f"Clé GROQ_API_KEY trouvée ({len(api_key)} caractères, {key_source}).")

    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        error(MISSING_FFMPEG_MSG)
        return EXIT_FFMPEG
    ffprobe = find_ffprobe(ffmpeg)
    info(f"FFmpeg : {ffmpeg}")
    if ffprobe:
        debug(f"ffprobe : {ffprobe}")
    else:
        warn("ffprobe introuvable : la durée sera lue dans la sortie de ffmpeg.")

    out_dir = None
    if args.out_dir:
        out_dir = os.path.abspath(args.out_dir)
        try:
            os.makedirs(out_dir, exist_ok=True)
        except OSError as exc:
            error(f"impossible de créer le dossier de sortie {out_dir} : {exc}")
            return EXIT_USAGE

    settings = Settings(
        api_key=api_key,
        ffmpeg=ffmpeg,
        ffprobe=ffprobe,
        model=args.model,
        language=args.language,
        prompt=args.prompt,
        temperature=args.temperature,
        timeout=args.timeout,
        max_mb=args.max_mb,
        cache_dir=None if args.no_cache else os.path.abspath(args.cache_dir),
        align=not args.no_align,
        silence_db=args.silence_db,
        silence_min=args.silence_min,
        brand="" if args.no_brand else args.brand,
    )
    started = time.monotonic()

    videos, missing = expand_inputs(args.videos)
    failures: list[int] = []
    for pattern in missing:
        error(f"aucun fichier ne correspond à {pattern!r}")
        failures.append(EXIT_USAGE)

    total = len(videos)
    successes = 0
    try:
        for index, video in enumerate(videos, start=1):
            info(f"\n[{index}/{total}] {video}")
            try:
                process_video(settings, video, out_dir, args.keep_audio)
                successes += 1
            except TranscribeError as exc:
                error(str(exc))
                failures.append(exc.code)
            except Exception as exc:  # erreur imprévue : on continue avec les vidéos suivantes
                error(f"erreur inattendue : {exc.__class__.__name__} : {exc}")
                if _VERBOSE:
                    traceback.print_exc()
                failures.append(EXIT_USAGE)
    except KeyboardInterrupt:
        print("\nInterrompu par l'utilisateur.", file=sys.stderr, flush=True)
        return 130

    elapsed = time.monotonic() - started
    info(f"\nAppels Groq : {STATS['calls']} (requêtes HTTP : {STATS['requests']}), "
         f"réponses en cache : {STATS['cache_hits']}, durée : {elapsed:.1f} s.")
    if failures:
        info(f"Terminé : {successes} réussite(s), {len(failures)} échec(s).")
        return failures[0]
    info(f"Terminé : {successes} vidéo(s) transcrite(s).")
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())

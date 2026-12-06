"""Command line: python -m swarlipi hum.wav [--sa C#] [--explain] [--lang hi] [--json]"""

from __future__ import annotations

import argparse
import sys

from . import explainer
from .notation import NotationError, parse_sargam, transcribe
from .pitch import AudioError, pitch_track, read_wav, segment_notes
from .prompts import LANGUAGES


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="swarlipi", description="Hum a tune, get sargam and Western notation.")
    p.add_argument("input", help="A WAV file, or sargam text in quotes with --sargam")
    p.add_argument("--sargam", action="store_true", help="Treat INPUT as typed sargam, e.g. \"S R G m P\"")
    p.add_argument("--sa", default="auto", help="Tonic note name (C, C#, Db ...) or auto (default)")
    p.add_argument("--bpm", type=int, default=0, help="Tempo, 0 to estimate")
    p.add_argument("--explain", action="store_true", help="Ask Claude to explain the raga or scale")
    p.add_argument("--lang", default="en", choices=list(LANGUAGES))
    p.add_argument("--abc", action="store_true", help="Print only the ABC notation")
    p.add_argument("--json", action="store_true", help="Print JSON")
    args = p.parse_args(argv)

    try:
        if args.sargam:
            sa = args.sa if args.sa != "auto" else "C"
            tr = transcribe(parse_sargam(args.input, sa, bpm=args.bpm or 90), sa=sa, bpm=args.bpm or 90,
                            title="Typed sargam")
        else:
            samples, sr = read_wav(args.input)
            tr = transcribe(segment_notes(pitch_track(samples, sr)), sa=args.sa, bpm=args.bpm,
                            title=args.input.rsplit("/", 1)[-1])
        if args.abc:
            print(tr.abc, end="")
            return 0
        if not args.explain:
            print(explainer.dump(tr) if args.json else explainer.transcription_to_markdown(tr))
            return 0
        expl = explainer.explain(tr, args.lang)
        checks = explainer.verify_swaras(expl, tr)
        if args.json:
            print(explainer.dump(expl))
        else:
            print(explainer.explanation_to_markdown(expl, tr, checks))
        return 0
    except (AudioError, NotationError, explainer.ExplainerError, FileNotFoundError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

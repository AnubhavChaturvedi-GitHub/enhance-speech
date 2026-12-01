"""Command line: enhance files without the web page. Same chain, same mix and the same file names as the page's downloads."""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
import time
import traceback
import warnings
from pathlib import Path

AUDIO_EXT = {"wav", "mp3", "m4a", "aac", "flac", "ogg", "opus", "aiff", "aif", "wma", "webm"}
VIDEO_EXT = {"mp4", "mov", "m4v", "mkv", "avi", "webm", "3gp"}


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="enhance", description="Make speech in audio or video files sound studio-recorded, on this computer.")
    p.add_argument("files", nargs="+", type=Path, help="audio or video files")
    p.add_argument("--out", type=Path, help="folder for the results (default: beside each file)")
    p.add_argument("--mode", choices=["v2", "v1"], default="v2", help="v2 is the full restoration, v1 a quicker clean-up (default: v2)")
    p.add_argument("--speech", type=float, default=50, help="0-100: how much of the speech is the restored voice (default: 50)")
    p.add_argument("--music", type=float, default=10, help="0-100: music kept in the mix, 0 removes it (default: 10)")
    p.add_argument("--background", type=float, default=10, help="0-100: background sound kept in the mix, 0 removes it (default: 10)")
    p.add_argument("--stems", action="store_true", help="also write the speech, music and background as separate WAVs (v2)")
    p.add_argument("--transcript", action="store_true", help="also write a plain-text transcript")
    p.add_argument("--captions", action="store_true", help="also write captions as .srt")
    p.add_argument("--work", type=Path, help="folder for temporary files; needs about 21 GB free per hour of audio in v2")
    return p


def _say(text: str) -> None:
    print(text, file=sys.stderr, flush=True)


def _stem(path: Path) -> str:
    return path.stem or "audio"


def enhance(source: Path, out_dir: Path, args: argparse.Namespace) -> dict:
    """Runs one file and returns where its results are."""
    from . import dsp, jobs, media, pipeline, transcribe

    mode = args.mode
    order, weights = jobs.STAGE_ORDER[mode], jobs.WEIGHTS[mode]
    shown = [-1]

    def report(stage: str, fraction: float) -> None:
        done = sum(weights[s] for s in order[: order.index(stage)]) + weights[stage] * min(1.0, fraction)
        # One line per 5%: this is read from a log, not watched on a terminal.
        step = int(done * 20)
        if step > shown[0]:
            shown[0] = step
            _say(f"  {step * 5:3d}%  {stage.replace('_', ' ')}")

    folder = Path(tempfile.mkdtemp(prefix="enhance-speech-", dir=args.work))
    try:
        merged = folder / "merged.mp4"
        meta = pipeline.process(source, folder / "work", merged, mode, report)
        shutil.rmtree(folder / "work", ignore_errors=True)
        name, ext = _stem(source), source.suffix.lstrip(".").lower()
        gains = dsp.download_gains(args.speech, False, args.background, False, args.music, False, mode == "v1")
        outputs: dict[str, str] = {}

        if meta["isVideo"]:
            mix = out_dir / f"{name} (enhanced).{ext if ext in {'mp4', 'mov', 'm4v'} else 'mp4'}"
            media.export_video(merged, source, gains, mix)
        else:
            mix = out_dir / f"{name} (enhanced).wav"
            media.export_audio(merged, gains, mix)
        outputs["enhanced"] = str(mix)

        if args.stems and mode == "v2":
            silent = {"original": 0.0, "enhanced": 0.0, "isolated": 0.0, "music": 0.0, "background": 0.0}
            # Each stem on its own, at full strength rather than at its place in the mix.
            full = dsp.download_gains(args.speech, False, 100, False, 100, False, False)
            for part, keys in {"speech": ("enhanced", "isolated"), "music": ("music",), "background": ("background",)}.items():
                path = out_dir / f"{name} ({part}).wav"
                media.export_audio(merged, {**silent, **{k: full[k] for k in keys}}, path)
                outputs[part] = str(path)

        if args.transcript or args.captions:
            _say("  transcribing")
            txt, srt = transcribe.transcript_files(folder, meta["speechShare"], meta["rawChannel"])
            if args.transcript:
                outputs["transcript"] = str(shutil.copyfile(txt, out_dir / f"{name}.txt"))
            if args.captions:
                outputs["captions"] = str(shutil.copyfile(srt, out_dir / f"{name}.srt"))
        return {"duration": round(meta["duration"], 2), "outputs": outputs}
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    warnings.filterwarnings("ignore")
    for value, label in ((args.speech, "--speech"), (args.music, "--music"), (args.background, "--background")):
        if not 0 <= value <= 100:
            _say(f"{label} must be between 0 and 100.")
            return 2
    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        _say("ffmpeg is required and was not found.")
        return 2
    for folder in (args.out, args.work):
        if folder is not None:
            folder.mkdir(parents=True, exist_ok=True)

    from . import media

    results, failed = [], 0
    for source in args.files:
        source = source.expanduser().resolve()
        entry: dict = {"file": str(source)}
        ext = source.suffix.lstrip(".").lower()
        _say(f"{source.name}")
        started = time.time()
        if not source.is_file():
            entry["error"] = "File not found."
        elif ext not in AUDIO_EXT | VIDEO_EXT:
            entry["error"] = "File extension not supported for enhancement."
        else:
            try:
                entry.update(enhance(source, (args.out or source.parent).resolve(), args))
                entry["seconds"] = round(time.time() - started, 1)
            except media.MediaError as err:
                entry["error"] = str(err)
            except OSError as err:
                entry["error"] = f"Could not read or write a file: {err}"
            except (Exception, SystemExit):  # noqa: BLE001
                # DeepFilterNet calls exit() on a broken model cache. The other files still get their turn, and the caller still gets its JSON.
                _say(traceback.format_exc())
                entry["error"] = "There was an unknown problem enhancing the file."
        if "error" in entry:
            failed += 1
            _say(f"  failed: {entry['error']}")
        results.append(entry)
    # The one thing on stdout, so a caller can read the result without parsing the progress lines.
    print(json.dumps(results, indent=1, ensure_ascii=False))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

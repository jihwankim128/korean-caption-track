#!/usr/bin/env python3
"""Add one selectable Korean track to a local MP4 and verify it before publishing a copy."""
import argparse
from fractions import Fraction
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

STAMP = r"(\d{2}):([0-5]\d):([0-5]\d),(\d{3})"
TIME = re.compile(STAMP + r" --> " + STAMP, re.ASCII)


def ms(parts):
    h, m, s, f = map(int, parts)
    return ((h * 60 + m) * 60 + s) * 1000 + f


def cues(raw):
    try:
        text = raw.decode("utf-8-sig").replace("\r\n", "\n").strip("\n")
    except UnicodeDecodeError:
        raise ValueError("Use a UTF-8 SRT file.") from None
    if not text.strip():
        raise ValueError("The SRT file is empty.")
    result = []
    for n, block in enumerate(re.split(r"\n{2,}", text), 1):
        lines = block.split("\n")
        timing = TIME.fullmatch(lines[1]) if len(lines) >= 3 else None
        if not timing or not re.fullmatch("[0-9]+", lines[0]):
            raise ValueError(f"Cue {n} needs a number, SRT timestamps and plain text.")
        start, end = ms(timing.groups()[:4]), ms(timing.groups()[4:])
        if end <= start:
            raise ValueError(f"Cue {n} must end after it starts.")
        if result and start < result[-1][1]:
            raise ValueError(f"Check cues {n-1} and {n} for overlap or reversed order.")
        body = "\n".join(lines[2:])
        if not all(line.strip() for line in lines[2:]) or re.search(r"[<>\x00-\x09\x0b-\x1f]|\{\\|-->", body):
            raise ValueError(f"Cue {n} needs plain text with no styling or control codes.")
        result.append((start, end, body))
    return result


def run(*args):
    command = [os.environ.get("FFMPEG", "ffmpeg"), "-nostdin", "-hide_banner",
               "-loglevel", "error", "-xerror", "-n", *map(str, args)]
    try:
        return subprocess.run(command, check=True, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE).stdout
    except subprocess.CalledProcessError:
        raise ValueError("FFmpeg failed. Check the media, stream types and mov_text support.") from None


def mp4(path):
    return ["-protocol_whitelist", "file", "-f", "mov", "-i", path]


def duration(path):
    # framecrc carries typed stream headers and packet timestamps without decoding the video.
    info = run(*mp4(path), "-map", "0", "-c", "copy", "-f", "framecrc", "-").decode()
    types = re.findall(r"^#media_type (\d+): (\w+)", info, re.M)
    if any(kind == "subtitle" for _, kind in types):
        raise ValueError("This MP4 already has subtitles. Choose a clean source.")
    video = [i for i, kind in types if kind == "video"]
    if len(video) != 1 or any(kind not in {"video", "audio"} for _, kind in types):
        raise ValueError("Use one video stream with optional audio and no other tracks.")
    scale = re.search(r"^#tb " + video[0] + r": (\d+/\d+)", info, re.M)
    if not scale:
        raise ValueError("Could not read the video time base.")
    end = 0
    for line in info.splitlines():
        fields = line.split(",", 4)
        if len(fields) == 5 and fields[0].strip() == video[0]:
            try:
                end = max(end, int(fields[2]) + int(fields[3]))
            except ValueError:
                raise ValueError("Missing video timestamps.") from None
    return round(1000 * end * Fraction(scale.group(1)))


def attach(video, srt, output):
    if video.suffix.lower() != ".mp4" or srt.suffix.lower() != ".srt" or output.suffix.lower() != ".mp4":
        raise ValueError("Expected INPUT.mp4 CAPTIONS.srt NEW.mp4.")
    if not video.is_file() or not srt.is_file():
        raise ValueError("Both inputs must be local files.")
    if output.exists() or output.is_symlink():
        raise ValueError("Output exists. Choose a new file name.")
    data = srt.read_bytes()
    original = cues(data)
    if not any(re.search(r"[가-힣ㄱ-ㅎㅏ-ㅣᄀ-ᇿ]", body) for _, _, body in original):
        raise ValueError("No Hangul found. Check that this is the Korean track.")
    if original[-1][1] > duration(video):
        raise ValueError("The final caption extends past the picture.")
    with tempfile.TemporaryDirectory(dir=output.parent) as folder:
        source = Path(folder) / "captions.srt"
        source.write_bytes(data)
        candidate = Path(folder) / "verified.mp4"
        run(*mp4(video), "-protocol_whitelist", "file", "-f", "srt", "-i", source,
            "-map", "0:v:0", "-map", "0:a?", "-map", "1:s:0", "-c", "copy",
            "-c:s", "mov_text", "-metadata:s:s:0", "language=kor", "-disposition:s:0", "0",
            "-movflags", "+faststart", candidate)
        extracted = run(*mp4(candidate), "-map", "0:s:0", "-f", "srt", "-")
        if cues(extracted) != original:
            raise ValueError("Text or timing changed in MP4. Keep the SRT separate.")
        # Linking only after verification also refuses a destination created mid-run.
        os.link(candidate, output)
    unit = "cue" if len(original) == 1 else "cues"
    print(f"Verified {len(original)} {unit}. Check the Korean track in your target player.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for key in ("video", "srt", "output"):
        cli.add_argument(key, type=Path)
    inputs = cli.parse_args()
    try:
        attach(inputs.video.absolute(), inputs.srt.absolute(), inputs.output.absolute())
    except ValueError as exc:
        sys.exit(str(exc))
    except OSError as exc:
        sys.exit("File operation failed. Check FFmpeg, permissions and hard-link support. " + str(exc.strerror))

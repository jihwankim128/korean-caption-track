"""Run python3 -B tests/test_track.py -v at the repository root."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


WORK = Path(__file__).resolve().parent.parent
SCRIPT = WORK / "skills/korean-caption-track/scripts/add_track.py"
FFMPEG = Path(shutil.which(os.environ.get("FFMPEG", "ffmpeg")) or "FFMPEG_NOT_FOUND").absolute()
SRT = """1
00:00:00,000 --> 00:00:01,200
렌즈를 돌리세요.

2
00:00:01,500 --> 00:00:02,800
딸깍 소리가 나면 멈추세요.

"""


def ffmpeg(*args):
    result = subprocess.run(
        [FFMPEG, "-nostdin", "-hide_banner", "-v", "error", "-n", *args],
        stdout=subprocess.PIPE, check=True, timeout=30,
    )
    return result.stdout.decode("utf-8")


def stream_hashes(path):
    # Stream copy sends the original compressed packets to the hash muxer.
    return ffmpeg(
        "-i", path, "-map", "0:v", "-map", "0:a", "-c", "copy",
        "-f", "streamhash", "-hash", "sha256", "-",
    ).splitlines()


class CaptionTrackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for path in (SCRIPT, FFMPEG):
            if not path.is_file():
                raise FileNotFoundError(path)

    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="Korean caption test ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.video = self.root / "English clip.mp4"
        self.srt = self.root / "한국어 자막.srt"
        self.output = self.root / "Korean clip.mp4"
        self.srt.write_text(SRT, encoding="utf-8")
        ffmpeg(
            "-f", "lavfi", "-i", "testsrc2=size=160x90:rate=15:duration=3",
            "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=3",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            "-c:a", "aac", self.video,
        )

    def invoke(self, video, output):
        # No ffmpeg or ffprobe on PATH. The CLI must honor the supplied binary.
        return subprocess.run(
            [sys.executable, "-B", SCRIPT, video, self.srt, output],
            cwd=WORK,
            env={"FFMPEG": str(FFMPEG), "PATH": str(self.root / "empty"),
                 "TMPDIR": str(self.root), "HOME": str(self.root), "LANG": "en_US.UTF-8"},
            capture_output=True, encoding="utf-8", errors="replace", timeout=30,
        )

    def snapshot(self):
        return {
            path.relative_to(self.root): path.read_bytes() if path.is_file() else None
            for path in self.root.rglob("*")
        }

    def assert_rejected(self, video, output):
        before = self.snapshot()
        result = self.invoke(video, output)
        self.assertGreater(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("Traceback (most recent call last)", result.stderr)
        # Includes the originals, any preexisting output and all temporary paths.
        self.assertEqual(self.snapshot(), before)

    def test_two_korean_cues_and_unchanged_compressed_streams(self):
        before = self.snapshot()
        expected = stream_hashes(self.video)
        self.assertEqual(len(expected), 2)
        result = self.invoke(self.video, self.output)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        after = self.snapshot()
        self.assertTrue(after.pop(self.output.relative_to(self.root), None))
        self.assertEqual(after, before)
        self.assertEqual(stream_hashes(self.output), expected)
        cues = ffmpeg(
            "-i", self.output, "-map", "0:s:m:language:kor", "-c:s", "srt",
            "-f", "srt", "-",
        )
        self.assertEqual(cues.strip(), SRT.strip())

    def test_existing_subtitle_track(self):
        captioned = self.root / "Already captioned.mp4"
        ffmpeg(
            "-i", self.video, "-i", self.srt, "-map", "0", "-map", "1:0",
            "-c", "copy", "-c:s", "mov_text", "-metadata:s:s:0", "language=eng",
            captioned,
        )
        self.assert_rejected(captioned, self.output)

    def test_invalid_cue_times(self):
        for name, start in [
            ("overlap", "00:00:01,100"),
            ("zero duration", "00:00:02,800"),
            ("reversed", "00:00:02,900"),
            ("invalid seconds", "00:00:60,000"),
            ("malformed", "00:0x:01,500"),
        ]:
            with self.subTest(name=name):
                self.srt.write_text(SRT.replace("00:00:01,500", start), encoding="utf-8")
                self.assert_rejected(self.video, self.output)

    def test_english_reference_is_never_tagged_as_korean(self):
        self.srt.write_bytes((WORK / "examples/lens.en.srt").read_bytes())
        self.assert_rejected(self.video, self.output)

    def test_markup_is_rejected(self):
        self.srt.write_text(SRT.replace("렌즈", "<i>렌즈</i>"), encoding="utf-8")
        self.assert_rejected(self.video, self.output)

    def test_silent_video_and_adjacent_cues(self):
        silent = self.root / "silent.mp4"
        ffmpeg("-i", self.video, "-an", "-c:v", "copy", silent)
        target = SRT.replace("01,500", "01,200")
        self.srt.write_bytes(target.replace("\n", "\r\n").encode("utf-8-sig"))
        result = self.invoke(silent, self.output)
        self.assertEqual(result.returncode, 0, result.stderr)
        cues = ffmpeg("-i", self.output, "-map", "0:s:0", "-f", "srt", "-")
        self.assertEqual(cues.strip(), target.strip())

    def test_invalid_utf8(self):
        self.srt.write_bytes(SRT.encode("cp949"))
        self.assert_rejected(self.video, self.output)

    def test_final_cue_past_video_end(self):
        self.srt.write_text(SRT.replace("00:00:02,800", "00:00:03,001"), encoding="utf-8")
        self.assert_rejected(self.video, self.output)

    def test_oversized_mov_text_sample_leaves_no_partial_output(self):
        # A valid SRT can exceed the two-byte text length used by mov_text.
        long_cue = SRT.replace("렌즈를 돌리세요.", "가" * 23000)
        self.srt.write_text(long_cue, encoding="utf-8")
        self.assert_rejected(self.video, self.output)

    def test_input_as_output(self):
        self.assert_rejected(self.video, self.video)

    def test_preexisting_output(self):
        self.output.write_bytes(b"Keep this file intact.")
        self.assert_rejected(self.video, self.output)

    def test_invalid_media_leaves_no_partial_output(self):
        self.video.write_bytes(self.video.read_bytes()[:128])
        self.assert_rejected(self.video, self.output)


if __name__ == "__main__":
    unittest.main()

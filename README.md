# Korean Caption Track

**Can a viewer turn the Korean subtitles off?** Give this skill an existing MP4 and a Korean SRT. It makes a new MP4 with a selectable Korean track, then reads the track back to check every caption and timestamp. The original files stay where they are.

Free to run locally. No API key, web account or cloud upload. You need Python 3.9+ and FFmpeg with MP4 timed text support. Use a local drive that supports hard links.

## With an agent

Open [the skill](skills/korean-caption-track/SKILL.md) and its [Python helper](skills/korean-caption-track/scripts/add_track.py) for review. Copy the entire `skills/korean-caption-track` directory into your agent's project skills folder, or point your agent at it directly. Give it a request like this.

> Use korean-caption-track to add edit.ko.srt to interview.mp4. Write interview-ko.mp4 and check the subtitle timing. Leave my originals untouched.

## Try it without an agent

Run these commands from the repository root. Set the FFMPEG environment variable to an absolute executable path if it isn't on PATH. The first command makes a three-second test slate. You can substitute a local MP4 you own.

```sh
"${FFMPEG:-ffmpeg}" -nostdin -n -f lavfi -i "color=c=0x172922:s=960x540:r=24:d=3" -an -c:v libx264 -pix_fmt yuv420p slate.mp4
python3 skills/korean-caption-track/scripts/add_track.py slate.mp4 examples/lens.ko.srt preview.mp4
```

Open `preview.mp4` in a player that supports MP4 timed text. At one second, turn the Korean track on and off. On our FFmpeg 9.0 test, the single track was marked as the default. Your player may show it immediately. Keep sidecar subtitle files in a different folder so they don't load automatically. For a separate check, read the embedded track directly.

```sh
"${FFMPEG:-ffmpeg}" -hide_banner -loglevel error -i preview.mp4 -map 0:s:0 -f srt -
```

## Which words should stay on screen?

[Watch the three-second lens shot twice](https://cueseoul.minihippo9.chatgpt.site/keep-the-click). Each SRT below covers **one shot** from 0 to 3 seconds. The linked comparison already has text on screen. Use the slate above or a clean cut for the exercise.

| Track | One instruction |
|---|---|
| [English reference](examples/lens.en.srt) | Twist the lens until it clicks. |
| [Korean draft](examples/lens.draft.ko.srt) | 딸깍 소리가 날 때까지<br>렌즈를 돌려 주세요 |
| [Korean edit](examples/lens.ko.srt) | 딸깍할 때까지 돌리세요 |

The hand shows what to turn. The word **딸깍** tells you when to stop. If the camera cuts back to the presenter, keep “lens” in the sentence. Try **딸깍할 때까지 렌즈를 돌리세요**.

## Drawing the captions yourself?

In this [two-cue timing check](examples/pause/), the camera operator waits 800 ms. See why adding a page break in a Remotion project can still leave text on screen through the pause. This optional Node.js example is available in the repository. The MP4 skill runs independently.

## Limits and tests

The tool expects one video stream and optional audio. Start with a clean MP4. Other existing tracks, overlapping captions, nonpositive durations, cues beyond the picture and styled subtitles are rejected. Use a plain UTF-8 SRT containing Hangul. Captions cannot be turned off if they are already part of the picture.

The [test suite](tests/test_track.py) creates synthetic media locally with libx264 and AAC. It checks the original compressed video and audio, Korean language tag, text, timing, refusal to overwrite and failure cleanup. Run `python3 -B tests/test_track.py -v`. The helper uses [FFmpeg stream copy](https://ffmpeg.org/ffmpeg.html#Streamcopy) and reads packet timing. The script can verify a file, but cannot judge a translation or predict how a specific player will display it.

## Need the Korean SRT first?

We make CueSeoul. [Request an AI-assisted caption edit for $19](https://cueseoul.minihippo9.chatgpt.site/?src=github#request) for one English clip up to 60 seconds. The package includes a timed Korean SRT, three Korean titles, one description and one revision. Choose **Unpublished** to ask without sharing a private video link. No payment is taken on the form.

The tool and examples were developed with AI assistance. No customer footage is included.

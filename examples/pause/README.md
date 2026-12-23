# What should be on screen at 1.8 seconds?

Nothing. In [this Korean SRT](take.ko.srt) the lights are on, but no one has started the second line.

| Time | Korean | English |
| --- | --- | --- |
| 0.0–1.5 s | 불을 켜요 | Turn on the lights. |
| 1.5–2.3 s | | |
| 2.3–3.5 s | 이제 찍어요 | Let's shoot now. |

This is a small test for people drawing captions with [Remotion's caption helpers](https://www.remotion.dev/docs/captions/create-tiktok-style-captions). It also gives you a reference when you export a selectable MP4 subtitle track. The two workflows use the same timing file.

## Watch the cut

Run [check.mjs](check.mjs) with Node.js 22 in a fresh folder containing the script and the SRT.

```sh
npm install --ignore-scripts --no-audit --no-fund --no-save @remotion/captions@4.0.549
node check.mjs
```

We checked the timestamps at 30 fps on 4.0.549 and 4.0.551. Frame numbering starts at zero. The script evaluates text visibility for 120 frame times. It doesn't render video or use a player.

| Frame | Draw through the page duration | Stop at the last token |
| ---: | --- | --- |
| 44 | 불을 켜요 | 불을 켜요 |
| 45–68 | 불을 켜요 | |
| 69 | 이제 찍어요 | 이제 찍어요 |

### Two separate decisions

**Where should the page change?** Each line in this example has a space inside it. Neither SRT cue starts with a space. Passing the two cues straight from `parseSrt()` to `createTikTokStyleCaptions()` joins them into `불을 켜요이제 찍어요`, even with a 400 ms silence threshold and a 1,200 ms combining window. If you need a page per complete cue, set [pageBreakAfter](https://www.remotion.dev/docs/captions/caption) on the cue. Keep the original spelling and spacing.

To isolate the silence threshold, the test also raises the combining window to 5,000 ms and changes only the start of the second cue. The same 800 ms gap yields one page for `"이제 찍어요"` and two for `" 이제 찍어요"`. The extra space is a test control. No one needs to insert spaces into the SRT.

**When should the text disappear?** As documented, the first page lasts 2,300 ms, until the next page starts. Its last token ends at 1,500 ms. Drawing for the full page duration holds the line for another 24 frames. That's useful for some edits. Here the editor wants a pause.

For an already timed SRT with one complete caption per cue, use the original cue interval directly. Treat the end as exclusive so two adjacent captions never appear on the same frame.

```js
const cue = captions.find(c =>
  c.startMs * fps <= frame * 1000 && frame * 1000 < c.endMs * fps
)
const text = cue?.text ?? ''
```

If you're using pages for highlighting, the test shows how to end each nonempty page at the earlier of its scheduled end and the last token's `toMs`. This assumes ordered, non-overlapping cues and an intentional gap between lines. A word-level transcript needs its own phrase boundaries.

## Verify the MP4 track

From the repository root, start with a clean four-second MP4 called `slate.mp4` and a fresh output path. The helper checks both cues after adding the track.

```sh
python3 skills/korean-caption-track/scripts/add_track.py slate.mp4 examples/pause/take.ko.srt preview.mp4
"${FFMPEG:-ffmpeg}" -hide_banner -loglevel error -i preview.mp4 -map 0:s:0 -f srt -
```

We checked that FFmpeg 9.0 recovered both lines and the original gap. Verify display in the player you ship. This example was developed and tested with AI assistance using original dialogue.

// A two-cue fixture for @remotion/captions. No rendering package is needed.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {parseSrt, createTikTokStyleCaptions} from '@remotion/captions'

const input = readFileSync(new URL('take.ko.srt', import.meta.url), 'utf8')
const {captions} = parseSrt({input, strict: true})
const paginate = rows => createTikTokStyleCaptions({
  captions: rows,
  combineTokensWithinMilliseconds: 1200,
  breakOnSilenceAfterMilliseconds: 400,
}).pages

const automatic = paginate(captions)
const separate = paginate(captions.map(cue => ({...cue, pageBreakAfter: true})))
// Eliminate the duration threshold as an explanation. Vary only the leading
// ASCII space on cue two. This is a control, not an edit to the input file.
const silenceOnly = prefix => createTikTokStyleCaptions({
  captions: [captions[0], {...captions[1], text: prefix + captions[1].text}],
  combineTokensWithinMilliseconds: 5000,
  breakOnSilenceAfterMilliseconds: 400,
}).pages
assert.equal(silenceOnly('').length, 1)
assert.deepEqual(silenceOnly(' ').map(p => p.text), ['불을 켜요', '이제 찍어요'])
assert.deepEqual(automatic.map(p => p.text), ['불을 켜요이제 찍어요'])
assert.deepEqual(separate.map(p => p.text), ['불을 켜요', '이제 찍어요'])
assert.equal(separate[0].durationMs, 2300)
assert.equal(separate[0].tokens.at(-1).toMs, 1500)

// Here each SRT cue is a complete, non-overlapping page. Use its original
// start and end, or stop at the last token when drawing a paginated version.
const findText = (rows, start, end) => frame =>
  rows.find(row => start(row) * 30 <= frame * 1000 && frame * 1000 < end(row) * 30)?.text ?? ''
const byCue = findText(captions, c => c.startMs, c => c.endMs)
const byPage = findText(separate, p => p.startMs, p => p.startMs + p.durationMs)
const byTokenEnd = findText(separate, p => p.startMs,
  p => Math.min(p.startMs + p.durationMs, p.tokens.at(-1).toMs))

let extra = 0
for (let frame = 0; frame < 120; frame++) {
  const expected = frame < 45 ? '불을 켜요' : frame >= 69 && frame < 105 ? '이제 찍어요' : ''
  assert.equal(byCue(frame), expected)
  assert.equal(byTokenEnd(frame), expected)
  if (byPage(frame) !== expected) {
    assert.ok(frame >= 45 && frame < 69)
    assert.equal(byPage(frame), '불을 켜요')
    extra++
  }
}
assert.equal(extra, 24)
console.table([44, 45, 68, 69, 104, 105].map(frame =>
  ({frame, pageDuration: byPage(frame), lastToken: byTokenEnd(frame), originalSrt: byCue(frame)})))
console.log('120 timestamps checked at 30 fps. Page duration alone filled the 24-frame pause.')

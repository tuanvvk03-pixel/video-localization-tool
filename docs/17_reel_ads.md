# 17 — Multi-scene ad reels (Phase I)

Mass-produces the other shape of app ad: a presenter delivers a hook, the picture
cuts away to a screen recording of the app, comes back to the presenter, cuts to
the store install, and ends on a fixed branded outro.

This is a different tool from [16 — batch composite](16_batch_composite.md), not
a mode of it. That one **stacks** assets in one frame — background, presenter and
logo all visible at once. This one **cuts between** them over time. Nothing about
the layout is shared; what is shared is the batch machinery, the stall watchdog
and the encoder benchmark.

## What the reference ads actually are

Measured on 35 finished ads (`D:\UA\Spy ADS\SB252\v5280`), because the structure
that matters is not the one you see first.

The obvious reading is "five scenes stuck together". It is wrong, and building it
that way produces a video that stutters every time it returns to the presenter.

| Measurement | Result |
|---|---|
| Silences longer than 0.35s in a 23.5s ad | **exactly one** — the first 0.45s |
| Per-shot audio level (presenter / app / store) | flat at −11 to −13 dB |
| Outro length across 7 ads | 4.7–5.3s, always |
| Last 3.5s of audio, three different languages | superimposable RMS decay |

One narration track runs unbroken underneath everything. The cutaways are
**B-roll over a continuous take**, so when the picture comes back the presenter
has kept talking. And the outro carries its own music — the narration has already
finished by then.

Two rules follow, and the whole design rests on them:

* **The presenter and the narration share one clock.** A presenter shot covering
  output time 8.0–11.0s shows presenter footage from 8.0–11.0s. It is never
  rewound to fill the gap.
* **Total length = narration + outro.**

## The lip-sync argument for cutting away

In the reference ads the person on camera *is* the narrator, so their mouth
matches by construction. Here the presenter is an AI clip and the narration is a
separate file — measured on the real assets, a 17.2s presenter clip against a
23.8s narration. They cannot match.

That makes the cutaways more than styling: they are what hides the mismatch. It
is the reason `max_presenter_sec` defaults to 4.0s rather than something longer,
and why cutting away often is the right call even when the footage would carry.

## Where the cuts land

`reel_timeline.plan_timeline` is pure — given a body length, a list of pause
times and the clip durations, it returns the schedule. No ffmpeg, no media, so
it is tested directly.

```
P   B   P   B   P   [store]   [outro]
```

1. The store shot is reserved at the end of the body — it is the payoff.
2. The cutaway count is chosen, not fixed: the number whose natural shot lengths
   need the least stretching wins. A 12s narration and a 45s one should not both
   get three cutaways.
3. Ideal boundaries are laid out, the hook taking its length off the top rather
   than shrinking with everything else, and later presenter shots taking more
   than earlier ones (`rhythm_ramp`).
4. Each boundary gets random slack (`cut_jitter_sec`), then snaps to the nearest
   pause in the narration within `snap_window_sec`.
5. Minimum shot lengths are enforced.

### Pace: fewer, longer shots, decelerating

The first pass cut seven shots across an 18s body, averaging 2.6s, and the
closing presenter beat — squeezed between two screen recordings — was the
*shortest* shot in the ad at 1.9s. That reads as flicker, not pace.

The reference ad runs five shots across 18.3s, averaging 3.7s, and makes that
same closing beat its **longest** at 4.4s, right before the store payoff. The
shot-length brackets and `rhythm_ramp` (default 0.55) reproduce that: six body
shots at 3.0-4.0s, with the last presenter beat the longest.

Two details that took a second pass to get right:

* **The ramp applies to presenter shots only.** Ramping the cutaways too pushed
  them past the length of the recording itself, which then had to be slowed by
  up to 20% to cover the shot. The reference's own cutaways were 5.1s then 2.0s
  — not a ramp at all. The presenter clip has no such ceiling.
* **The shot-count cost is asymmetric.** Squashing means more cuts than the shot
  lengths want, and too many cuts reads as flicker while slightly long shots only
  read as calm, so squashing is penalised 1.25x. Symmetric, the choice between
  five and seven shots flipped on a hair.

### Pause detection uses a relative threshold

`detect_pauses` reads each track's own mean level and sets `silencedetect` to
mean + 3 dB. Not a fixed number, and the reason is measured:

| Track | mean | pauses at a fixed −30 dB | pauses at mean+3 dB |
|---|---|---|---|
| `Arabic.mp3` | −25.3 dB | 18 | 18 |
| `bengali.mp3` | −25.0 dB | 10 | 26 |
| `turkey.mp3` | −20.6 dB | 1 | 20 |
| `indo.MP3` | −21.3 dB | **0** | 7 |

`indo.MP3` is mastered hot enough that its quietest moment never dips under an
absolute −30 dB floor. A fixed threshold silently degrades to even spacing on
exactly the tracks that need help most.

Cuts land on the *midpoint* of a silence, not its start — a cut at the start
still clips the tail of the preceding word on some tracks.

### Each output is cut differently

The seed comes from the output's path (crc32, not `hash()` — that is salted per
process and would re-cut every video on restart). So a run of fifty is fifty
differently-timed edits rather than one rhythm with the face swapped, which
matters when the whole point is testing creatives. Deleting one video and
re-rendering gives back the same cut.

Set `--cut-jitter-sec 0` to make every video cut identically.

## Two ffmpeg traps, both measured

### Seeking into a looped input is broken

`-stream_loop -1 -ss X -t D` returns the wrong footage *and* the wrong frame
count. On a 5s ruler clip built from one solid colour per second:

| | expected | got |
|---|---|---|
| `-ss 0 -t 2` | R×10 G×10 | R×10 G×10 ✓ |
| `-ss 3 -t 2` | Y×10 W×10 | Y×10 W×10 **B×2** — 22 frames |
| `-ss 4 -t 3` | W R G | W×10 **B×2** Y×10 W×10 |
| `-ss 12.5 -t 1.5` | B×5 Y×10 | **W×5** G×2 B×10 |

Two constructions are exact, and `reel_compose` picks between them per shot:

* the shot fits inside the clip → `-ss <offset> -t <len>`, no looping;
* the shot runs off the end → `-stream_loop -1` with the range taken by the
  `trim` filter, which wraps correctly.

### One input must never feed both a video and an audio branch

Taking the outro's picture and its audio from the same input **deadlocked 3 of 6
identical renders**, always at the same frame (25.5s of a 28.5s video), with
ffmpeg spinning and the output file frozen. The two branches are wanted 24
seconds apart — the picture only at the end of the xfade chain, the audio as soon
as `amix` starts pulling — so when one branch's queue fills, the demuxer blocks
and starves the other.

Opening the file a second time gives each branch its own demuxer: **16 of 16 runs
completed** after the change. It costs one file handle.
`test_no_input_feeds_both_a_video_and_an_audio_branch` guards it.

### xfade eats the overlap

Chaining N shots with transition duration D loses (N−1)·D from the total, which
would leave the picture about a second short of the narration on a six-cut ad.
Every shot after the first therefore carries D extra frames at its head
(`Segment.material`) and its source offset is pulled back by D, so the content
still lands where the schedule says.

The same arithmetic is why the store shot and the outro are capped at
`clip − D`: asking for a clip's full length makes it wrap, and the first real
render ended with the install completing and then jumping back to the *Install*
button for the last quarter second.

## When the narration outlasts the footage

The common case, not the exception: 31 of the 51 presenter clips measured are
12.4s against narrations of 17.7-26.9s. Three things carry the difference, and
only the third needed building.

**The cutaways do most of the work.** Because the presenter is only on screen in
pieces, a 12.4s clip covers a 26.9s narration with room to spare — measured, it
accumulates 11.3s of screen time out of the 12.4s available. The planner adds
cutaways as the narration grows (7, 9 and 11 shots for the five real narration
lengths), so the presenter's share stays roughly flat.

**Screen recordings repeat, and only more recordings fix that.** A single 5.0s
recording has to fill 9.2s (Arabic) to 12.9s (bengali) of cutaway. Each shot
takes a different offset so the framing differs, but it is the same footage two
or three times. Adding recordings to the pool is the real answer; the planner
rotates through them.

**The presenter clip's loop seam is hidden behind a cutaway.** A short clip wraps
back to its first frame at every multiple of its own length, and left alone that
seam lands *inside* a presenter shot — the person visibly jumps back
mid-sentence. It happened in all three of the first cases examined.

The fix is not to move the cut but to slide where the clip *starts*, which
offsets every seam together at no cost to the rhythm: pause-snapping is
untouched, and a talking-head loop has no privileged first frame. Nudging cuts
was tried first and could not rescue the last presenter shot before the store
capture, whose end is a fixed boundary; it left seams exposed for up to 1.07s.

Measured over 440 combinations (presenter clips of 6-49s against all five real
narrations, eight seeds each):

| | exposed shots | total exposed |
|---|---|---|
| before | 64 | up to 1.07s each |
| moving cuts | 64 | up to 1.07s each |
| **sliding the clip's start** | **16** | 5.7s, all at a 8s clip |

Every real clip length is clean, and 81 of 144 realistic combinations need a
shift of only 0.2-0.9s to get there. When no offset can hide every seam — a clip
that wraps more often than the cutaways can cover — the plan says so in its
notes rather than shipping it quietly.

## Presenter over a background video

By default a presenter shot fills the frame with the clip as it is. Given a
background video, those shots become the *composite* look instead: the background
fills the frame and the presenter is keyed onto it at an anchor — the same
arrangement [16 — batch composite](16_batch_composite.md) produces, and
deliberately the same code path for the key, because the same clips feed both
tools. A key tuned in one has to mean the same thing in the other.

Measured on the real assets: every one of the AI presenter clips sampled sits on
RGB (0,0,0), so `presenter_key: "auto"` keys that black matte out of them with no
configuration at all. Clips that carry real alpha are used as-is, and a WebM/VP9
cut-out is decoded with `libvpx-vp9` because ffmpeg's native decoder silently
drops the alpha plane.

**Only presenter shots are composited.** A screen recording keyed onto a
background would be nonsense, and the outro is a finished asset.

### The hook gets the designed frame; the rest gets the real footage

`background_scope` defaults to `hook`, which composites the **opening beat
only**. That is the shot which has to stop the scroll, so it is where a designed
frame earns its keep — and cutting back to the presenter's own footage afterwards
reads as a change of scene rather than the same layout four times over. It is
also the cheaper half of the trade: one composited shot per video instead of
four. Set it to `all` for one consistent layout throughout.

Pair it with `presenter_originals`, a folder of the **same takes before the
background was cut out**, matched to the presenter clips by filename. Presenter
shots the background does not cover then play the original instead of the keyed
version: a different look on screen, still the same person, still in step —
because both are the same take and the presenter runs on body time.

**Which folder is which matters, and getting it wrong renders silently.** The
presenter pool holds the **cut-out** version — that is what gets keyed onto the
background — and `presenter_originals` holds the untouched take. Swap them and
colorkey finds no matte, so the presenter pastes over the background as an opaque
rectangle: a broken video that still renders and still reports success.
`looks_like_a_cutout` samples the **top edge** and warns when a clip about to be
keyed onto black is not black there.

Only the top edge, and that is the whole trick. These are vertical portraits, so
the subject fills the lower half from side to side. Measured across 27 real
cut-outs, the bottom corners were black in only 12 and 13 of them, while
top-left was black in 27, top-right in 26 and top-centre in 25 — and across the
27 untouched takes of the same shoots, not one of those three points was black.
Two of three separates them cleanly. The four-corner rule this replaced was
generalised from a single clip and rejected 11 of the 27 genuine cut-outs.

The one remaining false alarm is a tight close-up whose subject fills the frame
edge to edge, which is worth hearing about anyway: composited, almost none of the
background will show.

The two versions must therefore be the *same length*. `prepare_reel` compares
them and warns when they differ by more than 0.25s, because a mismatch shows up
as the presenter jumping between shots. A presenter with no matching original
simply keeps using the keyed clip, so a partial folder is fine.

Backgrounds are a **pool, not a third axis**. Crossing them in would turn a
255-video run into 765; instead each output picks one from its own seed, which
varies the batch without changing its size — and re-rendering one video picks the
same background again.

The background runs on body time like the presenter does, so it does not restart
every time the picture returns from a cutaway.

`background_scope` decides which shots are composited;
`presenter_anchor`, `presenter_scale`, `presenter_margin_x/y` place the presenter;
`presenter_key`, `presenter_key_similarity`, `presenter_key_blend`,
`presenter_key_choke` and `presenter_key_feather` are the composite generator's
key controls under their reel names. The reasoning behind those defaults — why
the key is tight and the rim is removed spatially rather than chromatically —
lives in `composite_settings` and is not repeated here.

Audio is untouched by this: the narration is still the clock, and the background
video's own audio is not mixed in.

## Everything except a starting point is optional

| Left out | What happens |
|---|---|
| narration | the presenter's own audio carries it, and their clip length sets the duration |
| presenter | the recordings carry the whole body |
| screen recordings | one continuous presenter shot |
| store capture | dropped; also dropped automatically when the narration is too short to show it properly |
| outro | the video stops when the narration does |
| music | not mixed |

A presenter clip **or** a screen recording is the one hard requirement.

## Quality settings worth knowing

**`broll_scale` (default 0.92)** — how much of the frame the screen recordings
occupy. At 1.0 they fill it edge to edge, which is what the reference ads do and
what the recording's own 9:16 gives for free — source and output are both exactly
9:16 (1440x2560 into 1080x1920), so nothing is cropped at all. Below 1.0 the
recording is centred over a blurred, darkened copy of itself, which reads as a
phone screen inside the ad rather than as the ad itself.

The blur is not a stylistic flourish: a solid surround would have to be guessed
and would fight whatever theme the app is using, while a blurred copy of the shot
is always in key with it.

Both the app-list and the store recordings get this, because both are phone
screens. The presenter and the outro never do.

**`broll_zoom` (default 1.06)** — a slow push-in so a static app screen does not
look frozen. The input is first fitted to `w·zoom × h·zoom`, so zoompan's
tightest crop is exactly the output size and its widest is a downscale: against
1440×2560 sources and a 1080×1920 output it never upscales, and costs no
sharpness at all.

**Frame size (default 1080×1920)** — the reference masters are 720×1280, which
throws away resolution the sources already have: every presenter clip in
`D:\TL\AI` and both screen recordings are 1440×2560, so 1080 is a downscale for
all of them. The one exception is the outro (`D:\DL\Outro\sb236.mp4`), which is
720×1280 and gets upscaled 1.5×; its text stays legible but softer than the body.
Re-exporting the outro at 1080×1920 is the only way to fix that, and it is worth
doing once.

Scaling uses **lanczos**, not bicubic, because both directions are in play here —
1440→1080 downscales keep more detail, and the 720→1080 outro upscale is where
bicubic is most obviously soft. The encoder is the bottleneck on this workload,
so it costs nothing measurable.

**`outro_fade_out_sec` (default 0.4)** — the supplied outro's music runs at
−18 dB right to its last sample, so the finished ad would stop mid-note. Measured
on a real render, the fade drops the final 0.15s from −15.3 dB to −28.0 dB. Set
it to 0 to leave the clip's audio exactly as authored.

**`outro_match_loudness` (default on)** — the outro is a fixed asset mastered
independently of the narration, so the ad jumps in volume when the music takes
over. Caught on the 51-video pass: the outro came in **+2.6 LU** above the body,
and matching brings it to −0.4 LU.

The yardstick is LUFS, not RMS, and the difference is not academic: on the same
pair, RMS put the outro 5.3 dB above the body — roughly twice the real gap —
because speech has gaps between words and music does not. Trimming by the RMS
figure would have left the outro noticeably too quiet.

The measurement is per asset, and a batch shares one narration and one outro
across every presenter, so it costs two ffmpeg passes for the whole run rather
than two per video. `outro_gain_db` is a manual trim applied on top of the match,
and the trim actually applied is reported in the run's warnings.

**A cutaway is never planned longer than the recording holds.** `max_broll_sec`
is tightened to the shortest recording minus one transition. Jitter and the ramp
are applied after that, so a shot can still overshoot slightly; measured across
440 cutaways, 98.9% needed nothing at all and the worst case was 12.7%. Those the
renderer covers by *slowing the clip to fit* rather than looping it — a scroll
that snaps back to the top mid-shot reads as a glitch, a 2% slowdown does not.
Past `MAX_BROLL_STRETCH` (1.5x) it would look like slow motion, so looping is
then the lesser evil and the plan says so.

**Several screen recordings beat one.** Cutaways rotate through the pool in
order, so two recordings give the first cutaway one and the second the other,
then back to the first. With a single 5s recording and three ~3s cutaways there
is not enough distinct footage: the planner takes the clip's tail when a shot
will not fit rather than restarting at zero every time, but that is damage
control, not a substitute.

## CLI

```bash
python -m engine.run_reel_stage \
    --presenters ./AI \
    --voices     ./Sound \
    --broll      ./DL/Show \
    --store      ./DL/Store/install.mp4 \
    --outro      ./outro.mp4 \
    --out-dir    ./output \
    --output-size 1080x1920 \
    --group-by voice \
    --video-encoder h264_qsv --max-workers 2
```

`--dry-run` prints the planned filenames without rendering. Existing outputs are
skipped unless `--overwrite`, and resume is safe: only files carrying an MP4
`moov` atom count as finished, so a batch killed mid-encode re-renders its
truncated files rather than accepting them.

`--timeout-per-video 0` (the default) scales the ceiling to the work —
`max(180s, 20 × finished length)`. Failed renders retry twice, and the partial
file is deleted first.

## HTTP API

| Endpoint | Purpose |
|---|---|
| `POST /api/reel/defaults` | Settings schema, transitions, anchors, accepted extensions |
| `POST /api/reel/plan` | Dry run — how many videos, under what names |
| `POST /api/reel/preview` | The actual cut schedule for one of them |
| `POST /api/reel/start` | Queue the batch; returns a job id |
| `POST /api/reel/progress` | Per-video progress (`out_dir` keys the batch) |
| `POST /api/reel/cancel` | Stop; in-flight renders finish, queued ones drop |

A batch is keyed by its output directory, so two runs writing to the same folder
are mutually exclusive.

`/preview` exists so the screen can draw the real schedule. It runs the actual
planner rather than re-deriving it in TypeScript — a second copy would drift from
the Python one the first time either changed, and the schedule *is* the product
here.

Encoder benchmarking is deliberately not duplicated: `/api/composite/machine` and
`/api/composite/benchmark/*` measure the same encoders on the same hardware.

## UI

Top-bar mode **"Video quảng cáo"** → `frontend/src/screens/reel/Reel.svelte`.

The composite screen's centrepiece is a 9:16 frame because the decision there is
spatial. Here it is temporal, so the centrepiece is the timeline: a colour-coded
bar showing every shot, its length, and a ♪ on each cut that landed on a pause.

## Measured performance

i7-13620H, 1080×1920, a 28.5s output with 9 shots:

| Configuration | Time |
|---|---|
| libx264, push-in + transitions | 19.1s |
| libx264, no push-in | 20.9s |
| libx264, hard cuts | 18.7s |
| libx264, neither | 17.9s |
| **h264_qsv, push-in + transitions** | **10.1s** |
| h264_qsv, no push-in | 8.4s |

With libx264 the encoder is the bottleneck and the filters are free — turning off
the push-in and the transitions saves nothing worth having. QSV roughly halves
it, and there the push-in costs about 1.7s.

Worker count barely matters, because the encoder is already saturated. Four
videos, same assets, wall-clock seconds per video:

| Encoder | 1 worker | 2 workers | 3 workers |
|---|---|---|---|
| `h264_qsv` | 6.2s | **6.1s** | 6.5s |
| `libx264` | 16.7s | 16.1s | 16.9s |

So the encoder is the only choice worth making here: on a 255-video run that is
roughly 26 minutes against 70. Raising workers past 2 buys nothing and costs
memory — each 1080x1920 render holds about 1 GB.

## Testing

- `engine/tests/test_phase32_reel.py` — 60 tests. Pure: the timeline is planned
  from numbers and the ffmpeg command is asserted as a string, so it needs
  neither ffmpeg nor media.

```bash
python -m unittest engine.tests.test_phase32_reel
```

## Known limits

- The cutaway pattern always starts on the presenter and always ends on the store
  shot. There is no way to script a different order.
- `transition: "auto"` settles on one effect per video. A different effect on
  every cut (`"varied"`) is available but reads as restless.
- Transitions come from ffmpeg's `xfade` set. The reference ads use CapCut's
  animated overlays (a paint wipe, a light leak); those are assets, not filters,
  and are not supported.
- Zooms are centred. There is no pan, and no way to point the push-in at a
  particular part of the screen recording.
- One narration per video. Stitching several together is not implemented.

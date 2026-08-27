# 16 — Batch composite generator (Phase H)

Mass-produces ad creatives by stacking a shared background, an alpha/keyed
presenter clip, a logo and a voice-over into one vertical video — the layout an
editor would otherwise rebuild by hand in CapCut for every language and every
presenter take.

A run is a **cartesian product**: every background × every presenter clip ×
every voice-over. Two backgrounds, fifty presenters and four language tracks
give four hundred finished videos from one click. Background is the outer loop,
so a run stopped halfway has full coverage of the first background rather than a
thin slice of each.

## Output layout

`group_by` decides the folder structure, and defaults to `voice` — a batch is
handed off per language, so one folder per sound track is what actually gets
uploaded. Four hundred files in one flat directory is not something anyone can
work with.

```
output/
  Arabic/            <- every video using Arabic.mp3
    0816-1.mp4
    0816-10.mp4
  Indo_moi/
    0816-1.mp4
```

The component a folder is named after is dropped from the filename, so it reads
`Arabic/0816-1.mp4`, not `Arabic/0816-1__Arabic.mp4`. Set `group_by` to
`background` to split by background instead, or `none` for a flat folder named
`<background>__<presenter>__<voice>.mp4`. The background part is dropped when
there is only one, and every component is slug-capped so a 60-char downloaded
filename cannot blow up the path.

Names only need to be unique inside their own folder, so the collision check is
per-directory.

This is *not* part of the localization pipeline. It shares nothing with a job
workspace: a batch is described entirely by the asset paths you hand it.

---

## Layout

```
┌──────────────────────────┐
│  logo            ▲ anchor│   ← logo image, anchored + scaled
│                          │
│      background video    │   ← muted, looped to cover the voice-over
│                          │
│  ╭────╮                  │
│  │ AI │                  │   ← presenter, background removed,
│  ╰────╯                  │     anchored + scaled
└──────────────────────────┘
   audio = voice-over  +  looped BGM
```

## Everything except a background is optional

Only the background video is required. Presenter clip, voice-over, logo and music
can each be left out, and the batch adapts:

| Left out | What happens |
|---|---|
| voice-over | the background's own length sets the duration, and its audio can carry the video (see below). Grouping by voice falls back to flat. |
| presenter | background + logo only |
| logo / music | simply not drawn / not mixed |

The audio mix takes whatever exists - background track, voice-over, music - at
the levels set for each. `background_gain_db` defaults to `-60` (left out
entirely) because the usual creative is narrated, but it is a level rather than a
switch: raise it to keep the source audio, which is the point of a batch that has
no voice-over at all. If every source is off, a silent track is still generated -
several ad platforms reject or silently re-encode a video with no audio stream.

## Duration policy

**The voice-over is the master clock** when there is one. Its length decides the
output length. Without a voice-over the background's own length is used: every
other input loops indefinitely, so anything else would either cut the background
mid-way or repeat it for no reason.

Background and presenter clips are looped with `-stream_loop -1` and cut by the
output `-t`, so a 5s background under a 12.5s voice-over simply repeats — the
same result as duplicating a clip along the timeline, without intermediate
files. A clip *longer* than the voice-over is truncated.

`tail_padding_sec` appends silence after the last word (the picture keeps
running) when a CTA needs room to breathe.

## Background removal

`.mp4`/H.264 cannot carry an alpha channel, so a background-removed presenter is
usually exported flattened onto solid black. Both shapes are handled:

| Source | What happens |
|---|---|
| `.webm` VP9 with `alpha_mode=1` | Alpha is used. **Decoded with `libvpx-vp9`** — ffmpeg's native vp9 decoder silently drops the alpha plane and the clip would paste as an opaque rectangle. |
| `.mov` ProRes 4444 (`yuva444p`) | Alpha is used; the native decoder keeps it. |
| `.mp4`/`.mkv` cut-out on black | `colorkey` removes the black matte. |

`overlay_key` controls this:

- `auto` *(default)* — use the clip's alpha if it has one, otherwise key black.
  A no-alpha clip pasted unkeyed would be an opaque box, so black is the better
  failure mode.
- `none` — trust the embedded alpha only.
- `black` / `green` / `#RRGGBB` — key that colour.

### Why the key is tight *and* the edge is cleaned separately

A tight key and a clean silhouette cannot both come from a threshold, because a
near-black pixel is ambiguous by colour alone - matte, or dark clothing. Measured
both ways on the same clip:

| | black top | dark hair rim |
|---|---|---|
| loose key (0.01 / 0.12) | **deleted** - background visible through the torso | clean |
| tight key (0.02 / 0.01) | solid | **dark outline** around hair and shoulders |

A premultiplied-alpha reconstruction was tried too (alpha from the max channel,
then `unpremultiply`, which is mathematically correct for content composited over
black) and failed the same way as the loose key: it makes genuinely dark parts of
the subject semi-transparent.

So the classification stays chromatic and tight, and the rim is removed
*spatially* afterwards: `overlay_key_choke` erodes the alpha edge inward past the
rim, `overlay_key_feather` softens what is left. Both are restricted to the alpha
plane (`threshold0..2=0`, `planes=8`) so colour is never touched. Set either to 0
to disable.

`overlay_key_similarity` (default `0.02`) and `overlay_key_blend` (default
`0.01`) are deliberately tight. colorkey keys a pixel when
`sqrt((r²+g²+b²)/(3·255²)) < similarity`, and measured on a real clip:

| | RGB | distance |
|---|---|---|
| clean matte | ~0 | 0.000–0.020 |
| darkest hair | (29,15,16) | 0.082 |
| black top | (35,12,13) | 0.089 |

The original `0.10` cut straight through that band — a presenter in a black top
came out with the background showing through her torso, and dark hair had holes
punched in it. `blend` must stay narrow too, or hair only reaches partial opacity
partway up the ramp. The failure is asymmetric: too loose silently deletes the
subject, too tight leaves a little matte residue you can see and fix.

## CLI

```bash
python -m engine.run_composite_stage \
    --background ./Background \
    --overlays   ./AI \
    --voices     ./Sound \
    --logo       logo.png \
    --bgm        nhac.mp3 \
    --out-dir    ./output \
    --output-size 1080x1920 \
    --overlay-anchor bottom-left --overlay-scale 0.45 --overlay-margin 0 \
    --group-by voice \
    --video-encoder h264_qsv --max-workers 2
```

`--background` takes a single file or a folder. **Pin `--output-size` whenever
backgrounds are mixed**: without it the frame is derived from each background's
own short edge, so a 360×640 source silently yields a 360×640 output.

`--dry-run` prints the planned filenames without rendering. `--group-by` picks
the folder layout (see *Output layout* above). Existing files are skipped unless
`--overwrite`.

`--timeout-per-video 0` (recommended) scales the ceiling to the work —
`max(180s, 20x duration)` — so a wedged render is reported in minutes instead of
stalling for half an hour. Failed or timed-out renders are retried once, and the
partial file is deleted first so a resume never mistakes it for a finished one.

Resume is safe: re-running skips only outputs that carry an MP4 `moov` atom. A
batch killed mid-encode leaves truncated files, and those are re-rendered rather
than silently accepted.

## HTTP API

| Endpoint | Purpose |
|---|---|
| `POST /api/composite/defaults` | Settings schema, anchors, accepted extensions |
| `POST /api/composite/plan` | Dry run — how many videos, under what names |
| `POST /api/composite/start` | Queue the batch; returns a job id |
| `POST /api/composite/progress` | Per-video progress (`out_dir` keys the batch) |
| `POST /api/composite/cancel` | Stop; in-flight renders finish, queued ones drop |

A batch is keyed by its **output directory**, so two runs writing to the same
folder are mutually exclusive.

## UI

Top-bar mode **"Ghép video"** → `frontend/src/screens/composite/Composite.svelte`.

## Picking workers and encoder — measure, don't guess

```bash
python scripts/composite_benchmark.py --assets test --encoders
```

Scans the machine, **trial-renders with each encoder** (ffmpeg lists encoders it
cannot run), then times real batches at several worker counts and prints the
flags to use. Add `--json out.json` to keep the numbers.

Measured on a i7-13620H / 16GB / RTX 3050 laptop, 1080x1920 output:

| Encoder | Best workers | Per 10s video | Note |
|---|---|---|---|
| `h264_qsv` (Intel Quick Sync) | 2 | **1.7s** | 3.6x faster; degrades past 2-3 workers (session limits) |
| `libx264` | any | 5.8-6.2s | flat across worker counts - x264 already threads internally |
| `h264_nvenc` | — | — | listed but unusable: driver older than the ffmpeg build requires |
| `h264_amf` | — | — | listed but unusable: no AMD GPU |

Two things that table makes concrete:

* **Listing is not availability.** `-encoders` advertised NVENC on a machine
  whose driver could not run it. Only a trial render tells the truth.
* **More workers is not faster.** libx264 is flat because it already saturates
  the cores from one process; extra workers only add memory pressure. QSV peaks
  at 2 and then falls off.

Select the winner with `--video-encoder h264_qsv --max-workers 2`.

## Concurrency

Defaults to a conservative worker count (CPU-based, capped at 2 by default,
8 max). Run the benchmark above rather than trusting the default.

Two hard-won robustness rules, both from a 408-video run that deadlocked at 44
with every process — children *and* parent — sitting at 0% CPU:

* **ffmpeg output goes to temp files, never pipes.** Concurrent `Popen` calls on
  Windows can leave one child holding another's pipe handles; the parent's
  reader then never sees EOF and the batch wedges.
* **`-nostdin` on every invocation**, so parallel processes cannot contend for
  the parent's stdin.

Memory, not cores, is the real ceiling: each 1080×1920 render holds ~1GB. On a
16GB machine the commit charge hit 93% at 6 workers and the run stalled, while
4 workers finished faster (11.7s vs 18.7s per video).

## Shipping a desktop build

```bash
make build-desktop        # fetch binaries -> PyInstaller -> verify
make verify-desktop       # re-check an existing dist/VLTool
```

Produces `dist/VLTool/` (~0.9 GB, one-dir). It uses `packaging/vltool.spec`, the
lean shell: the composite generator needs only ffmpeg, so torch / coqui-tts /
Demucs stay out. `vltool_full.spec` bundles those and is multi-GB - build it only
when XTTS voice cloning or Demucs keep-music has to work offline.

**`tkinter` must never be added back to the spec's `excludes`.** It was excluded
to save a few MB, but `desktop/server_pickers.py` opens every file/folder dialog
through it. On the build machine nothing looks wrong, because the system Python
has tkinter; in the shipped bundle every "Browse" button in the composite screen
dies. This is the exact class of bug that only appears after the app is copied to
another machine.

`scripts/verify_desktop_build.py` is the guard against that class. Running the
app where it was built proves little - the repo is still on disk, a virtualenv is
active, `FFMPEG_BIN` may be exported. So it boots `VLTool.exe --server-only` with
those stripped, from an unrelated working directory, and renders a real video
through the bundle's own ffmpeg. It also asserts `app_settings.json`,
`.cloud_session.json` and `.env` are absent - the session file holds a live login
cookie and must never ship.

## Testing

- `engine/tests/test_phase30_composite.py` — 44 tests. Pure: asserts the
  filtergraph as a string and plans batches against touch-files, so it needs
  neither ffmpeg nor media.
- `scripts/composite_smoke.py` — end-to-end. Synthesizes real media, runs a
  batch, then verifies by pixel sampling that the background shows through the
  presenter's transparent area, and by PSNR that the background loops in phase
  (frames one cycle apart match; out-of-phase frames do not).

```bash
python -m unittest engine.tests.test_phase30_composite
python scripts/composite_smoke.py
```

## Known limits

- Loops restart with a hard cut; there is no crossfade or ping-pong.
- `transform_speed` retimes the picture only — the voice-over is the clock and
  the presenter is never lip-synced to it. Do not use this feature on footage
  that *is* lip-synced to the voice track.
- One presenter clip per output. Concatenating several presenters into a single
  video to cover a long voice-over is not implemented.

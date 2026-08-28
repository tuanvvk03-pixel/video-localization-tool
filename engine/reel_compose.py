"""I3 — render one multi-scene ad reel from a Timeline.

Every shot becomes its own ffmpeg input, normalized to the output frame, and the
shots are joined with an xfade chain. Two things in here are load-bearing and
were established by measurement rather than by reading the docs:

**Seeking into a looped input is broken.** ``-stream_loop -1 -ss X -t D`` returns
the wrong footage and the wrong number of frames. On a 5s ruler clip built from
one solid colour per second, ``-ss 3 -t 2`` produced 22 frames instead of 20 and
wrapped from the 5th second back to the *3rd* instead of the 1st; ``-ss 12.5``
started a whole second early. Two constructions are exact, and this module picks
between them per shot:

  * the shot fits inside the clip -> ``-ss <offset> -t <len>``, no looping;
  * the shot runs off the end -> ``-stream_loop -1`` with the range taken by the
    ``trim`` filter instead, which wraps correctly.

**xfade eats the overlap.** Chaining N shots with duration D loses (N-1)*D from
the total, which would leave the picture short of the narration by roughly a
second on a six-cut ad. Each shot after the first therefore carries D extra
frames at its head (``Segment.material``), and its source offset is pulled back
by D so the content still lands where the schedule says it should.

**The outro's picture and its audio must be separate inputs.** Taking both from
one input deadlocked the render at 25.5s of a 28.5s video in 3 of 6 identical
runs - always at the same frame, with ffmpeg spinning and the output file frozen.
The two branches of that input are wanted 24 seconds apart: the picture only at
the very end of the xfade chain, the audio as soon as amix starts pulling. When
one branch's queue fills, the demuxer blocks and starves the other. Opening the
file a second time gives each branch its own demuxer and the deadlock goes away -
16 of 16 runs completed after the change, 3 of 6 before it. It costs one extra
file handle. This is why no input in here ever feeds both a video and an audio
branch.
"""
from __future__ import annotations

import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from engine.composite_settings import (
    anchor_expression,
    encoder_quality_args,
    resolve_key_colour,
)
from engine.reel_settings import MAX_LOUDNESS_MATCH_DB, normalize_reel_settings
from engine.reel_timeline import (
    OUTRO,
    PRESENTER,
    STORE,
    ReelTimelineError,
    Timeline,
    broll_key,
    detect_pauses,
    looks_like_a_cutout,
    measure_loudness,
    plan_timeline,
    validate_timeline,
)
from engine.video_composite import (
    DEFAULT_STALL_AFTER_SEC,
    _has_audio_stream,
    probe_alpha_source,
    _run_watched,
    probe_audio_duration,
    probe_video,
)

_AR = 48000
_ACH = "stereo"
_ANORM = f"aresample={_AR},aformat=sample_fmts=fltp:channel_layouts={_ACH}"

# Below this the audio source is treated as absent rather than quiet.
MUTED_GAIN_DB = -59.9

# How far a screen recording may be slowed to cover a shot longer than itself.
# Past this it looks like slow motion, and looping is the lesser evil.
MAX_BROLL_STRETCH = 1.5


class ReelComposeError(RuntimeError):
    pass


def _fmt(x: float) -> str:
    return f"{x:.4f}"


def _cover_chain(w: int, h: int) -> str:
    """Fill a w*h frame from any aspect ratio, cropping the overflow.

    lanczos rather than bicubic because both directions here need it: the
    presenter clips and screen recordings are 1440x2560 against a 1080x1920
    output (a downscale, where lanczos keeps more detail), and a 720x1280 outro
    is an upscale, where bicubic is visibly softer. The encoder is the
    bottleneck on this workload, so it costs nothing measurable.
    """
    return (
        f"scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,"
        f"crop={w}:{h}"
    )


def _zoom_chain(w: int, h: int, fps: float, zoom: float, frames: int) -> str:
    """Slow centred push-in that never upscales.

    The input is first fitted to w*zoom by h*zoom, so zoompan's tightest crop is
    still exactly the output size and its widest is a downscale. On the 1440x2560
    screen recordings against a 1080x1920 output that is entirely headroom the
    source already has - the push costs no sharpness at all.
    """
    zw, zh = int(w * zoom) // 2 * 2, int(h * zoom) // 2 * 2
    # zoompan has no "total frames" variable, so the per-frame step is worked out
    # here where the shot length is known.
    step = (zoom - 1.0) / max(1, frames - 1)
    return (
        f"{_cover_chain(zw, zh)},"
        f"zoompan=z='min(1+{step:.8f}*on\\,{zoom:.4f})'"
        f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
        f":d=1:s={w}x{h}:fps={fps:g}"
    )


def _open(
    cmd: list[str], src: Path, clip_dur: float, source_start: float,
    material: float, *, may_stretch: bool,
) -> str:
    """Append the input for one shot and return the filter prefix it needs.

    Three constructions, picked per shot (see the module docstring):

    * the shot fits inside the clip -> a plain input seek;
    * it runs off the end -> ``-stream_loop`` with the range taken by ``trim``,
      because ``-ss`` on a looped input returns the wrong frames;
    * it is longer than the whole clip -> slow the clip to cover it, which only
      screen recordings allow. A scroll that snaps back to the top mid-shot is a
      glitch; a 2% slowdown is not.
    """
    offset = source_start % clip_dur if clip_dur > 0 else 0.0
    if may_stretch and material > clip_dur + 1e-3:
        ratio = material / clip_dur
        if ratio <= MAX_BROLL_STRETCH:
            cmd += ["-i", str(src)]
            return (f"setpts=PTS*{ratio:.6f},"
                    f"trim=start=0:end={_fmt(material)},setpts=PTS-STARTPTS,")
    if offset + material > clip_dur + 1e-3:
        cmd += ["-stream_loop", "-1", "-i", str(src)]
        return (f"trim=start={_fmt(offset)}:end={_fmt(offset + material)},"
                "setpts=PTS-STARTPTS,")
    cmd += ["-ss", _fmt(offset), "-t", _fmt(material), "-i", str(src)]
    return "setpts=PTS-STARTPTS,"


def _key_chain(settings: dict[str, Any], key_colour: str | None) -> str:
    """Background removal for a presenter laid over a background video.

    Identical to the batch composite generator's, deliberately: the same clips
    feed both tools, so a key tuned in one must mean the same thing in the other.
    The classification stays chromatic and tight while the rim is removed
    spatially afterwards - see composite_settings for why loosening the key
    instead deletes dark clothing.
    """
    chain = "format=rgba"
    if not key_colour:
        return chain
    sim = float(settings["presenter_key_similarity"])
    blend = float(settings["presenter_key_blend"])
    chain += f",colorkey={key_colour}:{sim:.4f}:{blend:.4f}"
    for _ in range(int(settings["presenter_key_choke"])):
        chain += ",erosion=threshold0=0:threshold1=0:threshold2=0:threshold3=255"
    feather = float(settings["presenter_key_feather"])
    if feather > 1e-6:
        chain += f",gblur=sigma={feather:.3f}:steps=1:planes=8"
    return chain


def build_reel_command(
    *,
    timeline: Timeline,
    sources: dict[str, Path],
    clip_durations: dict[str, float],
    voice: Path | None,
    bgm: Path | None,
    outro_has_audio: bool,
    presenter_audio: Path | None = None,
    background: Path | None = None,
    background_dur: float = 0.0,
    presenter_decoder: str | None = None,
    presenter_key_colour: str | None = None,
    presenter_plain: Path | None = None,
    presenter_plain_dur: float = 0.0,
    out_path: Path,
    settings: dict[str, Any],
    ffmpeg: str,
) -> list[str]:
    """Assemble the ffmpeg command for one reel. Pure: touches no files."""
    w = int(settings["output_width"])
    h = int(settings["output_height"])
    fps = float(settings["output_fps"])
    D = float(settings["transition_sec"])
    zoom = float(settings["broll_zoom"])
    total = timeline.total_sec

    scale = float(settings.get("broll_scale") or 1.0)

    # Which presenter shots sit on the background. "hook" composites only the
    # opening beat: that is the shot that has to stop the scroll, and cutting
    # back to the presenter's own footage afterwards reads as a change of scene
    # rather than the same layout four times.
    hook_only = str(settings.get("background_scope") or "hook") == "hook"
    first_presenter = next(
        (n for n, seg in enumerate(timeline.segments) if seg.role == "presenter"),
        -1,
    )

    cmd: list[str] = [ffmpeg, "-nostdin", "-hide_banner", "-y"]
    filters: list[str] = []
    labels: list[str] = []
    idx = 0

    for n, seg in enumerate(timeline.segments):
        src = sources.get(seg.source_key)
        if src is None:
            raise ReelComposeError(f"No file given for {seg.source_key}.")
        clip_dur = float(clip_durations.get(seg.source_key) or 0.0)
        if clip_dur <= 0:
            raise ReelComposeError(f"{src.name} has no usable duration.")

        # A presenter over a background is two inputs, so the background goes
        # in first and the presenter is decoded with whatever its alpha needs.
        bg_pre = ""
        bg_index = -1
        composited = (
            seg.role == "presenter"
            and background is not None
            and (not hook_only or n == first_presenter)
        )
        # A presenter shot that is *not* composited plays the untouched original
        # when one was supplied - same take, so the character stays in sync while
        # the look changes.
        if seg.role == "presenter" and not composited and presenter_plain is not None:
            src, clip_dur = presenter_plain, presenter_plain_dur
        if composited:
            bg_pre = _open(cmd, background, background_dur, seg.source_start,
                           seg.material, may_stretch=False)
            bg_index = idx
            idx += 1
        if composited and presenter_decoder:
            # ffmpeg's native vp9 decoder silently drops the alpha plane, so a
            # WebM cut-out would paste as an opaque rectangle.
            cmd += ["-c:v", presenter_decoder]

        pre = _open(cmd, src, clip_dur, seg.source_start, seg.material,
                    may_stretch=seg.role in ("broll", "store"))

        frames = max(2, int(round(seg.material * fps)))
        is_broll = seg.role in ("broll", "store")
        inset = is_broll and scale < 1.0 - 1e-6
        out_label = f"s{n}"

        if composited:
            ov_w = int(w * float(settings["presenter_scale"])) // 2 * 2
            filters.append(
                f"[{bg_index}:v]{bg_pre}fps={fps:g},{_cover_chain(w, h)},"
                f"setsar=1[pbg{n}]"
            )
            filters.append(
                f"[{idx}:v]{pre}fps={fps:g},scale={ov_w}:-2,"
                f"{_key_chain(settings, presenter_key_colour)}[pov{n}]"
            )
            filters.append(
                f"[pbg{n}][pov{n}]overlay="
                + anchor_expression(
                    str(settings["presenter_anchor"]),
                    margin_x=float(settings["presenter_margin_x"]),
                    margin_y=float(settings["presenter_margin_y"]),
                )
                + f":format=auto,setsar=1,format=yuv420p[{out_label}]"
            )
        elif inset:
            # Shrink the recording inside the frame and fill the surround with a
            # blurred, darkened copy of itself. A solid colour would have to be
            # guessed and would fight whatever the app's own theme is; the blur
            # is always in key with the shot, which is why every phone-in-frame
            # ad layout uses it.
            fw, fh = int(w * scale) // 2 * 2, int(h * scale) // 2 * 2
            fg = (_zoom_chain(fw, fh, fps, zoom, frames)
                  if zoom > 1.0 + 1e-6 else _cover_chain(fw, fh))
            filters.append(f"[{idx}:v]{pre}fps={fps:g},split=2[bg{n}][fg{n}]")
            filters.append(
                f"[bg{n}]{_cover_chain(w, h)},gblur=sigma=22:steps=2,"
                f"eq=brightness=-0.10:saturation=0.85,setsar=1[bgb{n}]"
            )
            filters.append(f"[fg{n}]{fg},setsar=1[fgs{n}]")
            filters.append(
                f"[bgb{n}][fgs{n}]overlay=(W-w)/2:(H-h)/2,"
                f"format=yuv420p[{out_label}]"
            )
        else:
            geom = (_zoom_chain(w, h, fps, zoom, frames)
                    if is_broll and zoom > 1.0 + 1e-6 else _cover_chain(w, h))
            filters.append(
                f"[{idx}:v]{pre}fps={fps:g},{geom},setsar=1,format=yuv420p[{out_label}]"
            )
        labels.append(out_label)
        idx += 1

    # Video: chain the shots. The offset is cumulative *visible* time minus one
    # transition, which is where the blend has to start for the incoming shot to
    # be fully up by its scheduled in-point.
    if len(labels) == 1:
        video_label = labels[0]
    else:
        acc = timeline.segments[0].visible
        current = labels[0]
        for n in range(1, len(labels)):
            seg = timeline.segments[n]
            nxt = f"x{n}"
            if D <= 1e-6:
                filters.append(f"[{current}][{labels[n]}]concat=n=2:v=1:a=0[{nxt}]")
            else:
                filters.append(
                    f"[{current}][{labels[n]}]"
                    f"xfade=transition={seg.transition}:duration={_fmt(D)}"
                    f":offset={_fmt(acc - D)}[{nxt}]"
                )
            acc += seg.visible
            current = nxt
        video_label = current

    # Audio. The narration owns [0, body); the outro's own track owns the rest.
    body = timeline.body_sec
    join_fade = float(settings["audio_join_fade_sec"])
    parts: list[str] = []

    if voice is not None:
        cmd += ["-i", str(voice)]
        chain = f"[{idx}:a]{_ANORM},volume={float(settings['voice_gain_db']):.2f}dB"
        chain += f",atrim=0:{_fmt(body)},asetpts=PTS-STARTPTS"
        if join_fade > 1e-6 and body > join_fade:
            chain += f",afade=t=out:st={_fmt(body - join_fade)}:d={_fmt(join_fade)}"
        filters.append(chain + "[a_voice]")
        parts.append("a_voice")
        idx += 1

    elif presenter_audio is not None:
        # A fresh input rather than the shot inputs: the presenter is on screen
        # in pieces, but their voice has to run unbroken underneath the cutaways.
        cmd += ["-stream_loop", "-1", "-i", str(presenter_audio)]
        chain = f"[{idx}:a]{_ANORM},volume={float(settings['voice_gain_db']):.2f}dB"
        chain += f",atrim=0:{_fmt(body)},asetpts=PTS-STARTPTS"
        if join_fade > 1e-6 and body > join_fade:
            chain += f",afade=t=out:st={_fmt(body - join_fade)}:d={_fmt(join_fade)}"
        filters.append(chain + "[a_voice]")
        parts.append("a_voice")
        idx += 1

    if bgm is not None and float(settings["bgm_gain_db"]) > MUTED_GAIN_DB:
        cmd += ["-stream_loop", "-1", "-i", str(bgm)]
        filters.append(
            f"[{idx}:a]{_ANORM},volume={float(settings['bgm_gain_db']):.2f}dB,"
            f"atrim=0:{_fmt(body)},asetpts=PTS-STARTPTS,"
            f"afade=t=out:st={_fmt(max(0.0, body - 1.5))}:d=1.5[a_bgm]"
        )
        parts.append("a_bgm")
        idx += 1

    if timeline.outro_sec > 1e-6:
        outro_seg = next(
            (n for n, s in enumerate(timeline.segments) if s.role == "outro"), None
        )
        if outro_seg is not None and outro_has_audio:
            # Deliberately a second handle on the same file - see the module
            # docstring. Sharing the shot's input deadlocks half of all runs.
            cmd += ["-i", str(sources[OUTRO])]
            chain = (
                f"[{idx}:a]{_ANORM},"
                f"volume={float(settings['outro_gain_db']):.2f}dB,"
                f"atrim=0:{_fmt(timeline.outro_sec)},asetpts=PTS-STARTPTS"
            )
            idx += 1
            if join_fade > 1e-6:
                chain += f",afade=t=in:st=0:d={_fmt(join_fade)}"
            tail = float(settings.get("outro_fade_out_sec") or 0.0)
            if tail > 1e-6 and timeline.outro_sec > tail:
                chain += (f",afade=t=out:st={_fmt(timeline.outro_sec - tail)}"
                          f":d={_fmt(tail)}")
            chain += f",adelay={int(body * 1000)}:all=1"
            filters.append(chain + "[a_outro]")
            parts.append("a_outro")

    if not parts:
        # Several ad platforms re-encode or reject a video with no audio stream,
        # so silence is generated rather than leaving the track out. anullsrc is
        # a filter source, so it needs no input of its own.
        filters.append(
            f"anullsrc=r={_AR}:cl={_ACH}:d={_fmt(total)},{_ANORM}[a_sil]"
        )
        parts.append("a_sil")

    if len(parts) == 1:
        audio_label = parts[0]
    else:
        filters.append(
            "".join(f"[{p}]" for p in parts)
            + f"amix=inputs={len(parts)}:duration=longest:normalize=0[a_mix]"
        )
        audio_label = "a_mix"
    filters.append(f"[{audio_label}]apad,atrim=0:{_fmt(total)},{_ANORM}[aout]")

    cmd += ["-filter_complex", ";".join(filters)]
    cmd += ["-map", f"[{video_label}]", "-map", "[aout]"]
    cmd += ["-c:v", str(settings["video_encoder"])]
    cmd += encoder_quality_args(
        str(settings["video_encoder"]),
        crf=int(settings["crf"]), preset=str(settings["preset"]),
    )
    cmd += [
        "-pix_fmt", "yuv420p", "-r", f"{fps:g}",
        "-c:a", "aac", "-b:a", "192k", "-ar", str(_AR), "-ac", "2",
        "-t", _fmt(total), "-movflags", "+faststart", str(out_path),
    ]
    return cmd


@dataclass
class PreparedReel:
    """Everything decided before ffmpeg is invoked.

    Split out of render_reel so the UI can show the real cut schedule before
    committing to a batch. A JavaScript re-implementation of the planner would
    drift from this one the first time either changed.
    """
    timeline: Timeline
    settings: dict[str, Any]
    sources: dict[str, Path]
    durations: dict[str, float]
    voice: Path | None
    bgm: Path | None
    outro_has_audio: bool
    presenter_audio: Path | None
    background: Path | None
    background_dur: float
    presenter_decoder: str | None
    presenter_key_colour: str | None
    presenter_plain: Path | None
    presenter_plain_dur: float
    warnings: list[str]


def prepare_reel(
    *,
    presenter: str | Path | None,
    voice: str | Path | None,
    ffmpeg: str,
    ffprobe: str,
    broll: list[str | Path] | None = None,
    store: str | Path | None = None,
    outro: str | Path | None = None,
    bgm: str | Path | None = None,
    background: str | Path | None = None,
    presenter_plain: str | Path | None = None,
    settings: dict[str, Any] | None = None,
    seed: int = 0,
    pauses: list[float] | None = None,
    loudness: dict[str, float | None] | None = None,
) -> PreparedReel:
    """Probe the assets and plan the cut. No rendering, no output file.

    ``pauses`` and ``loudness`` are per-asset measurements the caller may supply.
    A batch shares one narration across every presenter, so measuring them once
    there is the difference between two ffmpeg passes and a hundred.
    """
    cfg = normalize_reel_settings(settings or {})

    pres = Path(presenter) if presenter else None
    vo = Path(voice) if voice else None
    st = Path(store) if store else None
    og = Path(outro) if outro else None
    music = Path(bgm) if bgm else None
    back = Path(background) if background else None
    plain = Path(presenter_plain) if presenter_plain else None
    rolls = [Path(b) for b in (broll or [])]

    named: list[tuple[str, Path | None]] = [
        ("Presenter clip", pres), ("Voice-over", vo), ("Store capture", st),
        ("Outro", og), ("Background music", music), ("Background video", back),
        ("Original presenter clip", plain),
    ] + [(f"B-roll {i + 1}", p) for i, p in enumerate(rolls)]
    for label, p in named:
        if p is not None and not p.is_file():
            raise ReelComposeError(f"{label} not found: {p}")

    if pres is None and not rolls:
        raise ReelComposeError(
            "Need a presenter clip or at least one screen recording to build a reel."
        )

    sources: dict[str, Path] = {}
    durations: dict[str, float] = {}
    warnings: list[str] = []

    def _register(key: str, path: Path) -> float:
        _w, _h, _fps, dur = probe_video(ffprobe, path)
        if dur <= 0.05:
            raise ReelComposeError(f"{path.name} has no usable duration.")
        sources[key], durations[key] = path, dur
        return dur

    presenter_dur = _register(PRESENTER, pres) if pres else None
    broll_pairs: list[tuple[str, float]] = []
    for i, p in enumerate(rolls):
        key = broll_key(i)
        broll_pairs.append((key, _register(key, p)))
    store_pair = (STORE, _register(STORE, st)) if st else None
    outro_dur = _register(OUTRO, og) if og else 0.0

    # The narration is the clock. Without one the presenter's own length is the
    # only honest answer, the same rule the composite generator follows.
    if vo is not None:
        body = probe_audio_duration(ffprobe, vo)
    elif presenter_dur:
        body = presenter_dur
        warnings.append(
            "No voice-over given, so the presenter clip's own length sets the body."
        )
    else:
        body = sum(d for _k, d in broll_pairs)

    if pauses is None and vo is not None:
        pauses = detect_pauses(
            ffmpeg, vo,
            offset_db=float(cfg["pause_offset_db"]),
            min_sec=float(cfg["pause_min_sec"]),
        )
        if not pauses:
            warnings.append(
                f"No pauses detected in {vo.name}; cuts fall on even spacing."
            )
    pauses = pauses or []

    try:
        timeline = plan_timeline(
            body_sec=body, presenter_dur=presenter_dur, broll=broll_pairs,
            store=store_pair, outro_sec=outro_dur, pauses=pauses,
            settings=cfg, seed=seed,
        )
        validate_timeline(timeline)
    except ReelTimelineError as e:
        raise ReelComposeError(str(e)) from e
    warnings.extend(timeline.notes)

    outro_has_audio = bool(og) and _has_audio_stream(ffprobe, og)
    if og and not outro_has_audio:
        warnings.append(f"{og.name} has no audio track; the outro plays silent.")

    # With no voice-over the presenter carries the narration themselves, which is
    # what the reference ads do - the person on camera is the voice.
    presenter_audio = None
    if vo is None and pres is not None and _has_audio_stream(ffprobe, pres):
        presenter_audio = pres
        warnings.append(f"Using {pres.name}'s own audio as the narration.")

    # Match the outro's loudness to the narration's, so the ad does not jump in
    # volume when the music takes over. LUFS, not RMS: speech has gaps between
    # words and music does not, which makes RMS overstate the music by about
    # twice the perceptual difference.
    if cfg["outro_match_loudness"] and vo is not None and og and outro_has_audio:
        given = loudness or {}
        voice_lufs = (given["voice"] if "voice" in given
                      else measure_loudness(ffmpeg, vo))
        outro_lufs = (given["outro"] if "outro" in given
                      else measure_loudness(ffmpeg, og))
        if voice_lufs is not None and outro_lufs is not None:
            delta = max(-MAX_LOUDNESS_MATCH_DB,
                        min(MAX_LOUDNESS_MATCH_DB, voice_lufs - outro_lufs))
            if abs(delta) > 0.2:
                cfg = {**cfg, "outro_gain_db": float(cfg["outro_gain_db"]) + delta}
                warnings.append(
                    f"Outro trimmed {delta:+.1f} dB to match {vo.name} "
                    f"({voice_lufs:.1f} vs {outro_lufs:.1f} LUFS)."
                )

    # Presenter over a background video. Only meaningful when there is a
    # presenter to key; a background with no presenter has nothing to sit under.
    background_dur = 0.0
    presenter_decoder: str | None = None
    presenter_key_colour: str | None = None
    if back is not None and pres is not None:
        _bw, _bh, _bfps, background_dur = probe_video(ffprobe, back)
        if background_dur <= 0.05:
            raise ReelComposeError(f"{back.name} has no usable duration.")
        carries_alpha, presenter_decoder = probe_alpha_source(ffprobe, pres)
        mode = str(cfg["presenter_key"])
        if mode == "auto":
            # A clip with no alpha pasted unkeyed is an opaque rectangle, so
            # black is the better failure mode - and every measured AI clip is
            # a person on RGB (0,0,0).
            presenter_key_colour = None if carries_alpha else "0x000000"
        elif mode != "none":
            presenter_key_colour = resolve_key_colour(mode)
        # Handed the untouched original where the keyed version belongs, the key
        # finds no matte and the presenter pastes as an opaque rectangle - a
        # broken video that still renders and still reports success. Cheap to
        # catch, and impossible to spot in a progress log.
        if presenter_key_colour == "0x000000" and not looks_like_a_cutout(ffmpeg, pres):
            warnings.append(
                f"The top of {pres.name} is not black. Either it is not the "
                "cut-out version - in which case keying it onto the background "
                "pastes a rectangle, and the presenter folder should hold the "
                "cut-out while the untouched take goes in presenter_originals - "
                "or the subject fills the frame so completely that almost none "
                "of the background will show."
            )
        if presenter_key_colour is None and not carries_alpha and mode == "none":
            warnings.append(
                f"{pres.name} has no alpha and no key, so it covers the "
                "background as a solid rectangle."
            )
    elif back is not None:
        warnings.append(
            "A background video was given but there is no presenter to key onto it."
        )
        back = None

    # The un-keyed original of the same take, played on the shots the background
    # does not cover. Its length has to match: the presenter runs on body time,
    # so a different duration puts the two versions out of step with each other
    # and the character stops being the same person at the same moment.
    plain_dur = 0.0
    if plain is not None and pres is not None:
        _pw, _ph, _pfps, plain_dur = probe_video(ffprobe, plain)
        if plain_dur <= 0.05:
            raise ReelComposeError(f"{plain.name} has no usable duration.")
        if presenter_dur and abs(plain_dur - presenter_dur) > 0.25:
            warnings.append(
                f"{plain.name} is {plain_dur:.1f}s but {pres.name} is "
                f"{presenter_dur:.1f}s. They should be the same take, and the "
                "difference will show as the presenter jumping between shots."
            )
    elif plain is not None:
        warnings.append(
            "An original presenter clip was given but there is no presenter to pair it with."
        )
        plain = None

    return PreparedReel(
        timeline=timeline, settings=cfg, sources=sources, durations=durations,
        voice=vo, bgm=music, outro_has_audio=outro_has_audio,
        presenter_audio=presenter_audio, background=back,
        background_dur=background_dur, presenter_decoder=presenter_decoder,
        presenter_key_colour=presenter_key_colour, presenter_plain=plain,
        presenter_plain_dur=plain_dur, warnings=warnings,
    )


def render_reel(
    *,
    presenter: str | Path | None,
    voice: str | Path | None,
    out_path: str | Path,
    ffmpeg: str,
    ffprobe: str,
    broll: list[str | Path] | None = None,
    store: str | Path | None = None,
    outro: str | Path | None = None,
    bgm: str | Path | None = None,
    background: str | Path | None = None,
    presenter_plain: str | Path | None = None,
    settings: dict[str, Any] | None = None,
    seed: int = 0,
    pauses: list[float] | None = None,
    loudness: dict[str, float | None] | None = None,
    timeout: float | None = None,
    stall_after: float = DEFAULT_STALL_AFTER_SEC,
) -> dict[str, Any]:
    """Plan and render one reel. Returns a manifest dict."""
    prepared = prepare_reel(
        presenter=presenter, voice=voice, ffmpeg=ffmpeg, ffprobe=ffprobe,
        broll=broll, store=store, outro=outro, bgm=bgm, background=background,
        presenter_plain=presenter_plain, settings=settings, seed=seed,
        pauses=pauses, loudness=loudness,
    )
    timeline = prepared.timeline
    cfg = prepared.settings
    warnings = list(prepared.warnings)
    out = Path(out_path)

    cmd = build_reel_command(
        timeline=timeline, sources=prepared.sources,
        clip_durations=prepared.durations, voice=prepared.voice,
        bgm=prepared.bgm, outro_has_audio=prepared.outro_has_audio,
        presenter_audio=prepared.presenter_audio,
        background=prepared.background, background_dur=prepared.background_dur,
        presenter_decoder=prepared.presenter_decoder,
        presenter_key_colour=prepared.presenter_key_colour,
        presenter_plain=prepared.presenter_plain,
        presenter_plain_dur=prepared.presenter_plain_dur,
        out_path=out, settings=cfg, ffmpeg=ffmpeg,
    )

    # Scale the ceiling to the work rather than using one flat number: a wedged
    # render is then reported in minutes instead of holding a worker for half an
    # hour, and a genuinely slow one is not killed mid-encode.
    if timeout is None:
        timeout = max(180.0, 20.0 * timeline.total_sec)
    elif timeout <= 0:
        timeout = None

    out.parent.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    with tempfile.TemporaryFile(mode="w+", encoding="utf-8", errors="replace") as log:
        # Output goes to a temp file, never a pipe: concurrent Popen calls on
        # Windows can leave one child holding another's pipe handles and the
        # batch then wedges with every process idle.
        code, stalled, waited = _run_watched(
            cmd, log, timeout=timeout, out_path=out, stall_after=stall_after
        )
        log.seek(0)
        tail = "\n".join(log.read().splitlines()[-25:])

    if code != 0:
        if out.exists():
            try:
                out.unlink()
            except OSError:
                pass
        if stalled:
            raise ReelComposeError(
                f"Render stalled: {out.name} stopped growing for "
                f"{stall_after:.0f}s (gave up after {waited:.0f}s).\n{tail}"
            )
        if code is None:
            raise ReelComposeError(
                f"Render timed out after {waited:.0f}s for {out.name}.\n{tail}"
            )
        raise ReelComposeError(f"ffmpeg failed for {out.name}:\n{tail}")

    return {
        "ok": True,
        "output": str(out),
        "duration_sec": round(timeline.total_sec, 3),
        "body_sec": round(timeline.body_sec, 3),
        "outro_sec": round(timeline.outro_sec, 3),
        "segments": [
            {
                "role": s.role, "source": s.source_key,
                "start": round(s.start, 3), "visible": round(s.visible, 3),
                "source_start": round(s.source_start, 3),
                "transition": s.transition, "snapped": s.snapped,
            }
            for s in timeline.segments
        ],
        "cuts_on_pause": timeline.pauses_used,
        "elapsed_sec": round(time.monotonic() - started, 2),
        "warnings": warnings,
    }


__all__ = [
    "PreparedReel", "ReelComposeError", "build_reel_command",
    "prepare_reel", "render_reel",
]

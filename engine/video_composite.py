"""H2 — composite one ad creative from background + presenter + logo + audio.

Layer order, bottom to top:

    background video  (muted, looped to cover the voice-over)
    presenter clip    (alpha-matted, muted, looped, anchored + scaled)
    logo image        (anchored + scaled)

Audio: voice-over (master clock) mixed with looped BGM.

Everything happens in a *single* ffmpeg invocation. Looping is done with
``-stream_loop -1`` on the inputs rather than by concatenating duplicated
segments: ffmpeg restarts the decoder at EOF and the output ``-t`` caps the
result, which is the same picture an editor gets by duplicating a clip along
the timeline but without writing intermediate files.

The voice-over defines the duration. A shorter background or presenter clip
repeats; a longer one is cut off.
"""
from __future__ import annotations

import json
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

from engine.composite_settings import (
    CompositeSettingsError,
    anchor_expression,
    encoder_quality_args,
    normalize_composite_settings,
    resolve_key_colour,
)

# How long the output file may stay the same size before the render is treated
# as wedged. Measured: under 4-way load a healthy 1080x1920 encode never went
# longer than 5.4s without the file growing, so this is a ~5x margin.
#
# It was 90s first, which turned out to be far too generous. On a 612-video run
# 57 renders wedged (9.3%) and each burned the full 90s before being killed —
# about 85 of the 178 minutes that run took, nearly half. The threshold can be
# aggressive because the failure is cheap and asymmetric: a false kill costs one
# re-render (the retry picks it straight back up), while a missed stall costs the
# whole window with a worker held idle.
DEFAULT_STALL_AFTER_SEC = 30.0

# A gain at or below this counts as "off" and the source is left out of the mix
# entirely, rather than mixed in at an inaudible level.
MUTED_GAIN_DB = -59.9

_AR = 48000  # audio sample rate for the mix
_ACH = "stereo"
_ANORM = f"aresample={_AR},aformat=sample_fmts=fltp:channel_layouts={_ACH}"

# Pixel-format families that carry an alpha plane. ffmpeg spells them
# consistently by prefix (yuva420p, rgba64le, gbrap10le, ya8, ...), so a prefix
# test is enough and stays correct for bit-depth variants.
_ALPHA_PIX_FMT_PREFIXES = (
    "yuva", "rgba", "bgra", "argb", "abgr", "ya8", "ya16", "gbrap", "pal8",
)

# WebM alpha only survives decoding through libvpx; the native decoders discard it.
_LIBVPX_DECODERS = {"vp9": "libvpx-vp9", "vp8": "libvpx"}


class VideoCompositeError(RuntimeError):
    pass


def _even(value: float) -> int:
    n = max(2, int(round(float(value))))
    return n if n % 2 == 0 else n + 1


def _target_dimensions(width: int, height: int, aspect_ratio: str) -> tuple[int, int]:
    """Frame size for an aspect ratio, keyed off the source's short edge.

    Mirrors run_render_stage._target_dimensions so a 9:16 composite and a 9:16
    localized render come out the same size.
    """
    if aspect_ratio == "16:9":
        short = min(width, height)
        return _even(short * 16.0 / 9.0), _even(short)
    if aspect_ratio == "9:16":
        short = min(width, height)
        return _even(short), _even(short * 16.0 / 9.0)
    if aspect_ratio == "1:1":
        short = min(width, height)
        return _even(short), _even(short)
    return _even(width), _even(height)


def _probe_json(ffprobe: str, args: list[str], path: Path) -> dict[str, Any]:
    cmd = [ffprobe, "-v", "error", *args, "-of", "json", str(path)]
    proc = subprocess.run(
        cmd, capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    if proc.returncode != 0:
        raise VideoCompositeError(
            f"ffprobe failed for {path.name}: {(proc.stderr or '').strip()}"
        )
    try:
        return json.loads(proc.stdout or "{}")
    except json.JSONDecodeError as e:
        raise VideoCompositeError(f"Could not parse ffprobe output for {path.name}: {e}") from e


def probe_video(ffprobe: str, path: Path) -> tuple[int, int, float, float]:
    """Return (width, height, fps, duration_sec) for a video file."""
    body = _probe_json(
        ffprobe,
        ["-select_streams", "v:0", "-show_entries",
         "stream=width,height,r_frame_rate:format=duration"],
        path,
    )
    streams = body.get("streams") or []
    if not streams:
        raise VideoCompositeError(f"No video stream found in {path.name}.")
    st = streams[0]
    try:
        w = int(st.get("width") or 0)
        h = int(st.get("height") or 0)
        num, _, den = str(st.get("r_frame_rate") or "30/1").partition("/")
        fps = (float(num) / float(den)) if den and float(den) != 0 else float(num or 30)
        dur = float((body.get("format") or {}).get("duration") or 0.0)
    except (TypeError, ValueError) as e:
        raise VideoCompositeError(f"Bad stream metadata in {path.name}: {e}") from e
    if w <= 0 or h <= 0:
        raise VideoCompositeError(f"Invalid video dimensions in {path.name}.")
    return w, h, (fps if fps > 0 else 30.0), max(0.0, dur)


def probe_audio_duration(ffprobe: str, path: Path) -> float:
    """Duration of an audio (or A/V) file in seconds."""
    body = _probe_json(ffprobe, ["-show_entries", "format=duration"], path)
    try:
        dur = float((body.get("format") or {}).get("duration") or 0.0)
    except (TypeError, ValueError) as e:
        raise VideoCompositeError(f"Bad duration in {path.name}: {e}") from e
    if dur <= 0.0:
        raise VideoCompositeError(f"Could not read a positive duration from {path.name}.")
    return dur


def probe_alpha_source(ffprobe: str, path: Path) -> tuple[bool, str | None]:
    """Inspect a presenter clip: ``(carries_alpha, decoder_override)``.

    Two traps this exists to dodge:

    * A WebM/VP9 clip stores its alpha plane as a side-channel, so the container
      reports ``pix_fmt=yuv420p`` and only the ``alpha_mode`` tag gives it away.
    * ffmpeg's *native* vp9/vp8 decoders silently drop that plane — the clip then
      composites as an opaque rectangle. Only the libvpx decoders read it, so the
      caller must pin ``-c:v libvpx-vp9`` on that input.

    MOV/ProRes 4444 needs neither workaround: alpha shows up in ``pix_fmt`` and
    the native decoder keeps it, so ``decoder_override`` is None.
    """
    body = _probe_json(
        ffprobe,
        ["-select_streams", "v:0", "-show_entries", "stream=pix_fmt,codec_name:stream_tags=alpha_mode"],
        path,
    )
    streams = body.get("streams") or []
    if not streams:
        return False, None
    st = streams[0]
    pix_fmt = str(st.get("pix_fmt") or "").lower()
    codec = str(st.get("codec_name") or "").lower()
    tags = st.get("tags") if isinstance(st.get("tags"), dict) else {}
    alpha_mode = str((tags or {}).get("alpha_mode") or "").strip()

    carries_alpha = pix_fmt.startswith(_ALPHA_PIX_FMT_PREFIXES) or alpha_mode == "1"
    decoder = _LIBVPX_DECODERS.get(codec) if alpha_mode == "1" else None
    return carries_alpha, decoder


def _has_audio_stream(ffprobe: str, path: Path) -> bool:
    body = _probe_json(
        ffprobe, ["-select_streams", "a:0", "-show_entries", "stream=index"], path
    )
    return bool(body.get("streams"))


def has_alpha(ffprobe: str, path: Path) -> bool:
    """True when the clip carries an alpha channel. See probe_alpha_source."""
    carries, _decoder = probe_alpha_source(ffprobe, path)
    return carries


def _transform_chain(settings: dict[str, Any]) -> list[str]:
    """E3 anti-dedup filters, applied to the finished composite.

    Speed is video-only on purpose: the voice-over is the master clock and the
    presenter is never lip-synced to it (it loops independently), so retiming
    the picture must not retime the audio.
    """
    parts: list[str] = []
    if bool(settings.get("transform_hflip")):
        parts.append("hflip")
    zoom = float(settings.get("transform_zoom") or 1.0)
    if abs(zoom - 1.0) > 1e-6:
        parts.append(
            f"crop=iw/{zoom:.6f}:ih/{zoom:.6f}:(iw-iw/{zoom:.6f})/2:(ih-ih/{zoom:.6f})/2"
        )
    brightness = float(settings.get("transform_brightness") or 0.0)
    contrast = float(settings.get("transform_contrast") or 1.0)
    saturation = float(settings.get("transform_saturation") or 1.0)
    if (
        abs(brightness) > 1e-6
        or abs(contrast - 1.0) > 1e-6
        or abs(saturation - 1.0) > 1e-6
    ):
        parts.append(
            f"eq=brightness={brightness:.4f}:contrast={contrast:.4f}:saturation={saturation:.4f}"
        )
    speed = float(settings.get("transform_speed") or 1.0)
    if abs(speed - 1.0) > 1e-6:
        parts.append(f"setpts=PTS/{speed:.6f}")
    return parts


def _kill_tree(proc: subprocess.Popen) -> None:
    """Kill the process, waiting briefly so the output handle is released."""
    try:
        proc.kill()
    except OSError:
        return
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        pass


def _run_watched(
    cmd: list[str],
    log_file: Any,
    *,
    timeout: float | None,
    out_path: Path,
    stall_after: float,
) -> tuple[int | None, bool, float]:
    """Run ffmpeg, killing it if the output file stops growing.

    Returns ``(returncode, stalled, seconds_waited)``; returncode is None when the
    overall timeout fired.

    A plain timeout is a poor watchdog for this workload. Renders occasionally
    wedge with every thread parked and 0% CPU — the cause has not been pinned
    down, and it is intermittent enough (1 in 400 on one run, 4 in ~15 minutes on
    another) that waiting it out is what users experience as the batch freezing.
    Whatever the cause, a wedged ffmpeg has one reliable signature: the output
    file stops growing. Watching the file catches it in ~90s instead of the
    minutes an end-to-end timeout needs, and the retry above then almost always
    succeeds — a killed render that took 475s re-ran in 6s.
    """
    started = time.monotonic()
    proc = subprocess.Popen(
        cmd, stdin=subprocess.DEVNULL, stdout=log_file, stderr=subprocess.STDOUT,
        # A GUI build has no console, so without this Windows hands every child
        # its own console window. Harmless when a console already exists.
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    last_size, last_growth = -1, time.monotonic()
    try:
        while True:
            try:
                return proc.wait(timeout=5.0), False, time.monotonic() - started
            except subprocess.TimeoutExpired:
                pass

            now = time.monotonic()
            if timeout is not None and now - started > timeout:
                _kill_tree(proc)
                return None, False, now - started

            try:
                size = out_path.stat().st_size
            except OSError:
                size = -1
            if size > last_size:
                last_size, last_growth = size, now
            elif now - last_growth > stall_after:
                _kill_tree(proc)
                return None, True, now - started
    finally:
        if proc.poll() is None:
            _kill_tree(proc)


def build_composite_command(
    *,
    background: Path,
    voice: Path | None,
    out_path: Path,
    settings: dict[str, Any],
    ffmpeg: str,
    target_w: int,
    target_h: int,
    fps: float,
    duration: float,
    overlay: Path | None = None,
    logo: Path | None = None,
    bgm: Path | None = None,
    overlay_decoder: str | None = None,
    key_colour: str | None = None,
    background_has_audio: bool = False,
) -> list[str]:
    """Assemble the full ffmpeg argv for one composite.

    Split out from ``render_composite`` so the filtergraph can be unit-tested
    without invoking ffmpeg or needing real media on disk.

    ``overlay_decoder`` pins the decoder for the presenter input (see
    ``probe_alpha_source``) — without it a WebM presenter loses its alpha.
    ``key_colour`` is an ffmpeg colour literal to key out of the presenter, or
    None to rely on its embedded alpha.
    """
    input_args: list[str] = []
    idx = 0

    # Background and presenter loop forever; the output -t decides where to stop.
    i_bg = idx
    input_args += ["-stream_loop", "-1", "-i", str(background)]
    idx += 1

    i_ov: int | None = None
    if overlay is not None:
        i_ov = idx
        # Decoder override must precede the -i it applies to.
        if overlay_decoder:
            input_args += ["-c:v", overlay_decoder]
        input_args += ["-stream_loop", "-1", "-i", str(overlay)]
        idx += 1

    i_logo: int | None = None
    if logo is not None:
        i_logo = idx
        input_args += ["-loop", "1", "-i", str(logo)]
        idx += 1

    i_voice: int | None = None
    if voice is not None:
        i_voice = idx
        input_args += ["-i", str(voice)]
        idx += 1

    i_bgm: int | None = None
    if bgm is not None:
        i_bgm = idx
        input_args += ["-stream_loop", "-1", "-i", str(bgm)]
        idx += 1

    chains: list[str] = []

    # Background fills the frame (cover): upscale to the larger side, centre-crop
    # the overflow. Letterboxing a background would show bars behind everything.
    chains.append(
        f"[{i_bg}:v]scale={target_w}:{target_h}:force_original_aspect_ratio=increase,"
        f"crop={target_w}:{target_h},setsar=1,fps={fps:.6f}[base]"
    )
    cur = "base"

    if i_ov is not None:
        ov_w = _even(target_w * float(settings["overlay_scale"]))
        ov_opacity = float(settings["overlay_opacity"])
        # format=rgba first so colorkey compares against un-subsampled colour and
        # writes a real alpha plane for the overlay below.
        ov_chain = f"scale={ov_w}:-2,format=rgba"
        if key_colour:
            similarity = float(settings["overlay_key_similarity"])
            blend = float(settings["overlay_key_blend"])
            ov_chain += f",colorkey={key_colour}:{similarity:.4f}:{blend:.4f}"
            # Pull the alpha edge in past the anti-aliased rim the tight key
            # leaves behind, then soften what remains. Both are restricted to
            # the alpha plane (threshold0..2=0, planes=8) so colour is untouched
            # - loosening the key instead would delete dark clothing.
            choke = int(settings.get("overlay_key_choke") or 0)
            for _ in range(choke):
                ov_chain += (",erosion=threshold0=0:threshold1=0"
                             ":threshold2=0:threshold3=255")
            feather = float(settings.get("overlay_key_feather") or 0.0)
            if feather > 1e-6:
                ov_chain += f",gblur=sigma={feather:.3f}:steps=1:planes=8"
        if ov_opacity < 1.0 - 1e-6:
            ov_chain += f",colorchannelmixer=aa={ov_opacity:.4f}"
        chains.append(f"[{i_ov}:v]{ov_chain}[ov]")
        pos = anchor_expression(
            str(settings["overlay_anchor"]),
            margin_x=float(settings["overlay_margin_x"]),
            margin_y=float(settings["overlay_margin_y"]),
        )
        chains.append(f"[{cur}][ov]overlay={pos}:format=auto[vov]")
        cur = "vov"

    if i_logo is not None:
        logo_w = _even(target_w * float(settings["logo_scale"]))
        logo_opacity = float(settings["logo_opacity"])
        logo_chain = f"scale={logo_w}:-2,format=rgba"
        if logo_opacity < 1.0 - 1e-6:
            logo_chain += f",colorchannelmixer=aa={logo_opacity:.4f}"
        chains.append(f"[{i_logo}:v]{logo_chain}[lg]")
        pos = anchor_expression(
            str(settings["logo_anchor"]),
            margin_x=float(settings["logo_margin_x"]),
            margin_y=float(settings["logo_margin_y"]),
        )
        chains.append(f"[{cur}][lg]overlay={pos}:format=auto[vlg]")
        cur = "vlg"

    vtail = [*_transform_chain(settings), "format=yuv420p"]
    chains.append(f"[{cur}]{','.join(vtail)}[v]")

    # --- audio -------------------------------------------------------------
    # Three optional sources - the background video's own track, the voice-over,
    # and the music bed - mixed at the levels the user dialled in. Any of them
    # may be absent: a batch with no voice-over that keeps the source audio is
    # just as valid as a narrated one.
    parts: list[str] = []

    bg_gain = float(settings["background_gain_db"])
    if background_has_audio and bg_gain > MUTED_GAIN_DB:
        chains.append(f"[{i_bg}:a]{_ANORM},volume={bg_gain:.4f}dB[abgv]")
        parts.append("[abgv]")

    if i_voice is not None:
        voice_gain = float(settings["voice_gain_db"])
        tail_pad = float(settings.get("tail_padding_sec") or 0.0)
        voice_chain = f"{_ANORM},volume={voice_gain:.4f}dB"
        if tail_pad > 1e-6:
            # Silence after the last word, so amix's duration=first spans it.
            voice_chain += f",apad=pad_dur={tail_pad:.6f}"
        chains.append(f"[{i_voice}:a]{voice_chain}[avoice]")
        # The voice leads so amix's duration=first keys off the master clock.
        parts.insert(0, "[avoice]")

    if i_bgm is not None:
        bgm_gain = float(settings["bgm_gain_db"])
        fade = float(settings.get("bgm_fade_out_sec") or 0.0)
        bgm_chain = f"{_ANORM},volume={bgm_gain:.4f}dB"
        if fade > 1e-6:
            fade = min(fade, duration)
            bgm_chain += f",afade=t=out:st={max(0.0, duration - fade):.6f}:d={fade:.6f}"
        chains.append(f"[{i_bgm}:a]{bgm_chain}[abgm]")
        parts.append("[abgm]")

    if not parts:
        # Every source muted or absent. Still emit a track: a video with no audio
        # stream is rejected or silently re-encoded by several ad platforms.
        chains.append(f"anullsrc=r={_AR}:cl={_ACH},atrim=duration={duration:.6f}[a]")
    elif len(parts) == 1:
        chains.append(f"{parts[0]}anull[a]")
    else:
        # normalize=0 keeps the dialled-in gains; the default would silently
        # divide every track by the number of inputs. (ffmpeg >= 4.4)
        chains.append("".join(parts)
                      + f"amix=inputs={len(parts)}:duration=first:normalize=0[a]")

    filter_complex = ";".join(chains)

    return [
        # -nostdin matters here in a way it doesn't for the single-shot render
        # stages: several composites encode concurrently, and without it every
        # ffmpeg fights over the parent's stdin for its interactive keyboard
        # handler, which can wedge a worker until the batch is killed.
        ffmpeg, "-y", "-hide_banner", "-nostdin", "-loglevel", "error",
        *input_args,
        "-filter_complex", filter_complex,
        "-map", "[v]", "-map", "[a]",
        "-t", f"{duration:.6f}",
        "-c:v", str(settings["video_encoder"]),
        *encoder_quality_args(
            str(settings["video_encoder"]),
            crf=int(settings["crf"]),
            preset=str(settings["preset"]),
        ),
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart",
        str(out_path),
    ]


def render_composite(
    *,
    background: str | Path,
    voice: str | Path | None,
    out_path: str | Path,
    ffmpeg: str,
    ffprobe: str,
    overlay: str | Path | None = None,
    logo: str | Path | None = None,
    bgm: str | Path | None = None,
    settings: dict[str, Any] | None = None,
    timeout: float | None = None,
    stall_after: float = DEFAULT_STALL_AFTER_SEC,
) -> dict[str, Any]:
    """Render one composite video. Returns a manifest dict.

    Raises VideoCompositeError on bad input or a failed ffmpeg run.
    """
    cfg = normalize_composite_settings(settings or {})

    bg = Path(background)
    vo = Path(voice) if voice else None
    out = Path(out_path)
    ov = Path(overlay) if overlay else None
    lg = Path(logo) if logo else None
    bg_music = Path(bgm) if bgm else None

    for label, p in (
        ("Background video", bg), ("Voice-over", vo),
        ("Presenter clip", ov), ("Logo", lg), ("Background music", bg_music),
    ):
        if p is not None and not p.is_file():
            raise VideoCompositeError(f"{label} not found: {p}")

    bg_w, bg_h, bg_fps, bg_dur = probe_video(ffprobe, bg)

    # The voice-over is the master clock when there is one. Without it the
    # background's own length is the only honest answer: every other input is
    # looped indefinitely, so anything else would either cut the background
    # mid-way or repeat it for no reason.
    if vo is not None:
        voice_dur = probe_audio_duration(ffprobe, vo)
        duration = voice_dur + float(cfg.get("tail_padding_sec") or 0.0)
    else:
        voice_dur = 0.0
        duration = bg_dur + float(cfg.get("tail_padding_sec") or 0.0)
        if duration <= 0.05:
            raise VideoCompositeError(
                f"No voice-over given and {bg.name} has no usable duration, so "
                "there is nothing to set the video length from."
            )

    # Only probed when it could actually be heard, to save a subprocess per render.
    background_has_audio = False
    if float(cfg["background_gain_db"]) > MUTED_GAIN_DB:
        background_has_audio = _has_audio_stream(ffprobe, bg)
        if not background_has_audio:
            warnings_bg = f"{bg.name} has no audio track, so its level has no effect."
        else:
            warnings_bg = ""
    else:
        warnings_bg = ""
    if "output_width" in cfg and "output_height" in cfg:
        target_w, target_h = int(cfg["output_width"]), int(cfg["output_height"])
    else:
        target_w, target_h = _target_dimensions(bg_w, bg_h, str(cfg["aspect_ratio"]))
    fps = float(cfg.get("output_fps") or bg_fps)

    warnings: list[str] = []
    if warnings_bg:
        warnings.append(warnings_bg)
    overlay_decoder: str | None = None
    key_mode = str(cfg["overlay_key"])
    key_colour: str | None = None
    carries_alpha = False
    if ov is not None:
        carries_alpha, overlay_decoder = probe_alpha_source(ffprobe, ov)
        if key_mode == "auto":
            # A clip with real alpha needs no key. One without it is almost
            # always a cut-out flattened onto black, so key black rather than
            # pasting an opaque rectangle over the design.
            key_mode = "none" if carries_alpha else "black"
        key_colour = resolve_key_colour(key_mode)
        if not carries_alpha and key_colour is None:
            warnings.append(
                f"{ov.name} has no alpha channel and overlay_key is 'none' — it will "
                "cover the background as an opaque rectangle. Export it as WebM/VP9 "
                "(yuva420p) or MOV/ProRes 4444, or set overlay_key."
            )

    # A flat ceiling is useless in both directions: too tight for a 10-minute
    # voice-over, and a 30-minute stall before a wedged render is even reported.
    # Scale it to the work — a healthy render runs at roughly real time.
    if timeout is None:
        timeout = max(180.0, 20.0 * duration)
    elif timeout <= 0:
        timeout = None

    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = build_composite_command(
        background=bg, voice=vo, out_path=out, settings=cfg, ffmpeg=ffmpeg,
        target_w=target_w, target_h=target_h, fps=fps, duration=duration,
        overlay=ov, logo=lg, bgm=bg_music, overlay_decoder=overlay_decoder,
        key_colour=key_colour, background_has_audio=background_has_audio,
    )

    # Child output goes to temp FILES, never pipes. A batch runs several ffmpeg
    # processes at once from a thread pool, and concurrent Popen calls on Windows
    # can leave one child holding another's pipe handles — the parent's reader
    # then never sees EOF and the whole batch wedges with every process idle at
    # 0% CPU. Files sidestep the entire class, and the output is only ever read
    # back when the render fails.
    with tempfile.TemporaryDirectory(prefix="composite_log_") as log_dir:
        log_path = Path(log_dir) / "ffmpeg.log"
        with log_path.open("wb") as log_file:
            returncode, stalled, waited = _run_watched(
                cmd, log_file, timeout=timeout, out_path=out,
                stall_after=stall_after,
            )
        if stalled:
            raise VideoCompositeError(
                f"ffmpeg stopped writing {out.name} for {stall_after:.0f}s and was "
                "killed. The render had not finished; it will be retried."
            )
        if returncode is None:
            raise VideoCompositeError(
                f"ffmpeg timed out after {waited:.0f}s composing {out.name}. "
                "The render was killed; re-run to retry it."
            )
        if returncode != 0 or not out.is_file():
            try:
                tail_log = log_path.read_text(encoding="utf-8", errors="replace")[-4000:]
            except OSError:
                tail_log = "(ffmpeg log unavailable)"
            raise VideoCompositeError(
                f"ffmpeg composite failed (exit {returncode}):\n{tail_log}"
            )

    return {
        "output_path": str(out.resolve()),
        "duration_sec": round(duration, 3),
        "voice_duration_sec": round(voice_dur, 3),
        "duration_source": "voice-over" if vo is not None else "background",
        "width": target_w,
        "height": target_h,
        "fps": round(fps, 3),
        "background": str(bg.resolve()),
        "overlay": str(ov.resolve()) if ov else None,
        "logo": str(lg.resolve()) if lg else None,
        "bgm": str(bg_music.resolve()) if bg_music else None,
        "overlay_has_alpha": carries_alpha if ov is not None else None,
        "overlay_key": key_mode if ov is not None else None,
        "warnings": warnings,
    }


__all__ = [
    "CompositeSettingsError",
    "VideoCompositeError",
    "build_composite_command",
    "has_alpha",
    "probe_alpha_source",
    "probe_audio_duration",
    "probe_video",
    "render_composite",
]

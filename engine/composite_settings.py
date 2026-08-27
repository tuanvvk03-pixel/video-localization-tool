"""H1 — layout/audio settings for the batch composite generator.

The composite generator stacks four fixed assets (background video, alpha-matted
presenter clip, logo image, voice-over) plus optional BGM into one vertical ad
creative. Unlike the localization pipeline these settings are not tied to a job
workspace: a batch is described by one settings dict + a pool of assets, so the
schema below is a pure value object that normalizes / validates and nothing more.

Duration policy: the voice-over is always the master clock. Background and
presenter clips are looped (``-stream_loop``) until they cover it, so a 15s
presenter clip under a 44s voice-over simply repeats — the same thing an editor
does by hand when duplicating a clip along the timeline.
"""
from __future__ import annotations

import re
from typing import Any

# Frame geometry.
ALLOWED_ASPECT_RATIOS = {"source", "16:9", "9:16", "1:1"}
DEFAULT_ASPECT_RATIO = "9:16"

# Nine-point anchor grid for the presenter overlay and the logo.
ALLOWED_ANCHORS = {
    "top-left", "top-center", "top-right",
    "center-left", "center", "center-right",
    "bottom-left", "bottom-center", "bottom-right",
}
DEFAULT_OVERLAY_ANCHOR = "bottom-left"
DEFAULT_LOGO_ANCHOR = "top-right"

# Presenter overlay defaults (scale = width as a fraction of the output frame).
DEFAULT_OVERLAY_SCALE = 0.42
DEFAULT_OVERLAY_OPACITY = 1.0
DEFAULT_OVERLAY_MARGIN_X = 0.03
DEFAULT_OVERLAY_MARGIN_Y = 0.03

# How the presenter's background gets removed.
#   auto  — use the clip's own alpha; if it has none, key out black, because a
#           flattened-onto-black cut-out is the usual .mp4 export and pasting it
#           unkeyed would drop an opaque rectangle over the design.
#   none  — trust the clip's alpha only (or paste it opaque).
#   black / green — key that colour out.
#   #RRGGBB — key out an arbitrary colour.
OVERLAY_KEY_MODES = {"auto", "none", "black", "green"}
DEFAULT_OVERLAY_KEY = "auto"
_HEX_COLOUR = re.compile(r"^#?[0-9A-Fa-f]{6}$")
KEY_COLOURS = {"black": "0x000000", "green": "0x00FF00"}
# Very tight by default, because the failure is asymmetric: too loose silently
# eats the subject, too tight only leaves a little matte residue.
#
# ffmpeg's colorkey keys a pixel when
#     sqrt((r^2+g^2+b^2) / (3*255^2)) < similarity
# Measured on a real presenter clip (black top, dark brown hair):
#     background, clean region ..... RGB ~0    -> 0.000-0.020
#     darkest hair ................. (29,15,16) -> 0.082
#     black top .................... (35,12,13) -> 0.089
#     hair, mid .................... (37,14,11) -> 0.093
# The old 0.10 cut straight through that band: the top vanished entirely and the
# background showed through her hair. 0.02 sits in the gap above the matte and
# below every real detail, and blend stays narrow so hair reaches full opacity
# instead of stopping half-transparent partway up the ramp.
DEFAULT_KEY_SIMILARITY = 0.02
DEFAULT_KEY_BLEND = 0.01

# Edge cleanup, applied to the alpha channel only after the key.
#
# A tight key and a clean silhouette pull in opposite directions and cannot both
# come from a threshold. Near-black pixels are ambiguous by colour alone - matte
# or dark clothing - so loosening the key to swallow the anti-aliased rim also
# swallows a black top (measured: it vanished entirely, background showing
# through the torso). Keeping the key tight preserves the top but leaves that rim
# as a dark outline around hair and shoulders.
#
# The way out is spatial, not chromatic: classify with the tight key, then pull
# the alpha edge inward past the rim and feather what remains. erosion/gblur are
# restricted to the alpha plane so the colour is untouched.
DEFAULT_KEY_CHOKE = 1        # erosion passes; 0 disables
DEFAULT_KEY_FEATHER = 1.2    # gblur sigma on alpha; 0 disables

DEFAULT_LOGO_SCALE = 0.15
DEFAULT_LOGO_OPACITY = 1.0
DEFAULT_LOGO_MARGIN_X = 0.03
DEFAULT_LOGO_MARGIN_Y = 0.03

# Audio mix. Gains are in dB so "leave it alone" is 0.0 and the UI can show a
# familiar fader; the ffmpeg volume filter takes them verbatim as "<n>dB".
# The background video's own audio. Muted by default because the usual creative
# is narrated, but a batch that has no voice-over at all wants the source audio
# kept - so it is a level, not a switch.
DEFAULT_BACKGROUND_GAIN_DB = -60.0

DEFAULT_VOICE_GAIN_DB = 0.0
# -14 dB puts the music at 1/5 the voice-over's amplitude, which is the ratio
# that reads as "clearly there but never competing" on an ad creative. Measured,
# not assumed: rendering the two paths separately from equal-amplitude tones
# gives voice -30.1 dB against music -44.6 dB, a 5.3:1 spread.
# The relation is amplitude_ratio = 10 ** (-gain_db / 20), so -6 dB is 2:1,
# -20 dB is 10:1.
DEFAULT_BGM_GAIN_DB = -14.0
MIN_GAIN_DB = -60.0
MAX_GAIN_DB = 12.0
DEFAULT_BGM_FADE_OUT_SEC = 2.0
MAX_FADE_SEC = 30.0

# Extra silence appended after the voice-over ends (lets a CTA breathe).
DEFAULT_TAIL_PADDING_SEC = 0.0
MAX_TAIL_PADDING_SEC = 30.0

# How finished files are laid out under the output folder. Grouping by voice-over
# is the default because a batch is usually handed off per language: one folder
# per sound track is what actually gets uploaded, and 400 files in one flat
# directory is not something anyone can work with.
ALLOWED_GROUP_BY = {"none", "voice", "background"}
DEFAULT_GROUP_BY = "voice"

# Encode. libx264 is the portable default; the hardware encoders are only worth
# selecting when scripts/composite_benchmark.py has shown them to be both
# available *and* faster on this machine — ffmpeg lists encoders it cannot
# actually run (a too-old driver still shows up in -encoders).
DEFAULT_VIDEO_ENCODER = "libx264"
ALLOWED_VIDEO_ENCODERS = {"libx264", "h264_qsv", "h264_nvenc", "h264_amf"}
DEFAULT_CRF = 20
DEFAULT_PRESET = "medium"
ALLOWED_PRESETS = {
    "ultrafast", "superfast", "veryfast", "faster", "fast",
    "medium", "slow", "slower", "veryslow",
}

# Accepted asset extensions. The presenter clip must carry an alpha channel, so
# only containers/codecs that can actually store one are allowed.
ALLOWED_BACKGROUND_EXTS = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}
# .mp4/.mkv can't carry alpha, but they are the usual export of a
# background-removed presenter: the cut-out is flattened onto solid black. Those
# are accepted and rescued by the colour key below (see OVERLAY_KEY_MODES).
ALLOWED_OVERLAY_EXTS = {".webm", ".mov", ".mp4", ".mkv", ".m4v"}
ALLOWED_LOGO_EXTS = {".png", ".webp", ".jpg", ".jpeg"}
ALLOWED_VOICE_EXTS = {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg"}
ALLOWED_BGM_EXTS = {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg"}

# E3 anti-dedup transforms, reused verbatim from render_settings so a preset
# saved for the localization pipeline means the same thing here.
TRANSFORM_KEYS = (
    "transform_speed", "transform_hflip", "transform_zoom",
    "transform_brightness", "transform_contrast", "transform_saturation",
)


class CompositeSettingsError(ValueError):
    pass


def _clamp_float(value: Any, *, lo: float, hi: float, default: float, field: str) -> float:
    if value is None or value == "":
        return default
    try:
        f = float(value)
    except (TypeError, ValueError):
        raise CompositeSettingsError(f"{field} must be a number.") from None
    if f < lo or f > hi:
        raise CompositeSettingsError(f"{field} must be between {lo} and {hi}.")
    return f


def _clamp_int(value: Any, *, lo: int, hi: int, default: int, field: str) -> int:
    if value is None or value == "":
        return default
    try:
        n = int(value)
    except (TypeError, ValueError):
        raise CompositeSettingsError(f"{field} must be an integer.") from None
    if n < lo or n > hi:
        raise CompositeSettingsError(f"{field} must be between {lo} and {hi}.")
    return n


def _anchor(value: Any, *, default: str, field: str) -> str:
    raw = str(value or default).strip()
    if raw not in ALLOWED_ANCHORS:
        allowed = ", ".join(sorted(ALLOWED_ANCHORS))
        raise CompositeSettingsError(f"{field} must be one of: {allowed}.")
    return raw


def normalize_composite_settings(raw: Any) -> dict[str, Any]:
    """Validate and fill defaults. Always returns a complete settings dict.

    Every knob is emitted (unlike render_settings, which omits no-op transforms)
    because a batch config is round-tripped through the UI and a missing key
    there reads as "unset" rather than "default".
    """
    data = raw if isinstance(raw, dict) else {}

    aspect = str(data.get("aspect_ratio") or DEFAULT_ASPECT_RATIO).strip()
    if aspect not in ALLOWED_ASPECT_RATIOS:
        raise CompositeSettingsError(
            "aspect_ratio must be one of: source, 16:9, 9:16, 1:1."
        )

    out: dict[str, Any] = {"aspect_ratio": aspect}

    # Optional hard resolution override; when absent the frame is derived from
    # the background video's own dimensions.
    width = data.get("output_width")
    height = data.get("output_height")
    if width not in (None, "") or height not in (None, ""):
        w = _clamp_int(width, lo=16, hi=7680, default=0, field="output_width")
        h = _clamp_int(height, lo=16, hi=7680, default=0, field="output_height")
        if w <= 0 or h <= 0:
            raise CompositeSettingsError(
                "output_width and output_height must be set together."
            )
        out["output_width"] = w if w % 2 == 0 else w + 1
        out["output_height"] = h if h % 2 == 0 else h + 1

    fps = data.get("output_fps")
    if fps not in (None, ""):
        out["output_fps"] = _clamp_float(
            fps, lo=1.0, hi=120.0, default=30.0, field="output_fps"
        )

    # Presenter overlay.
    out["overlay_anchor"] = _anchor(
        data.get("overlay_anchor"), default=DEFAULT_OVERLAY_ANCHOR, field="overlay_anchor"
    )
    out["overlay_scale"] = _clamp_float(
        data.get("overlay_scale"), lo=0.05, hi=1.0,
        default=DEFAULT_OVERLAY_SCALE, field="overlay_scale",
    )
    out["overlay_opacity"] = _clamp_float(
        data.get("overlay_opacity"), lo=0.0, hi=1.0,
        default=DEFAULT_OVERLAY_OPACITY, field="overlay_opacity",
    )
    out["overlay_margin_x"] = _clamp_float(
        data.get("overlay_margin_x"), lo=0.0, hi=0.5,
        default=DEFAULT_OVERLAY_MARGIN_X, field="overlay_margin_x",
    )
    out["overlay_margin_y"] = _clamp_float(
        data.get("overlay_margin_y"), lo=0.0, hi=0.5,
        default=DEFAULT_OVERLAY_MARGIN_Y, field="overlay_margin_y",
    )

    key = str(data.get("overlay_key") or DEFAULT_OVERLAY_KEY).strip()
    if key not in OVERLAY_KEY_MODES and not _HEX_COLOUR.match(key):
        modes = ", ".join(sorted(OVERLAY_KEY_MODES))
        raise CompositeSettingsError(
            f"overlay_key must be one of: {modes}, or a #RRGGBB colour."
        )
    out["overlay_key"] = key
    out["overlay_key_similarity"] = _clamp_float(
        data.get("overlay_key_similarity"), lo=0.01, hi=1.0,
        default=DEFAULT_KEY_SIMILARITY, field="overlay_key_similarity",
    )
    out["overlay_key_blend"] = _clamp_float(
        data.get("overlay_key_blend"), lo=0.0, hi=1.0,
        default=DEFAULT_KEY_BLEND, field="overlay_key_blend",
    )
    out["overlay_key_choke"] = _clamp_int(
        data.get("overlay_key_choke"), lo=0, hi=4,
        default=DEFAULT_KEY_CHOKE, field="overlay_key_choke",
    )
    out["overlay_key_feather"] = _clamp_float(
        data.get("overlay_key_feather"), lo=0.0, hi=4.0,
        default=DEFAULT_KEY_FEATHER, field="overlay_key_feather",
    )

    # Logo overlay.
    out["logo_anchor"] = _anchor(
        data.get("logo_anchor"), default=DEFAULT_LOGO_ANCHOR, field="logo_anchor"
    )
    out["logo_scale"] = _clamp_float(
        data.get("logo_scale"), lo=0.02, hi=1.0,
        default=DEFAULT_LOGO_SCALE, field="logo_scale",
    )
    out["logo_opacity"] = _clamp_float(
        data.get("logo_opacity"), lo=0.0, hi=1.0,
        default=DEFAULT_LOGO_OPACITY, field="logo_opacity",
    )
    out["logo_margin_x"] = _clamp_float(
        data.get("logo_margin_x"), lo=0.0, hi=0.5,
        default=DEFAULT_LOGO_MARGIN_X, field="logo_margin_x",
    )
    out["logo_margin_y"] = _clamp_float(
        data.get("logo_margin_y"), lo=0.0, hi=0.5,
        default=DEFAULT_LOGO_MARGIN_Y, field="logo_margin_y",
    )

    # Audio mix.
    out["background_gain_db"] = _clamp_float(
        data.get("background_gain_db"), lo=MIN_GAIN_DB, hi=MAX_GAIN_DB,
        default=DEFAULT_BACKGROUND_GAIN_DB, field="background_gain_db",
    )
    out["voice_gain_db"] = _clamp_float(
        data.get("voice_gain_db"), lo=MIN_GAIN_DB, hi=MAX_GAIN_DB,
        default=DEFAULT_VOICE_GAIN_DB, field="voice_gain_db",
    )
    out["bgm_gain_db"] = _clamp_float(
        data.get("bgm_gain_db"), lo=MIN_GAIN_DB, hi=MAX_GAIN_DB,
        default=DEFAULT_BGM_GAIN_DB, field="bgm_gain_db",
    )
    out["bgm_fade_out_sec"] = _clamp_float(
        data.get("bgm_fade_out_sec"), lo=0.0, hi=MAX_FADE_SEC,
        default=DEFAULT_BGM_FADE_OUT_SEC, field="bgm_fade_out_sec",
    )
    out["tail_padding_sec"] = _clamp_float(
        data.get("tail_padding_sec"), lo=0.0, hi=MAX_TAIL_PADDING_SEC,
        default=DEFAULT_TAIL_PADDING_SEC, field="tail_padding_sec",
    )
    # Note: the presenter clip's audio is never used. It is a silent cut-out by
    # construction, and mixing it in would double any voice baked into it.

    # Encode.
    group_by = str(data.get("group_by") or DEFAULT_GROUP_BY).strip()
    if group_by not in ALLOWED_GROUP_BY:
        raise CompositeSettingsError(
            "group_by must be one of: " + ", ".join(sorted(ALLOWED_GROUP_BY)) + "."
        )
    out["group_by"] = group_by

    out["crf"] = _clamp_int(data.get("crf"), lo=0, hi=51, default=DEFAULT_CRF, field="crf")
    preset = str(data.get("preset") or DEFAULT_PRESET).strip()
    if preset not in ALLOWED_PRESETS:
        raise CompositeSettingsError(
            "preset must be one of: " + ", ".join(sorted(ALLOWED_PRESETS)) + "."
        )
    out["preset"] = preset
    encoder = str(data.get("video_encoder") or DEFAULT_VIDEO_ENCODER).strip()
    if encoder not in ALLOWED_VIDEO_ENCODERS:
        raise CompositeSettingsError(
            "video_encoder must be one of: "
            + ", ".join(sorted(ALLOWED_VIDEO_ENCODERS)) + "."
        )
    out["video_encoder"] = encoder

    # E3 anti-dedup transforms — same ranges as render_settings.
    out["transform_speed"] = _clamp_float(
        data.get("transform_speed"), lo=0.5, hi=2.0, default=1.0, field="transform_speed"
    )
    out["transform_hflip"] = bool(data.get("transform_hflip"))
    out["transform_zoom"] = _clamp_float(
        data.get("transform_zoom"), lo=1.0, hi=1.5, default=1.0, field="transform_zoom"
    )
    out["transform_brightness"] = _clamp_float(
        data.get("transform_brightness"), lo=-0.3, hi=0.3, default=0.0,
        field="transform_brightness",
    )
    out["transform_contrast"] = _clamp_float(
        data.get("transform_contrast"), lo=0.5, hi=1.5, default=1.0,
        field="transform_contrast",
    )
    out["transform_saturation"] = _clamp_float(
        data.get("transform_saturation"), lo=0.0, hi=2.0, default=1.0,
        field="transform_saturation",
    )
    return out


def transforms_active(settings: dict[str, Any] | None) -> bool:
    """True when any anti-dedup transform differs from a no-op."""
    if not settings:
        return False
    return (
        abs(float(settings.get("transform_speed") or 1.0) - 1.0) > 1e-6
        or bool(settings.get("transform_hflip"))
        or abs(float(settings.get("transform_zoom") or 1.0) - 1.0) > 1e-6
        or abs(float(settings.get("transform_brightness") or 0.0)) > 1e-6
        or abs(float(settings.get("transform_contrast") or 1.0) - 1.0) > 1e-6
        or abs(float(settings.get("transform_saturation") or 1.0) - 1.0) > 1e-6
    )


def encoder_quality_args(encoder: str, *, crf: int, preset: str) -> list[str]:
    """Per-encoder spelling of "this quality, this speed".

    Each family names the same two knobs differently, and passing libx264's
    ``-crf``/``-preset`` to a hardware encoder is either ignored or an error.
    """
    if encoder == "h264_qsv":
        # QSV has no CRF; global_quality is its closest equivalent.
        return ["-preset", preset, "-global_quality", str(crf)]
    if encoder == "h264_nvenc":
        # NVENC presets are p1(fastest)..p7(slowest); map from the x264 name.
        nvenc_preset = {
            "ultrafast": "p1", "superfast": "p1", "veryfast": "p2", "faster": "p3",
            "fast": "p4", "medium": "p4", "slow": "p5", "slower": "p6", "veryslow": "p7",
        }.get(preset, "p4")
        return ["-preset", nvenc_preset, "-rc", "vbr", "-cq", str(crf)]
    if encoder == "h264_amf":
        return ["-quality", "balanced", "-rc", "cqp", "-qp_i", str(crf), "-qp_p", str(crf)]
    return ["-preset", preset, "-crf", str(crf)]


def resolve_key_colour(mode: str) -> str | None:
    """ffmpeg colour literal for a key mode, or None when nothing is keyed.

    ``auto`` resolves at render time (it depends on whether the clip carries
    alpha), so it is not answerable here.
    """
    if mode in ("none", "auto"):
        return None
    if mode in KEY_COLOURS:
        return KEY_COLOURS[mode]
    if _HEX_COLOUR.match(mode):
        return "0x" + mode.lstrip("#").upper()
    raise CompositeSettingsError(f"unknown overlay_key: {mode}")


def anchor_expression(
    anchor: str, *, margin_x: float, margin_y: float
) -> str:
    """ffmpeg overlay x:y expression for a nine-point anchor.

    Margins are fractions of the *output* frame (W/H in overlay's expression
    namespace); w/h are the scaled overlay's own dimensions.
    """
    if anchor not in ALLOWED_ANCHORS:
        raise CompositeSettingsError(f"unknown anchor: {anchor}")
    mx = f"W*{margin_x:.6f}"
    my = f"H*{margin_y:.6f}"
    # Anchors read "<vertical>-<horizontal>"; bare "center" means both.
    if anchor == "center":
        return "(W-w)/2:(H-h)/2"
    v, _, h = anchor.partition("-")
    if h == "left":
        x = mx
    elif h == "right":
        x = f"W-w-{mx}"
    else:  # center
        x = "(W-w)/2"
    if v == "top":
        y = my
    elif v == "bottom":
        y = f"H-h-{my}"
    else:  # center
        y = "(H-h)/2"
    return f"{x}:{y}"

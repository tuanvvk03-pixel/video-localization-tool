"""I1 — settings for the multi-scene ad reel generator.

A different shape of creative from the batch composite generator. That one
*stacks* assets in one frame (background + presenter + logo, all visible at
once). This one *cuts between* them over time: a presenter delivers a hook, the
picture cuts away to screen recordings of the app, comes back to the presenter,
cuts to the store install, and ends on a fixed branded outro.

The structural fact the whole design rests on, measured on the reference ads
(D:\\UA\\Spy ADS\\SB252\\v5280) rather than assumed:

  * One narration track runs unbroken underneath everything. Across 23.5s there
    was exactly one silence longer than 0.35s - the first 0.45s - and per-segment
    levels were flat at -11..-13 dB whether the picture showed the presenter or a
    screen recording.
  * So the cutaways are *B-roll over a continuous take*, not five separately
    narrated clips concatenated. When the picture returns to the presenter, the
    presenter has kept talking; they do not resume where they left off.
  * The outro is a fixed asset, identical across every language, 4.7-5.3s, and it
    carries its own music - the RMS decay in the last 3.5s of three different
    language cuts was superimposable. The narration has ended by then.

Hence: presenter and voice-over share one clock, cutaways borrow the picture for
a while, and total length = voice-over + outro.
"""
from __future__ import annotations

from typing import Any

from engine.composite_settings import (
    ALLOWED_ANCHORS,
    DEFAULT_KEY_BLEND,
    DEFAULT_KEY_CHOKE,
    DEFAULT_KEY_FEATHER,
    DEFAULT_KEY_SIMILARITY,
    OVERLAY_KEY_MODES,
    CompositeSettingsError,
    resolve_key_colour,
)

# Frame. These ads are vertical; the reference masters are 720x1280 but the
# source screen recordings are 1440x2560, so 1080x1920 is free quality.
DEFAULT_OUTPUT_WIDTH = 1080
DEFAULT_OUTPUT_HEIGHT = 1920
DEFAULT_OUTPUT_FPS = 30.0

# Scene lengths, in seconds. The reference ad ran five shots across an 18.3s
# body - 3.7s each on average - where the first pass at these brackets produced
# seven at 2.6s. That reads as flicker rather than pace, especially in the last
# third where a short presenter beat sat between two screen recordings. The
# brackets below put the shot count back at five for the same body length.
DEFAULT_MIN_PRESENTER_SEC = 2.0
DEFAULT_MAX_PRESENTER_SEC = 4.8
DEFAULT_MIN_BROLL_SEC = 2.8
DEFAULT_MAX_BROLL_SEC = 5.0

# How much longer the last shot is than the first. The reference decelerates:
# its cutaways cluster early and its final presenter beat is the longest shot in
# the ad (4.4s) right before the store payoff, where the first pass made that
# same beat the *shortest* (1.9s). 0 spaces the shots evenly.
DEFAULT_RHYTHM_RAMP = 0.55
MAX_RHYTHM_RAMP = 2.0

# The opening presenter beat. Long enough to read as a hook, and it is the one
# segment that must not be cut short - it is what stops the scroll.
DEFAULT_HOOK_SEC = 2.2

# How far a planned cut may be moved to land on a pause in the narration, and
# how much random slack is added first so a batch does not produce fifty
# identically-timed creatives. See reel_timeline.plan_timeline.
DEFAULT_SNAP_WINDOW_SEC = 0.55
DEFAULT_CUT_JITTER_SEC = 0.6

# Transition. Short: the reference transitions ran 0.10-0.35s.
DEFAULT_TRANSITION_SEC = 0.25
MAX_TRANSITION_SEC = 1.5
# xfade transitions that suit this style.
#
# "auto" picks ONE of these per video, seeded, so a batch stays varied while any
# single ad is internally consistent - a different effect on every cut is what
# made the first pass feel restless. "varied" is the old per-cut behaviour, kept
# for when that is actually wanted.
DEFAULT_TRANSITION = "auto"
AUTO_TRANSITIONS = (
    "fade", "fadewhite", "smoothleft", "smoothright", "circleopen", "slideup",
)
ALLOWED_TRANSITIONS = set(AUTO_TRANSITIONS) | {
    "auto", "varied", "cut", "dissolve", "fadeblack", "wipeleft", "wiperight", "wipeup",
    "wipedown", "slidedown", "slideleft", "slideright", "circleclose",
    "radial", "pixelize", "hlslice", "vuslice",
}

# Slow push-in on the screen recordings. The recordings are 1440x2560 against a
# 1080x1920 output, so zooming to 1.06 still crops 1358x2415 down to 1080x1920 -
# it never upscales, and a static app screen stops looking frozen. Applied to
# b-roll only; the presenter is left alone.
DEFAULT_BROLL_ZOOM = 1.06
MAX_BROLL_ZOOM = 1.4

# How much of the frame the screen recording occupies. 1.0 fills it edge to edge,
# which is what the reference ads do and what the recording's own 9:16 gives for
# free. Below 1.0 it is centred over a blurred, darkened copy of itself, so the
# app reads as a phone screen inside the ad rather than as the ad itself - and
# the picture keeps a 9:16 shape at any value, because the recording already is
# one and is never letterboxed.
DEFAULT_BROLL_SCALE = 0.92
MIN_BROLL_SCALE = 0.5

# Audio. The narration is the clock and plays at unity; music, if any, sits
# under it at the same 1/5 amplitude the composite generator uses.
DEFAULT_VOICE_GAIN_DB = 0.0
DEFAULT_BGM_GAIN_DB = -14.0
DEFAULT_OUTRO_GAIN_DB = 0.0
MIN_GAIN_DB = -60.0
MAX_GAIN_DB = 12.0
# The narration ends and the outro's own music takes over. A hard butt-join
# there is audible, so both sides get a short ramp.
DEFAULT_AUDIO_JOIN_FADE_SEC = 0.18
# And the outro's own music may well run at full level to its last sample - the
# supplied one sits at -18 dB right to the end - so the finished ad would stop
# mid-note. The reference ads decay over their last seconds; this is the cheap
# version of that. 0 leaves the clip's audio exactly as authored.
DEFAULT_OUTRO_FADE_OUT_SEC = 0.4
# Match the outro's loudness to the narration's, so the ad does not jump in
# volume when the music takes over. Measured on a finished reel, the supplied
# outro came in 2.6 LUFS above the body - audible, and the kind of thing ad
# platforms normalize against. outro_gain_db is then a manual trim on top.
DEFAULT_OUTRO_MATCH_LOUDNESS = True
MAX_LOUDNESS_MATCH_DB = 12.0

# Presenter over a background video (optional).
#
# The reel normally shows the presenter clip full frame. Given a background
# video, the presenter shots instead become the *composite* look: the background
# fills the frame and the presenter is keyed onto it, exactly as the batch
# composite generator does - same anchors, same key, same edge cleanup, because
# the same clips feed both. Measured on the real assets, every AI clip is a
# person on RGB (0,0,0), so "auto" keys the black matte out of them.
#
# Cutaways and the outro are never composited: a screen recording keyed onto a
# background would be nonsense, and the outro is a finished asset.
DEFAULT_PRESENTER_ANCHOR = "bottom-left"
DEFAULT_PRESENTER_SCALE = 0.45
DEFAULT_PRESENTER_MARGIN_X = 0.0
DEFAULT_PRESENTER_MARGIN_Y = 0.0
DEFAULT_PRESENTER_KEY = "auto"

# Which presenter shots sit on the background.
#
#   hook - only the opening beat. The hook is what has to stop the scroll, so
#          that is where a designed frame earns its keep; the shots after it
#          then cut back to the presenter's own footage, which reads as a change
#          of scene rather than the same layout repeating. This is the default
#          because it is also the cheaper half of the trade: one composited shot
#          per video instead of four.
#   all  - every presenter shot is composited, one consistent layout throughout.
ALLOWED_BACKGROUND_SCOPES = {"hook", "all"}
DEFAULT_BACKGROUND_SCOPE = "hook"

ALLOWED_BACKGROUND_EXTS = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}

DEFAULT_GROUP_BY = "voice"
ALLOWED_GROUP_BY = {"none", "voice", "presenter"}

DEFAULT_VIDEO_ENCODER = "libx264"
ALLOWED_VIDEO_ENCODERS = {"libx264", "h264_qsv", "h264_nvenc", "h264_amf"}
DEFAULT_CRF = 20
DEFAULT_PRESET = "medium"
ALLOWED_PRESETS = {
    "ultrafast", "superfast", "veryfast", "faster", "fast",
    "medium", "slow", "slower", "veryslow",
}

# Silence detection for cut placement. The threshold is *relative* to each
# track's own mean level, which matters more than it looks: measured across the
# five voice-overs in D:\\TL\\Sound, a fixed -30 dB found 18 pauses in Arabic
# (mean -25.3 dB) and zero in indo.MP3 (mean -21.3 dB), because indo sits
# entirely above that floor. mean+3 dB found 7-26 pauses in all five.
DEFAULT_PAUSE_OFFSET_DB = 3.0
DEFAULT_PAUSE_MIN_SEC = 0.14

ALLOWED_PRESENTER_EXTS = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}
ALLOWED_BROLL_EXTS = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}
ALLOWED_OUTRO_EXTS = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}
ALLOWED_VOICE_EXTS = {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg"}
ALLOWED_BGM_EXTS = ALLOWED_VOICE_EXTS


class ReelSettingsError(ValueError):
    pass


def _num(value: Any, *, lo: float, hi: float, default: float, field: str) -> float:
    if value is None or value == "":
        return default
    try:
        f = float(value)
    except (TypeError, ValueError):
        raise ReelSettingsError(f"{field} must be a number.") from None
    if f < lo or f > hi:
        raise ReelSettingsError(f"{field} must be between {lo} and {hi}.")
    return f


def _whole(value: Any, *, lo: int, hi: int, default: int, field: str) -> int:
    if value is None or value == "":
        return default
    try:
        n = int(value)
    except (TypeError, ValueError):
        raise ReelSettingsError(f"{field} must be an integer.") from None
    if n < lo or n > hi:
        raise ReelSettingsError(f"{field} must be between {lo} and {hi}.")
    return n


def normalize_reel_settings(raw: Any) -> dict[str, Any]:
    """Validate and fill defaults. Always returns a complete settings dict."""
    data = raw if isinstance(raw, dict) else {}
    out: dict[str, Any] = {}

    out["output_width"] = _whole(
        data.get("output_width"), lo=16, hi=7680,
        default=DEFAULT_OUTPUT_WIDTH, field="output_width",
    )
    out["output_height"] = _whole(
        data.get("output_height"), lo=16, hi=7680,
        default=DEFAULT_OUTPUT_HEIGHT, field="output_height",
    )
    for key in ("output_width", "output_height"):
        if out[key] % 2:
            out[key] += 1
    out["output_fps"] = _num(
        data.get("output_fps"), lo=1.0, hi=120.0,
        default=DEFAULT_OUTPUT_FPS, field="output_fps",
    )

    out["hook_sec"] = _num(
        data.get("hook_sec"), lo=0.0, hi=30.0,
        default=DEFAULT_HOOK_SEC, field="hook_sec",
    )
    out["min_presenter_sec"] = _num(
        data.get("min_presenter_sec"), lo=0.3, hi=60.0,
        default=DEFAULT_MIN_PRESENTER_SEC, field="min_presenter_sec",
    )
    out["max_presenter_sec"] = _num(
        data.get("max_presenter_sec"), lo=0.5, hi=120.0,
        default=DEFAULT_MAX_PRESENTER_SEC, field="max_presenter_sec",
    )
    out["min_broll_sec"] = _num(
        data.get("min_broll_sec"), lo=0.3, hi=60.0,
        default=DEFAULT_MIN_BROLL_SEC, field="min_broll_sec",
    )
    out["max_broll_sec"] = _num(
        data.get("max_broll_sec"), lo=0.5, hi=120.0,
        default=DEFAULT_MAX_BROLL_SEC, field="max_broll_sec",
    )
    for lo_key, hi_key in (
        ("min_presenter_sec", "max_presenter_sec"),
        ("min_broll_sec", "max_broll_sec"),
    ):
        if out[lo_key] > out[hi_key]:
            raise ReelSettingsError(f"{lo_key} cannot exceed {hi_key}.")

    out["rhythm_ramp"] = _num(
        data.get("rhythm_ramp"), lo=0.0, hi=MAX_RHYTHM_RAMP,
        default=DEFAULT_RHYTHM_RAMP, field="rhythm_ramp",
    )
    out["snap_window_sec"] = _num(
        data.get("snap_window_sec"), lo=0.0, hi=5.0,
        default=DEFAULT_SNAP_WINDOW_SEC, field="snap_window_sec",
    )
    out["cut_jitter_sec"] = _num(
        data.get("cut_jitter_sec"), lo=0.0, hi=5.0,
        default=DEFAULT_CUT_JITTER_SEC, field="cut_jitter_sec",
    )

    transition = str(data.get("transition") or DEFAULT_TRANSITION).strip()
    if transition not in ALLOWED_TRANSITIONS:
        raise ReelSettingsError(
            "transition must be one of: " + ", ".join(sorted(ALLOWED_TRANSITIONS)) + "."
        )
    out["transition"] = transition
    out["transition_sec"] = _num(
        data.get("transition_sec"), lo=0.0, hi=MAX_TRANSITION_SEC,
        default=DEFAULT_TRANSITION_SEC, field="transition_sec",
    )
    # "cut" and a zero duration mean the same thing; normalize so the renderer
    # has one case to handle rather than two spellings of it.
    if transition == "cut":
        out["transition_sec"] = 0.0
    elif out["transition_sec"] <= 1e-6:
        out["transition"] = "cut"

    out["broll_zoom"] = _num(
        data.get("broll_zoom"), lo=1.0, hi=MAX_BROLL_ZOOM,
        default=DEFAULT_BROLL_ZOOM, field="broll_zoom",
    )
    out["presenter_anchor"] = str(
        data.get("presenter_anchor") or DEFAULT_PRESENTER_ANCHOR
    ).strip()
    if out["presenter_anchor"] not in ALLOWED_ANCHORS:
        raise ReelSettingsError(
            "presenter_anchor must be one of: " + ", ".join(sorted(ALLOWED_ANCHORS)) + "."
        )
    out["presenter_scale"] = _num(
        data.get("presenter_scale"), lo=0.05, hi=1.0,
        default=DEFAULT_PRESENTER_SCALE, field="presenter_scale",
    )
    out["presenter_margin_x"] = _num(
        data.get("presenter_margin_x"), lo=0.0, hi=0.5,
        default=DEFAULT_PRESENTER_MARGIN_X, field="presenter_margin_x",
    )
    out["presenter_margin_y"] = _num(
        data.get("presenter_margin_y"), lo=0.0, hi=0.5,
        default=DEFAULT_PRESENTER_MARGIN_Y, field="presenter_margin_y",
    )
    key = str(data.get("presenter_key") or DEFAULT_PRESENTER_KEY).strip()
    if key not in OVERLAY_KEY_MODES:
        # Anything else has to be a colour literal, and resolve_key_colour is
        # the one place that knows which spellings are accepted.
        try:
            resolve_key_colour(key)
        except CompositeSettingsError as e:
            raise ReelSettingsError(str(e)) from None
    out["presenter_key"] = key
    out["presenter_key_similarity"] = _num(
        data.get("presenter_key_similarity"), lo=0.01, hi=1.0,
        default=DEFAULT_KEY_SIMILARITY, field="presenter_key_similarity",
    )
    out["presenter_key_blend"] = _num(
        data.get("presenter_key_blend"), lo=0.0, hi=1.0,
        default=DEFAULT_KEY_BLEND, field="presenter_key_blend",
    )
    out["presenter_key_choke"] = _whole(
        data.get("presenter_key_choke"), lo=0, hi=4,
        default=DEFAULT_KEY_CHOKE, field="presenter_key_choke",
    )
    out["presenter_key_feather"] = _num(
        data.get("presenter_key_feather"), lo=0.0, hi=4.0,
        default=DEFAULT_KEY_FEATHER, field="presenter_key_feather",
    )

    scope = str(data.get("background_scope") or DEFAULT_BACKGROUND_SCOPE).strip()
    if scope not in ALLOWED_BACKGROUND_SCOPES:
        raise ReelSettingsError(
            "background_scope must be one of: "
            + ", ".join(sorted(ALLOWED_BACKGROUND_SCOPES)) + "."
        )
    out["background_scope"] = scope

    out["broll_scale"] = _num(
        data.get("broll_scale"), lo=MIN_BROLL_SCALE, hi=1.0,
        default=DEFAULT_BROLL_SCALE, field="broll_scale",
    )

    out["voice_gain_db"] = _num(
        data.get("voice_gain_db"), lo=MIN_GAIN_DB, hi=MAX_GAIN_DB,
        default=DEFAULT_VOICE_GAIN_DB, field="voice_gain_db",
    )
    out["bgm_gain_db"] = _num(
        data.get("bgm_gain_db"), lo=MIN_GAIN_DB, hi=MAX_GAIN_DB,
        default=DEFAULT_BGM_GAIN_DB, field="bgm_gain_db",
    )
    out["outro_gain_db"] = _num(
        data.get("outro_gain_db"), lo=MIN_GAIN_DB, hi=MAX_GAIN_DB,
        default=DEFAULT_OUTRO_GAIN_DB, field="outro_gain_db",
    )
    out["audio_join_fade_sec"] = _num(
        data.get("audio_join_fade_sec"), lo=0.0, hi=5.0,
        default=DEFAULT_AUDIO_JOIN_FADE_SEC, field="audio_join_fade_sec",
    )
    out["outro_fade_out_sec"] = _num(
        data.get("outro_fade_out_sec"), lo=0.0, hi=5.0,
        default=DEFAULT_OUTRO_FADE_OUT_SEC, field="outro_fade_out_sec",
    )
    raw_match = data.get("outro_match_loudness")
    out["outro_match_loudness"] = (
        DEFAULT_OUTRO_MATCH_LOUDNESS if raw_match is None else bool(raw_match)
    )

    out["pause_offset_db"] = _num(
        data.get("pause_offset_db"), lo=-20.0, hi=20.0,
        default=DEFAULT_PAUSE_OFFSET_DB, field="pause_offset_db",
    )
    out["pause_min_sec"] = _num(
        data.get("pause_min_sec"), lo=0.02, hi=3.0,
        default=DEFAULT_PAUSE_MIN_SEC, field="pause_min_sec",
    )

    group_by = str(data.get("group_by") or DEFAULT_GROUP_BY).strip()
    if group_by not in ALLOWED_GROUP_BY:
        raise ReelSettingsError(
            "group_by must be one of: " + ", ".join(sorted(ALLOWED_GROUP_BY)) + "."
        )
    out["group_by"] = group_by

    out["crf"] = _whole(data.get("crf"), lo=0, hi=51, default=DEFAULT_CRF, field="crf")
    preset = str(data.get("preset") or DEFAULT_PRESET).strip()
    if preset not in ALLOWED_PRESETS:
        raise ReelSettingsError(
            "preset must be one of: " + ", ".join(sorted(ALLOWED_PRESETS)) + "."
        )
    out["preset"] = preset
    encoder = str(data.get("video_encoder") or DEFAULT_VIDEO_ENCODER).strip()
    if encoder not in ALLOWED_VIDEO_ENCODERS:
        raise ReelSettingsError(
            "video_encoder must be one of: "
            + ", ".join(sorted(ALLOWED_VIDEO_ENCODERS)) + "."
        )
    out["video_encoder"] = encoder
    return out

"""I2 — where to cut, for the multi-scene ad reel.

Two jobs, deliberately separated so the interesting one can be tested without
ffmpeg or media:

* ``detect_pauses`` asks ffmpeg where the narrator draws breath.
* ``plan_timeline`` is pure. Given a body length, those pause times and the clip
  durations, it returns the segment schedule.

The picture alternates presenter / screen-recording and finishes on the store
capture, then the outro:

    P   B   P   B   P   [store]   [outro]

The presenter and the narration share one clock (see reel_settings), so a
presenter segment covering body time 8.0-11.0s shows presenter footage from
8.0-11.0s. It is never rewound to hide the gap - that is what makes the returns
look natural instead of stuttery.
"""
from __future__ import annotations

import random
import re
import subprocess
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Sequence

from engine.reel_settings import AUTO_TRANSITIONS

# Source keys. The planner never touches a path, so it can be unit-tested with
# nothing on disk; the renderer maps these back to files.
PRESENTER = "presenter"
STORE = "store"
OUTRO = "outro"


def broll_key(index: int) -> str:
    return f"broll:{index}"


class ReelTimelineError(ValueError):
    pass


@dataclass(frozen=True)
class Segment:
    """One shot on the finished timeline.

    ``start``/``visible`` describe where it sits in the output. ``source_start``
    and ``material`` describe what to pull from the clip: ``material`` is longer
    than ``visible`` by exactly one transition, because xfade consumes that
    overlap (see Timeline.total_sec).
    """
    role: str            # "presenter" | "broll" | "store" | "outro"
    source_key: str
    start: float         # position in the finished video
    visible: float       # how long it is on screen, transitions included
    source_start: float  # offset into the source clip's own looped timeline
    material: float      # how much source footage the renderer must supply
    transition: str = "cut"   # transition *into* this segment
    snapped: bool = False     # its in-point landed on a pause in the narration

    @property
    def source_end(self) -> float:
        return self.source_start + self.material


@dataclass
class Timeline:
    segments: list[Segment]
    body_sec: float
    outro_sec: float
    transition_sec: float
    pauses_used: int = 0
    notes: list[str] = field(default_factory=list)

    @property
    def total_sec(self) -> float:
        """Finished length.

        Visible durations tile the output with no gaps, so they simply add up.
        The transition overlaps live *inside* them - the extra frames each
        segment carries for the overlap are in ``material``, not here.
        """
        return sum(s.visible for s in self.segments)

    def describe(self) -> str:
        rows = []
        for s in self.segments:
            mark = "~" if s.snapped else " "
            rows.append(
                f"  {s.start:6.2f}s {mark}{s.role:<9} {s.visible:5.2f}s"
                f"  <- {s.source_key} @{s.source_start:.2f}s"
                + (f"  [{s.transition}]" if s.transition != "cut" else "")
            )
        return "\n".join(rows)


_MEAN_RE = re.compile(r"mean_volume:\s*(-?\d+(?:\.\d+)?)\s*dB")
_SILENCE_START_RE = re.compile(r"silence_start:\s*(-?\d+(?:\.\d+)?)")
_SILENCE_END_RE = re.compile(r"silence_end:\s*(-?\d+(?:\.\d+)?)")


def _ffmpeg_stderr(ffmpeg: str, args: list[str]) -> str:
    proc = subprocess.run(
        [ffmpeg, "-nostdin", "-v", "info", *args, "-f", "null", "-"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    return (proc.stderr or "") + (proc.stdout or "")


def detect_pauses(
    ffmpeg: str,
    audio: str | Path,
    *,
    offset_db: float = 3.0,
    min_sec: float = 0.14,
) -> list[float]:
    """Times where the narration pauses, as midpoints of each silent stretch.

    The threshold is the track's own mean level plus ``offset_db``, never a fixed
    number. A fixed -30 dB found 18 pauses in one of the reference voice-overs
    and none at all in another, purely because the second was mastered 4 dB
    hotter - its quietest moment never dipped under the absolute floor. Relative
    to each track's own level, all five yielded 7-26 usable pauses.

    Midpoints rather than starts: a cut placed where the silence *begins* still
    clips the tail of the preceding word on some tracks.
    """
    path = Path(audio)
    if not path.is_file():
        raise ReelTimelineError(f"Audio not found: {path}")

    probe = _ffmpeg_stderr(ffmpeg, ["-i", str(path), "-vn", "-af", "volumedetect"])
    m = _MEAN_RE.search(probe)
    if not m:
        # No level reading means no honest threshold; the planner falls back to
        # even spacing, which is worse but not wrong.
        return []
    threshold = float(m.group(1)) + float(offset_db)

    out = _ffmpeg_stderr(
        ffmpeg,
        ["-i", str(path), "-vn",
         "-af", f"silencedetect=noise={threshold:.2f}dB:d={min_sec:.3f}"],
    )
    starts = [float(x) for x in _SILENCE_START_RE.findall(out)]
    ends = [float(x) for x in _SILENCE_END_RE.findall(out)]

    pauses: list[float] = []
    for i, s in enumerate(starts):
        e = ends[i] if i < len(ends) else None
        pauses.append(s if e is None else (s + e) / 2.0)
    return sorted(p for p in pauses if p > 0.0)


_LUFS_RE = re.compile(r"Input Integrated:\s*(-?\d+(?:\.\d+)?)\s*LUFS")


def measure_loudness(ffmpeg: str, path: str | Path) -> float | None:
    """Integrated loudness in LUFS, or None when it cannot be read.

    Perceptual, not RMS, because the two answer different questions here: the
    narration has gaps between words and the outro's music does not, so RMS
    makes the music look far louder than it sounds. Measured on a finished ad,
    RMS put the outro 5.3 dB above the body while LUFS put it 2.6 LU above -
    still audible as a jump at the end, but not the 5 dB the raw number implied.
    """
    out = _ffmpeg_stderr(
        ffmpeg, ["-i", str(path), "-vn", "-af", "loudnorm=print_format=summary"]
    )
    m = _LUFS_RE.search(out)
    if not m:
        return None
    try:
        value = float(m.group(1))
    except ValueError:
        return None
    # loudnorm reports -70 (or lower) for effectively silent input; treating that
    # as a real reading would ask for a 50 dB boost.
    return value if value > -60.0 else None


def looks_like_a_cutout(ffmpeg: str, path: str | Path, at: float = 1.0) -> bool:
    """True when the top of the frame is black, i.e. a background-removed export.

    Cheap guard against the one mistake this pipeline cannot recover from: given
    a background video, the presenter has to be the *keyed* version. Handed the
    untouched original instead, colorkey finds no matte and the presenter pastes
    over the background as an opaque rectangle - a broken video that still
    renders and still reports success.

    Only the top edge is sampled, and that is the whole trick. These are vertical
    portraits, so the subject fills the lower half from side to side: measured
    across 27 real cut-outs, the bottom corners were black in only 12 and 13 of
    them, while top-left was black in 27, top-right in 26 and top-centre in 25.
    Against the 27 untouched takes of the same shoots, not one of those three
    points was black. Two of three is therefore a clean separation, where the
    four-corner rule this replaced - generalised from a single clip - rejected
    11 of the 27 genuine cut-outs.
    """
    points = ("8:8", "iw-28:8", "iw/2-10:8")
    black = 0
    for pos in points:
        proc = subprocess.run(
            [ffmpeg, "-nostdin", "-v", "error", "-ss", f"{at:.2f}", "-i", str(path),
             "-frames:v", "1",
             "-vf", f"crop=20:20:{pos},scale=1:1,format=rgb24",
             "-f", "rawvideo", "-"],
            capture_output=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        px = proc.stdout[:3]
        if len(px) == 3 and max(px) <= 24:
            black += 1
    return black >= 2


def _pattern(
    span: float,
    *,
    have_presenter: bool,
    have_broll: bool,
    hook: float,
    p_lo: float, p_hi: float,
    b_lo: float, b_hi: float,
) -> list[str]:
    """Alternating roles filling ``span``, always starting on the presenter.

    Picks the cutaway count whose natural segment lengths need the least
    stretching, rather than a fixed number of scenes: a 12s narration and a 45s
    one should not both get three cutaways.
    """
    if not have_presenter and not have_broll:
        raise ReelTimelineError("Need at least a presenter clip or a b-roll clip.")
    if not have_broll:
        return ["presenter"]
    if not have_presenter:
        return ["broll"]

    p_mid = (p_lo + p_hi) / 2.0
    b_mid = (b_lo + b_hi) / 2.0

    best_k, best_cost = 1, None
    for k in range(1, 9):
        natural = (k + 1) * p_mid + k * b_mid
        if natural <= 0:
            continue
        scale = span / natural
        # Distance from 1.0 in log space, but not symmetric: squashing means
        # *more* cuts than the shot lengths want, and too many cuts reads as
        # flicker while slightly long shots only read as calm. Without the
        # penalty the choice flips between five and seven shots on a hair.
        cost = (scale - 1.0) if scale >= 1.0 else (1.0 / scale - 1.0) * 1.25
        # A pattern whose presenter segments would fall under the hook length is
        # not usable however well it scales.
        if p_mid * scale < min(hook, p_lo):
            cost += 10.0
        if best_cost is None or cost < best_cost:
            best_k, best_cost = k, cost

    roles = ["presenter"]
    for _ in range(best_k):
        roles += ["broll", "presenter"]
    return roles


def _ideal_durations(roles: Sequence[str], span: float, *, hook: float,
                     p_mid: float, b_mid: float, ramp: float = 0.0) -> list[float]:
    """Shot lengths filling ``span``, lengthening towards the end.

    ``ramp`` is how much longer the last shot is than the first. The reference ad
    decelerates - its cutaways cluster early and its final presenter beat is the
    longest shot in the whole ad, immediately before the store payoff. Spacing
    the shots evenly instead made that closing beat the shortest, which is what
    read as flicker in the last third.
    """
    weights = [p_mid if r == "presenter" else b_mid for r in roles]
    if ramp > 1e-6 and len(weights) > 1:
        n = len(weights) - 1
        # Presenter shots only. What decelerates in the reference is the person
        # on camera - its cutaways were 5.1s and 2.0s, in that order, not a ramp
        # at all. Ramping the cutaways too pushed them past the length of the
        # recording itself, which then has to be slowed by up to 20% to cover
        # the shot; the presenter clip has no such ceiling.
        weights = [
            w * (1.0 + ramp * i / n) if roles[i] == "presenter" else w
            for i, w in enumerate(weights)
        ]
    total = sum(weights) or 1.0
    durs = [span * w / total for w in weights]

    # The hook is the one segment that must not be squeezed - it is what stops
    # the scroll - so it takes its length off the top and the rest share what is
    # left, instead of everything shrinking evenly.
    if roles and roles[0] == "presenter" and hook > durs[0] and len(durs) > 1:
        want = min(hook, span * 0.5)
        deficit = want - durs[0]
        rest = sum(durs[1:])
        if rest > deficit:
            durs = [want] + [d - deficit * d / rest for d in durs[1:]]
    return durs


def _snap(bound: float, pauses: Sequence[float], window: float) -> tuple[float, bool]:
    if not pauses or window <= 0:
        return bound, False
    best, best_d, found = bound, window, False
    for p in pauses:
        d = abs(p - bound)
        if d < best_d:
            best, best_d, found = p, d, True
    return best, found


def _enforce_min(bounds: list[float], mins: Sequence[float],
                 lo: float, hi: float) -> list[float]:
    """Push boundaries apart so no segment falls under its minimum.

    Forward then backward; if the span cannot hold the minimums at all, the
    caller's even spacing is returned instead of a schedule with negative-length
    shots.
    """
    n = len(mins)
    if sum(mins) > (hi - lo) + 1e-9:
        step = (hi - lo) / n
        return [lo + step * (i + 1) for i in range(n - 1)]

    out = list(bounds)
    prev = lo
    for i in range(len(out)):
        out[i] = max(out[i], prev + mins[i])
        prev = out[i]
    nxt = hi
    for i in range(len(out) - 1, -1, -1):
        out[i] = min(out[i], nxt - mins[i + 1])
        nxt = out[i]
    # The backward pass can undo the forward one when both are tight; one more
    # forward pass settles it, and infeasibility was ruled out above.
    prev = lo
    for i in range(len(out)):
        out[i] = max(out[i], prev + mins[i])
        prev = out[i]
    return out


def _presenter_origin(
    edges: Sequence[float], roles: Sequence[str], clip_dur: float, D: float,
    span: float, notes: list[str],
) -> float:
    """Where in the presenter clip to start, so its loop seam hides in a cutaway.

    A presenter clip shorter than the narration wraps back to its start at every
    multiple of its own length - measured on the real assets, 31 of 51 clips are
    12.4s against narrations of 17.7-26.9s. Landing that seam inside a presenter
    shot shows as the person jumping back mid-sentence.

    Sliding the clip's start offsets every seam together, which costs nothing:
    the cut rhythm is untouched, pause-snapping is untouched, and a talking-head
    loop has no privileged first frame. Nudging the cuts instead was tried first
    and could not fix the last presenter shot before the store capture, whose end
    is a fixed boundary - it left seams exposed for up to 1.07s.

    Returns 0.0 when the clip never wraps, or when no offset hides every seam
    (which is then reported rather than shipped silently).
    """
    if clip_dur <= 0.05 or clip_dur >= span:
        return 0.0

    def exposed(origin: float) -> float:
        """Seconds of seam visible inside a presenter shot at this offset."""
        total = 0.0
        for i, role in enumerate(roles):
            if role != "presenter":
                continue
            lo, hi = edges[i] - D, edges[i + 1]
            k = 1
            while True:
                seam = k * clip_dur - origin
                if seam >= hi:
                    break
                if seam > lo:
                    total += min(hi - seam, seam - lo)
                k += 1
                if k > 64:  # pathological clip_dur; stop rather than spin
                    break
        return total

    best, best_cost = 0.0, exposed(0.0)
    if best_cost <= 1e-9:
        return 0.0
    # 0.1s steps: finer than the eye can place a cut, coarse enough to stay cheap.
    step = 0.1
    n = int(clip_dur / step)
    for i in range(1, n + 1):
        origin = i * step
        cost = exposed(origin)
        if cost < best_cost - 1e-9:
            best, best_cost = origin, cost
            if best_cost <= 1e-9:
                break
    if best_cost > 1e-9:
        notes.append(
            f"The presenter clip ({clip_dur:.1f}s) loops more often than the "
            "cutaways can cover; a longer clip would avoid a visible jump."
        )
    return best



def plan_timeline(
    *,
    body_sec: float,
    presenter_dur: float | None,
    broll: Sequence[tuple[str, float]] = (),
    store: tuple[str, float] | None = None,
    outro_sec: float = 0.0,
    pauses: Sequence[float] = (),
    settings: dict[str, Any],
    seed: int = 0,
) -> Timeline:
    """Schedule the shots for one video.

    ``broll`` and ``store`` are ``(source_key, clip_duration)``. ``body_sec`` is
    the narration length - the picture is built to fit it exactly, and the outro
    is appended after.
    """
    if body_sec <= 0.05:
        raise ReelTimelineError("body_sec must be positive.")

    D = float(settings["transition_sec"])
    transition_name = str(settings["transition"])
    hook = float(settings["hook_sec"])
    p_lo, p_hi = float(settings["min_presenter_sec"]), float(settings["max_presenter_sec"])
    b_lo, b_hi = float(settings["min_broll_sec"]), float(settings["max_broll_sec"])
    jitter = float(settings["cut_jitter_sec"])
    window = float(settings["snap_window_sec"])
    rng = random.Random(seed)
    notes: list[str] = []

    have_presenter = presenter_dur is not None and presenter_dur > 0.05
    have_broll = bool(broll)

    # Never plan a cutaway longer than the recording can supply. A shot carries
    # one extra transition at its head, so anything past (clip - D) wraps inside
    # the shot and the scroll visibly snaps back to the top. Only tightened when
    # there is still room above the minimum; a recording shorter than that has to
    # loop, and says so below.
    if have_broll:
        shortest = min(d for _k, d in broll if d > 0)
        room = shortest - D
        if b_lo <= room < b_hi:
            b_hi = room

    # The store capture is the payoff shot and always sits last in the body.
    #
    # It is capped at (clip - one transition), never the whole clip: every shot
    # after the first carries an extra transition's worth of material at its
    # head, so asking for the clip's full length makes it wrap and the video
    # ends back on the *start* of the recording. That was visible in the first
    # real render - the install finished, then jumped back to the Install
    # button for the last 0.25s.
    store_visible = 0.0
    if store is not None:
        store_visible = min(max(0.0, float(store[1]) - D), b_hi, body_sec * 0.35)
        if store_visible < b_lo:
            # Too little room to show it properly; better to drop it than to
            # flash it for half a second.
            if body_sec * 0.35 < b_lo:
                notes.append(
                    "Narration too short to fit the store shot; it was left out."
                )
                store, store_visible = None, 0.0
            else:
                # Never past (clip - one transition): the shot carries an extra
                # transition at its head, so asking for more than the recording
                # holds makes it wrap and the video ends back on its first frame.
                store_visible = min(b_lo, max(0.0, float(store[1]) - D))

    span = body_sec - store_visible
    if span < max(p_lo, b_lo):
        # Everything went to the store shot. Give the body back its minimum.
        store_visible = max(0.0, body_sec - max(p_lo, b_lo))
        span = body_sec - store_visible

    roles = _pattern(
        span, have_presenter=have_presenter, have_broll=have_broll, hook=hook,
        p_lo=p_lo, p_hi=p_hi, b_lo=b_lo, b_hi=b_hi,
    )
    durs = _ideal_durations(
        roles, span, hook=hook,
        p_mid=(p_lo + p_hi) / 2.0, b_mid=(b_lo + b_hi) / 2.0,
        ramp=float(settings.get("rhythm_ramp") or 0.0),
    )

    # Interior boundaries, then jitter, then snap to the narration's pauses.
    bounds: list[float] = []
    acc = 0.0
    for d in durs[:-1]:
        acc += d
        bounds.append(acc)

    snapped_flags = [False] * len(bounds)
    for i, b in enumerate(bounds):
        moved = b + (rng.uniform(-jitter, jitter) if jitter > 0 else 0.0)
        moved = min(max(moved, 0.0), span)
        landed, did = _snap(moved, pauses, window)
        bounds[i], snapped_flags[i] = landed, did

    paired = sorted(zip(bounds, snapped_flags), key=lambda t: t[0])
    bounds = [b for b, _ in paired]
    snapped_flags = [f for _, f in paired]
    mins = [p_lo if r == "presenter" else b_lo for r in roles]
    fixed = _enforce_min(bounds, mins, 0.0, span)
    for i, (before, after) in enumerate(zip(bounds, fixed)):
        if abs(before - after) > 1e-6:
            snapped_flags[i] = False
    bounds = fixed

    # Boundaries -> segments. Presenter time is body time; b-roll clips run on
    # their own cursor so consecutive cutaways continue the scroll instead of
    # restarting it, wrapping around when the recording runs short.
    edges = [0.0, *bounds, span]
    # A short presenter clip wraps; slide its start so that seam falls while the
    # app is on screen. Costs nothing - the cut rhythm is already settled here.
    origin = (
        _presenter_origin(edges, roles, float(presenter_dur), D, span, notes)
        if have_presenter and presenter_dur else 0.0
    )
    cursors: dict[str, float] = {}
    segments: list[Segment] = []
    broll_at = 0

    def _add(role: str, key: str, start: float, visible: float,
             material_start: float, snapped: bool) -> None:
        """``material_start`` is the offset the renderer opens the source at.

        Every shot but the first carries one extra transition of material at its
        head, because xfade consumes that overlap. Callers pass an offset that
        already accounts for it, so this does not adjust it again.
        """
        first = not segments
        segments.append(Segment(
            role=role, source_key=key, start=start, visible=visible,
            source_start=max(0.0, material_start),
            material=visible if first else visible + D,
            transition="cut" if first else transition_name,
            snapped=snapped,
        ))

    for i, role in enumerate(roles):
        start, end = edges[i], edges[i + 1]
        visible = end - start
        if visible <= 1e-6:
            continue
        first = not segments
        snapped = snapped_flags[i - 1] if i > 0 else False
        if role == "presenter":
            # Presenter time *is* body time, so the shot opens exactly where the
            # narration has got to. This is the whole point: coming back to the
            # presenter must find them further along, not repeating themselves.
            _add("presenter", PRESENTER, start, visible,
                 (start if first else start - D) + origin, snapped)
        else:
            key, clip_dur = broll[broll_at % len(broll)]
            broll_at += 1
            material = visible if first else visible + D
            cur = cursors.get(key, 0.0)
            if clip_dur > 0 and cur + material > clip_dur + 1e-6:
                # The shot runs off the end of the recording. Wrapping inside it
                # would snap a scrolling list back to the top mid-scroll, which
                # reads as a glitch; restarting at 0 every time makes every
                # cutaway to this clip look identical. Taking the tail instead
                # keeps the shot continuous *and* shows different content.
                cur = max(0.0, clip_dur - material)
                if material > clip_dur + 1e-6:
                    notes.append(
                        f"{key} is shorter than a {visible:.1f}s cutaway, so "
                        "that shot slows it down to fit - or repeats it, when "
                        "slowing enough would look like slow motion. A longer "
                        "recording avoids both."
                    )
            _add("broll", key, start, visible, cur, snapped)
            cursors[key] = cur + material

    if store is not None and store_visible > 1e-6:
        _add("store", STORE, span, store_visible, 0.0, False)
    outro_visible = max(0.0, outro_sec - D) if outro_sec > 1e-6 else 0.0
    if outro_visible > 1e-6:
        _add("outro", OUTRO, body_sec, outro_visible, 0.0, False)

    mode = str(settings["transition"])
    if mode in ("auto", "varied"):
        # Deterministic per seed either way, so a re-run reproduces the same cut
        # and a batch still varies. "auto" settles on one effect for the whole
        # video: a different one on every cut is what made the first pass feel
        # restless rather than paced.
        if mode == "auto":
            chosen = rng.choice(AUTO_TRANSITIONS)
            segments = [
                s if s.transition == "cut" else replace(s, transition=chosen)
                for s in segments
            ]
        else:
            segments = [
                s if s.transition == "cut"
                else replace(s, transition=rng.choice(AUTO_TRANSITIONS))
                for s in segments
            ]

    return Timeline(
        segments=segments,
        body_sec=body_sec,
        outro_sec=outro_visible,
        transition_sec=D,
        pauses_used=sum(1 for s in segments if s.snapped),
        notes=notes,
    )


def validate_timeline(tl: Timeline, *, tolerance: float = 1e-6) -> None:
    """Assert the schedule tiles the output with no gaps or overlaps.

    Cheap, and it runs before every render: a drifting timeline shows up as
    audio that finishes before the picture, which is easy to ship and painful to
    debug from the finished file.
    """
    if not tl.segments:
        raise ReelTimelineError("Timeline has no segments.")
    cursor = 0.0
    for s in tl.segments:
        if abs(s.start - cursor) > tolerance:
            raise ReelTimelineError(
                f"Segment {s.role} starts at {s.start:.4f}s, expected {cursor:.4f}s."
            )
        if s.visible <= 0:
            raise ReelTimelineError(f"Segment {s.role} has non-positive length.")
        if s.material < s.visible - tolerance:
            raise ReelTimelineError(
                f"Segment {s.role} carries less material than it shows."
            )
        cursor += s.visible
    expected = tl.body_sec + tl.outro_sec
    if abs(cursor - expected) > 1e-3:
        raise ReelTimelineError(
            f"Timeline is {cursor:.3f}s but the narration plus outro is {expected:.3f}s."
        )
    # xfade needs the outgoing segment to be at least as long as the overlap.
    for s in tl.segments[1:]:
        if tl.transition_sec > 0 and s.visible + tolerance < tl.transition_sec:
            raise ReelTimelineError(
                f"Segment {s.role} ({s.visible:.2f}s) is shorter than the "
                f"{tl.transition_sec:.2f}s transition into it."
            )


__all__ = [
    "PRESENTER", "STORE", "OUTRO", "Segment", "Timeline",
    "ReelTimelineError", "broll_key", "detect_pauses", "plan_timeline",
    "validate_timeline",
]

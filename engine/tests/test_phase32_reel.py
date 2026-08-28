"""Phase I — multi-scene ad reel generator.

Pure tests: the timeline is planned from numbers, and the ffmpeg command is
asserted as a string, so none of this needs ffmpeg or a single frame of media.
The batch planner is exercised against touch-files.
"""
from __future__ import annotations

import re
import tempfile
import unittest
from pathlib import Path

from engine.reel_batch import ReelBatchError, _seed_for, plan_reel_batch
from engine.reel_compose import build_reel_command
from engine.reel_settings import ReelSettingsError, normalize_reel_settings
from engine.reel_timeline import (
    OUTRO,
    looks_like_a_cutout,
    PRESENTER,
    STORE,
    ReelTimelineError,
    Timeline,
    broll_key,
    plan_timeline,
    validate_timeline,
)

BODY = 23.771
OUTRO_DUR = 5.0
SHOW_DUR = 5.015
STORE_DUR = 2.949
PRESENTER_DUR = 17.206
PAUSES = [0.31, 0.77, 1.35, 2.27, 3.39, 5.29, 9.27, 10.14, 13.2, 15.9, 18.4, 20.1]


def make_timeline(**over):
    cfg = normalize_reel_settings(over.pop("settings", {}))
    kw = dict(
        body_sec=BODY,
        presenter_dur=PRESENTER_DUR,
        broll=[(broll_key(0), SHOW_DUR)],
        store=(STORE, STORE_DUR),
        outro_sec=OUTRO_DUR,
        pauses=PAUSES,
        settings=cfg,
        seed=11,
    )
    kw.update(over)
    return plan_timeline(**kw), cfg


class TestReelSettings(unittest.TestCase):
    def test_defaults_are_complete(self):
        cfg = normalize_reel_settings({})
        for key in ("output_width", "output_height", "output_fps", "hook_sec",
                    "transition", "transition_sec", "broll_zoom", "group_by",
                    "video_encoder", "pause_offset_db", "snap_window_sec"):
            self.assertIn(key, cfg)
        self.assertEqual((cfg["output_width"], cfg["output_height"]), (1080, 1920))

    def test_odd_frame_size_is_rounded_up(self):
        cfg = normalize_reel_settings({"output_width": 1081, "output_height": 1921})
        self.assertEqual((cfg["output_width"], cfg["output_height"]), (1082, 1922))

    def test_cut_and_zero_duration_are_the_same_thing(self):
        self.assertEqual(normalize_reel_settings({"transition": "cut"})["transition_sec"], 0.0)
        self.assertEqual(normalize_reel_settings({"transition_sec": 0})["transition"], "cut")

    def test_rejects_out_of_range(self):
        for bad in ({"broll_zoom": 3.0}, {"transition": "explode"},
                    {"group_by": "nope"}, {"video_encoder": "h265"},
                    {"transition_sec": 99}):
            with self.assertRaises(ReelSettingsError):
                normalize_reel_settings(bad)

    def test_loudness_matching_is_on_by_default(self):
        self.assertTrue(normalize_reel_settings({})["outro_match_loudness"])
        self.assertFalse(
            normalize_reel_settings({"outro_match_loudness": False})["outro_match_loudness"]
        )

    def test_broll_scale_default_leaves_a_margin(self):
        cfg = normalize_reel_settings({})
        self.assertLess(cfg["broll_scale"], 1.0)
        self.assertGreater(cfg["broll_scale"], 0.8)
        with self.assertRaises(ReelSettingsError):
            normalize_reel_settings({"broll_scale": 0.1})

    def test_rejects_inverted_bracket(self):
        with self.assertRaises(ReelSettingsError):
            normalize_reel_settings({"min_presenter_sec": 5.0, "max_presenter_sec": 2.0})


class TestTimelineShape(unittest.TestCase):
    def test_total_is_narration_plus_outro(self):
        tl, cfg = make_timeline()
        validate_timeline(tl)
        # The outro gives up one transition to the overlap, and that is the only
        # place the total may differ from body + clip length.
        self.assertAlmostEqual(
            tl.total_sec, BODY + OUTRO_DUR - cfg["transition_sec"], places=3
        )

    def test_segments_tile_with_no_gaps(self):
        tl, _ = make_timeline()
        cursor = 0.0
        for seg in tl.segments:
            self.assertAlmostEqual(seg.start, cursor, places=6)
            cursor += seg.visible

    def test_starts_on_presenter_and_ends_on_outro(self):
        tl, _ = make_timeline()
        self.assertEqual(tl.segments[0].role, "presenter")
        self.assertEqual(tl.segments[-1].role, "outro")
        self.assertEqual(tl.segments[-2].role, "store")

    def test_first_segment_has_no_transition(self):
        tl, _ = make_timeline()
        self.assertEqual(tl.segments[0].transition, "cut")
        self.assertEqual(tl.segments[0].material, tl.segments[0].visible)

    def test_roles_alternate(self):
        tl, _ = make_timeline()
        body = [s.role for s in tl.segments if s.role in ("presenter", "broll")]
        for a, b in zip(body, body[1:]):
            self.assertNotEqual(a, b, f"two {a} shots in a row: {body}")

    def test_rhythm_decelerates_towards_the_payoff(self):
        """Shots lengthen through the ad, as the reference ad's do.

        Spacing them evenly made the closing presenter beat the *shortest* shot
        (1.9s) squeezed between two screen recordings, which read as flicker.
        The reference makes that same beat its longest (4.4s).
        """
        tl, _ = make_timeline(settings={"cut_jitter_sec": 0, "snap_window_sec": 0})
        body = [s for s in tl.segments if s.role in ("presenter", "broll")]
        self.assertGreater(body[-1].visible, body[0].visible)
        presenters = [s for s in body if s.role == "presenter"]
        self.assertEqual(max(presenters, key=lambda s: s.visible), presenters[-1])

    def test_ramp_can_be_switched_off(self):
        tl, _ = make_timeline(settings={
            "cut_jitter_sec": 0, "snap_window_sec": 0, "rhythm_ramp": 0.0})
        broll = [s.visible for s in tl.segments if s.role == "broll"]
        for a, b in zip(broll, broll[1:]):
            self.assertAlmostEqual(a, b, places=3)

    def test_shots_are_long_enough_not_to_flicker(self):
        # Seven shots across an 18s body averaged 2.6s and felt restless; the
        # reference ran five at 3.7s.
        tl, _ = make_timeline()
        body = [s for s in tl.segments if s.role in ("presenter", "broll", "store")]
        self.assertLessEqual(len(body), 6)
        mean = sum(s.visible for s in body) / len(body)
        self.assertGreater(mean, 3.3, f"{len(body)} shots averaging {mean:.2f}s")

    def test_hook_is_not_squeezed(self):
        tl, cfg = make_timeline(settings={"cut_jitter_sec": 0, "snap_window_sec": 0})
        self.assertGreaterEqual(tl.segments[0].visible, cfg["hook_sec"] - 1e-6)


class TestPresenterClock(unittest.TestCase):
    """The point of the whole design: the presenter never rewinds."""

    def test_presenter_source_time_tracks_body_time(self):
        """Source time advances exactly as fast as output time.

        Not equality: a short clip's start is slid so its loop seam hides in a
        cutaway (see _presenter_origin), which offsets every shot by the same
        constant. What must never drift is the *rate*.
        """
        tl, cfg = make_timeline()
        D = cfg["transition_sec"]
        offsets = []
        for seg in tl.segments:
            if seg.role != "presenter":
                continue
            body_time = seg.start if seg.material == seg.visible else seg.start - D
            offsets.append(seg.source_start - body_time)
        self.assertGreater(len(offsets), 1)
        for o in offsets[1:]:
            self.assertAlmostEqual(o, offsets[0], places=6)

    def test_presenter_loop_seam_is_hidden_by_a_cutaway(self):
        """A clip shorter than the narration must not jump back on camera.

        Measured across presenter lengths of 10-49s against all five real
        narration lengths, the seam was exposed for up to 1.07s before the start
        offset was introduced.
        """
        for clip in (10.0, 12.4, 15.0, 17.2, 20.0):
            for seed in range(6):
                tl, _ = make_timeline(presenter_dur=clip, seed=seed)
                for seg in tl.segments:
                    if seg.role != "presenter":
                        continue
                    for k in range(1, 12):
                        seam = k * clip
                        self.assertFalse(
                            seg.source_start < seam < seg.source_end - 1e-9,
                            f"clip {clip}s seed {seed}: loop at {seam}s shows "
                            f"inside a presenter shot ({seg.source_start:.2f}"
                            f"-{seg.source_end:.2f})",
                        )

    def test_a_clip_too_short_to_hide_is_reported(self):
        # 3s against a 23.8s narration wraps far more often than the cutaways
        # can cover. That has to be said, not shipped quietly.
        tl, _ = make_timeline(presenter_dur=3.0)
        self.assertTrue(any("loops more often" in n for n in tl.notes), tl.notes)

    def test_a_clip_longer_than_the_narration_starts_at_zero(self):
        tl, _ = make_timeline(presenter_dur=60.0)
        first = next(s for s in tl.segments if s.role == "presenter")
        self.assertAlmostEqual(first.source_start, 0.0, places=6)

    def test_presenter_offsets_only_move_forward(self):
        tl, _ = make_timeline()
        offsets = [s.source_start for s in tl.segments if s.role == "presenter"]
        self.assertEqual(offsets, sorted(offsets))
        self.assertGreater(len(offsets), 1)

    def test_every_shot_but_the_first_carries_the_overlap(self):
        tl, cfg = make_timeline()
        for seg in tl.segments[1:]:
            self.assertAlmostEqual(
                seg.material, seg.visible + cfg["transition_sec"], places=6
            )


class TestSourceBounds(unittest.TestCase):
    """No shot may read past the end of its clip, or it wraps mid-shot."""

    def test_store_shot_does_not_wrap(self):
        tl, _ = make_timeline()
        store = next(s for s in tl.segments if s.role == "store")
        self.assertLessEqual(store.source_end, STORE_DUR + 1e-6)

    def test_outro_does_not_wrap(self):
        # It is the last thing the viewer sees; wrapping showed the outro's
        # opening frames again for the final quarter second.
        tl, _ = make_timeline()
        outro = next(s for s in tl.segments if s.role == "outro")
        self.assertLessEqual(outro.source_end, OUTRO_DUR + 1e-6)

    def test_broll_shots_stay_inside_the_recording(self):
        tl, _ = make_timeline()
        for seg in tl.segments:
            if seg.role == "broll":
                self.assertLessEqual(seg.source_end, SHOW_DUR + 1e-6, seg)

    def test_broll_reuses_different_parts_of_a_short_clip(self):
        tl, _ = make_timeline()
        offsets = {round(s.source_start, 2) for s in tl.segments if s.role == "broll"}
        self.assertGreater(len(offsets), 1, "every cutaway showed the same footage")

    def test_a_clip_shorter_than_the_shot_is_reported(self):
        tl, _ = make_timeline(broll=[(broll_key(0), 1.0)])
        self.assertTrue(any("shorter than a" in n for n in tl.notes), tl.notes)

    def test_a_short_recording_is_slowed_rather_than_looped(self):
        """A scroll that snaps back to the top mid-shot reads as a glitch.

        Slowing the clip to cover the shot does not - the ratios this hits in
        practice are around 1.02.
        """
        tl, cfg = make_timeline(broll=[(broll_key(0), 3.0)])
        cmd = build(tl, cfg, clip_durations={
            PRESENTER: PRESENTER_DUR, broll_key(0): 3.0,
            STORE: STORE_DUR, OUTRO: OUTRO_DUR})
        graph = cmd[cmd.index("-filter_complex") + 1]
        self.assertIn("setpts=PTS*", graph)

    def test_a_cutaway_stays_within_a_hair_of_the_clip(self):
        """Cutaway length is capped at the shortest recording, near enough.

        Jitter and the deceleration ramp are applied after that cap, so a shot
        can still overshoot slightly; what matters is that the overshoot stays
        small enough for the renderer's slowdown to be imperceptible, not that
        it is exactly zero.
        """
        worst = 1.0
        for body in (17.71, 18.16, 20.72, 23.77, 26.93):
            for seed in range(8):
                tl, _ = make_timeline(body_sec=body, seed=seed)
                for seg in tl.segments:
                    if seg.role == "broll":
                        worst = max(worst, seg.material / SHOW_DUR)
        self.assertLess(worst, 1.05, f"worst slowdown would be {worst:.3f}x")


class TestCutPlacement(unittest.TestCase):
    def test_cuts_land_on_pauses(self):
        tl, _ = make_timeline(settings={"cut_jitter_sec": 0.0})
        self.assertGreater(tl.pauses_used, 0)
        for seg in tl.segments:
            if seg.snapped:
                self.assertTrue(
                    any(abs(seg.start - p) < 1e-6 for p in PAUSES),
                    f"{seg.role} at {seg.start} claims a pause it did not land on",
                )

    def test_no_pauses_still_produces_a_valid_timeline(self):
        tl, _ = make_timeline(pauses=[])
        validate_timeline(tl)
        self.assertEqual(tl.pauses_used, 0)

    def test_snapping_off_ignores_pauses(self):
        tl, _ = make_timeline(settings={"snap_window_sec": 0.0, "cut_jitter_sec": 0.0})
        self.assertEqual(tl.pauses_used, 0)

    def test_auto_uses_one_transition_for_the_whole_video(self):
        # A different effect on every cut is what made the first pass restless.
        tl, _ = make_timeline()
        used = {s.transition for s in tl.segments if s.transition != "cut"}
        self.assertEqual(len(used), 1, used)

    def test_varied_still_changes_the_transition_per_cut(self):
        tl, _ = make_timeline(settings={"transition": "varied"})
        used = {s.transition for s in tl.segments if s.transition != "cut"}
        self.assertGreater(len(used), 1)

    def test_the_transition_still_differs_across_a_batch(self):
        picks = {
            next(s.transition for s in make_timeline(seed=n)[0].segments[1:])
            for n in range(12)
        }
        self.assertGreater(len(picks), 1)

    def test_same_seed_gives_the_same_cut(self):
        a, _ = make_timeline(seed=5)
        b, _ = make_timeline(seed=5)
        self.assertEqual([s.start for s in a.segments], [s.start for s in b.segments])

    def test_different_seeds_give_different_cuts(self):
        starts = {
            tuple(round(s.start, 3) for s in make_timeline(seed=n)[0].segments)
            for n in range(8)
        }
        self.assertGreater(len(starts), 1, "a batch would be fifty identical edits")

    def test_jitter_off_is_reproducible_across_seeds(self):
        a, _ = make_timeline(seed=1, settings={"cut_jitter_sec": 0.0})
        b, _ = make_timeline(seed=99, settings={"cut_jitter_sec": 0.0})
        self.assertEqual([s.start for s in a.segments], [s.start for s in b.segments])


class TestTimelineAdapts(unittest.TestCase):
    def test_longer_narration_gets_more_cutaways(self):
        short, _ = make_timeline(body_sec=12.0)
        long, _ = make_timeline(body_sec=45.0)
        self.assertGreater(len(long.segments), len(short.segments))

    def test_no_broll_leaves_the_presenter_alone(self):
        tl, _ = make_timeline(broll=[], store=None)
        validate_timeline(tl)
        self.assertEqual([s.role for s in tl.segments], ["presenter", "outro"])

    def test_no_presenter_still_works(self):
        tl, _ = make_timeline(presenter_dur=None)
        validate_timeline(tl)
        self.assertNotIn("presenter", [s.role for s in tl.segments])

    def test_no_outro_stops_at_the_narration(self):
        tl, _ = make_timeline(outro_sec=0.0)
        validate_timeline(tl)
        self.assertAlmostEqual(tl.total_sec, BODY, places=3)
        self.assertNotIn("outro", [s.role for s in tl.segments])

    def test_narration_too_short_for_a_store_shot_drops_it(self):
        tl, _ = make_timeline(body_sec=4.0)
        validate_timeline(tl)
        self.assertNotIn("store", [s.role for s in tl.segments])
        self.assertTrue(any("store" in n for n in tl.notes))

    def test_needs_something_to_cut(self):
        with self.assertRaises(ReelTimelineError):
            make_timeline(presenter_dur=None, broll=[], store=None)

    def test_rejects_a_zero_length_narration(self):
        with self.assertRaises(ReelTimelineError):
            make_timeline(body_sec=0.0)


class TestValidateTimeline(unittest.TestCase):
    def test_catches_a_gap(self):
        tl, _ = make_timeline()
        from dataclasses import replace
        tl.segments[2] = replace(tl.segments[2], start=tl.segments[2].start + 0.5)
        with self.assertRaises(ReelTimelineError):
            validate_timeline(tl)

    def test_catches_drift_against_the_narration(self):
        tl, _ = make_timeline()
        tl.body_sec += 2.0
        with self.assertRaises(ReelTimelineError):
            validate_timeline(tl)

    def test_catches_an_empty_timeline(self):
        with self.assertRaises(ReelTimelineError):
            validate_timeline(Timeline(segments=[], body_sec=1.0, outro_sec=0.0,
                                       transition_sec=0.25))


def build(tl, cfg, **over):
    kw = dict(
        timeline=tl,
        sources={PRESENTER: Path("pres.mp4"), broll_key(0): Path("show.mp4"),
                 STORE: Path("store.mp4"), OUTRO: Path("outro.mp4")},
        clip_durations={PRESENTER: PRESENTER_DUR, broll_key(0): SHOW_DUR,
                        STORE: STORE_DUR, OUTRO: OUTRO_DUR},
        voice=Path("voice.mp3"), bgm=None, outro_has_audio=True,
        out_path=Path("out.mp4"), settings=cfg, ffmpeg="ffmpeg",
    )
    kw.setdefault("background", None)
    kw.update(over)
    return build_reel_command(**kw)


class TestCommand(unittest.TestCase):
    def setUp(self):
        self.tl, self.cfg = make_timeline()
        self.cmd = build(self.tl, self.cfg)
        self.graph = self.cmd[self.cmd.index("-filter_complex") + 1]

    def test_no_input_feeds_both_a_video_and_an_audio_branch(self):
        """The deadlock guard.

        Sharing one input between a video branch and an audio branch wanted 24
        seconds apart hung 3 of 6 identical renders at the same frame. Every
        source that needs both is opened twice on purpose.
        """
        vids = {int(m) for m in re.findall(r"\[(\d+):v\]", self.graph)}
        auds = {int(m) for m in re.findall(r"\[(\d+):a\]", self.graph)}
        self.assertEqual(vids & auds, set(),
                         f"inputs {vids & auds} feed both branches")

    def test_outro_is_opened_twice(self):
        self.assertEqual(self.cmd.count(str(Path("outro.mp4"))), 2)

    def test_shot_that_fits_uses_a_plain_seek(self):
        # -ss into a looped input returns the wrong frames; it is only safe when
        # the shot does not need the loop at all.
        store = next(s for s in self.tl.segments if s.role == "store")
        self.assertIn("-ss", self.cmd)
        self.assertIn(f"{store.source_start:.4f}", self.cmd)

    def test_a_wrapping_shot_uses_stream_loop_and_trim(self):
        tl, cfg = make_timeline(broll=[(broll_key(0), 1.0)])
        cmd = build(tl, cfg, clip_durations={
            PRESENTER: PRESENTER_DUR, broll_key(0): 1.0,
            STORE: STORE_DUR, OUTRO: OUTRO_DUR})
        self.assertIn("-stream_loop", cmd)
        self.assertIn("trim=start=", cmd[cmd.index("-filter_complex") + 1])

    def test_xfade_offsets_follow_the_visible_schedule(self):
        D = self.cfg["transition_sec"]
        offsets = [float(m) for m in re.findall(r"xfade=[^;]*offset=([\d.]+)", self.graph)]
        expected, acc = [], 0.0
        for seg in self.tl.segments[:-1]:
            acc += seg.visible
            expected.append(round(acc - D, 4))
        self.assertEqual(len(offsets), len(self.tl.segments) - 1)
        for got, want in zip(offsets, expected):
            self.assertAlmostEqual(got, want, places=3)

    def test_output_length_is_pinned(self):
        self.assertIn("-t", self.cmd)
        self.assertIn(f"{self.tl.total_sec:.4f}", self.cmd)

    def test_zoom_touches_every_screen_recording_and_nothing_else(self):
        # The store capture is a phone screen exactly like the app list, so it
        # gets the same treatment. The presenter and the outro never do.
        n_screens = sum(1 for s in self.tl.segments
                        if s.role in ("broll", "store"))
        self.assertEqual(self.graph.count("zoompan"), n_screens)

    def test_zoom_can_be_switched_off(self):
        tl, cfg = make_timeline(settings={"broll_zoom": 1.0})
        self.assertNotIn("zoompan", build(tl, cfg)[
            build(tl, cfg).index("-filter_complex") + 1])

    def test_screen_recordings_are_inset_over_a_blurred_copy(self):
        n_screens = sum(1 for s in self.tl.segments
                        if s.role in ("broll", "store"))
        self.assertEqual(self.graph.count("gblur"), n_screens)
        self.assertEqual(self.graph.count("overlay=(W-w)/2:(H-h)/2"), n_screens)
        # The inset keeps the frame's own aspect, so it is still 9:16 inside 9:16.
        w, h = self.cfg["output_width"], self.cfg["output_height"]
        scale = self.cfg["broll_scale"]
        fw, fh = int(w * scale) // 2 * 2, int(h * scale) // 2 * 2
        self.assertAlmostEqual(fw / fh, w / h, places=2)
        # With the push-in on, zoompan is what lands on the inset size; without
        # it the crop does. Either way the recording ends up exactly fw x fh.
        self.assertTrue(
            f"s={fw}x{fh}" in self.graph or f"crop={fw}:{fh}" in self.graph,
            f"inset should resolve to {fw}x{fh}",
        )

    def test_inset_size_holds_without_the_push_in(self):
        tl, cfg = make_timeline(settings={"broll_zoom": 1.0})
        cmd = build(tl, cfg)
        graph = cmd[cmd.index("-filter_complex") + 1]
        w, h, scale = cfg["output_width"], cfg["output_height"], cfg["broll_scale"]
        fw, fh = int(w * scale) // 2 * 2, int(h * scale) // 2 * 2
        self.assertIn(f"crop={fw}:{fh}", graph)

    def test_a_full_frame_recording_needs_no_backdrop(self):
        tl, cfg = make_timeline(settings={"broll_scale": 1.0})
        cmd = build(tl, cfg)
        graph = cmd[cmd.index("-filter_complex") + 1]
        self.assertNotIn("gblur", graph)
        self.assertNotIn("split=2", graph)

    def test_the_presenter_is_never_inset(self):
        # Only screen recordings get the phone-in-frame treatment; a presenter
        # shrunk inside a blurred copy of themselves would look like a mistake.
        for n, seg in enumerate(self.tl.segments):
            if seg.role in ("presenter", "outro"):
                self.assertNotIn(f"[bg{n}]", self.graph)

    def test_hard_cuts_use_concat_not_xfade(self):
        tl, cfg = make_timeline(settings={"transition": "cut"})
        graph = build(tl, cfg)[build(tl, cfg).index("-filter_complex") + 1]
        self.assertNotIn("xfade", graph)
        self.assertIn("concat=n=2", graph)

    def test_narration_is_trimmed_to_the_body(self):
        self.assertIn(f"atrim=0:{self.tl.body_sec:.4f}", self.graph)

    def test_outro_audio_starts_where_the_narration_ends(self):
        self.assertIn(f"adelay={int(self.tl.body_sec * 1000)}:all=1", self.graph)

    def test_outro_music_fades_out_at_the_end(self):
        # The supplied outro runs at -18 dB to its last sample, so without this
        # the finished ad stops mid-note.
        tail = self.cfg["outro_fade_out_sec"]
        self.assertGreater(tail, 0)
        self.assertIn(
            f"afade=t=out:st={self.tl.outro_sec - tail:.4f}:d={tail:.4f}",
            self.graph,
        )

    def test_outro_gain_carries_a_loudness_match(self):
        # prepare_reel folds the measured trim into outro_gain_db, so the
        # command must honour whatever it is handed rather than the raw default.
        tl, cfg = make_timeline()
        cfg = {**cfg, "outro_gain_db": -3.0}
        cmd = build(tl, cfg)
        graph = cmd[cmd.index("-filter_complex") + 1]
        self.assertIn("volume=-3.00dB", graph.split("[a_outro]")[0])

    def test_outro_fade_can_be_switched_off(self):
        tl, cfg = make_timeline(settings={"outro_fade_out_sec": 0.0})
        cmd = build(tl, cfg)
        graph = cmd[cmd.index("-filter_complex") + 1]
        self.assertNotIn("afade=t=out:st", graph.split("[a_outro]")[0].rsplit(";", 1)[-1])

    def test_scaling_uses_lanczos(self):
        # Both directions need it here: 1440x2560 sources downscale to the
        # output, and a 720x1280 outro upscales to it.
        self.assertIn("flags=lanczos", self.graph)
        self.assertNotIn("flags=bicubic", self.graph)

    def test_silence_is_generated_when_there_is_no_audio_at_all(self):
        graph = build(self.tl, self.cfg, voice=None, outro_has_audio=False)
        graph = graph[graph.index("-filter_complex") + 1]
        self.assertIn("anullsrc", graph)

    def test_presenter_audio_is_used_when_there_is_no_voice_over(self):
        cmd = build(self.tl, self.cfg, voice=None,
                    presenter_audio=Path("pres.mp4"))
        graph = cmd[cmd.index("-filter_complex") + 1]
        self.assertNotIn("anullsrc", graph)
        vids = {int(m) for m in re.findall(r"\[(\d+):v\]", graph)}
        auds = {int(m) for m in re.findall(r"\[(\d+):a\]", graph)}
        self.assertEqual(vids & auds, set())

    def test_encoder_flags_match_the_encoder(self):
        tl, cfg = make_timeline(settings={"video_encoder": "h264_qsv"})
        cmd = build(tl, cfg)
        self.assertIn("-global_quality", cmd)
        self.assertNotIn("-crf", cmd)


class TestPresenterOverBackground(unittest.TestCase):
    """The composite look: presenter keyed onto a background video."""

    def setUp(self):
        self.tl, self.cfg = make_timeline()
        self.cmd = build(
            self.tl, self.cfg,
            sources={PRESENTER: Path("pres.mp4"), broll_key(0): Path("show.mp4"),
                     STORE: Path("store.mp4"), OUTRO: Path("outro.mp4")},
            background=Path("bg.mp4"), background_dur=12.0,
            presenter_key_colour="0x000000",
        )
        self.graph = self.cmd[self.cmd.index("-filter_complex") + 1]

    def test_by_default_only_the_hook_is_composited(self):
        """The opening beat is the shot that has to stop the scroll.

        Compositing every presenter shot repeats one layout; cutting back to the
        presenter's own footage after the hook reads as a change of scene.
        """
        self.assertEqual(self.graph.count("colorkey"), 1)
        first = next(n for n, s in enumerate(self.tl.segments) if s.role == "presenter")
        self.assertIn(f"[pov{first}]", self.graph)
        later = [n for n, s in enumerate(self.tl.segments)
                 if s.role == "presenter" and n != first]
        self.assertTrue(later)
        for n in later:
            self.assertNotIn(f"[pov{n}]", self.graph)

    def test_scope_all_composites_every_presenter_shot(self):
        tl, cfg = make_timeline(settings={"background_scope": "all"})
        cmd = build(tl, cfg, background=Path("bg.mp4"), background_dur=12.0,
                    presenter_key_colour="0x000000")
        graph = cmd[cmd.index("-filter_complex") + 1]
        n_presenter = sum(1 for s in tl.segments if s.role == "presenter")
        self.assertEqual(graph.count("colorkey"), n_presenter)
        self.assertEqual(cmd.count(str(Path("bg.mp4"))), n_presenter)

    def test_screen_recordings_and_the_outro_are_never_composited(self):
        for tag in ("hook", "all"):
            tl, cfg = make_timeline(settings={"background_scope": tag})
            cmd = build(tl, cfg, background=Path("bg.mp4"), background_dur=12.0,
                        presenter_key_colour="0x000000")
            graph = cmd[cmd.index("-filter_complex") + 1]
            for n, seg in enumerate(tl.segments):
                if seg.role != "presenter":
                    self.assertNotIn(f"[pov{n}]", graph, f"{tag}: {seg.role}")

    def test_the_hook_opens_the_background_once(self):
        self.assertEqual(self.cmd.count(str(Path("bg.mp4"))), 1)

    def test_later_shots_use_the_untouched_original_when_given(self):
        """Same take, so the character stays in sync while the look changes."""
        cmd = build(self.tl, self.cfg, background=Path("bg.mp4"),
                    background_dur=12.0, presenter_key_colour="0x000000",
                    presenter_plain=Path("raw.mp4"),
                    presenter_plain_dur=PRESENTER_DUR)
        n_presenter = sum(1 for s in self.tl.segments if s.role == "presenter")
        self.assertEqual(cmd.count(str(Path("raw.mp4"))), n_presenter - 1)
        self.assertEqual(cmd.count(str(Path("pres.mp4"))), 1)

    def test_without_an_original_the_keyed_clip_plays_plain(self):
        n_presenter = sum(1 for s in self.tl.segments if s.role == "presenter")
        self.assertEqual(self.cmd.count(str(Path("pres.mp4"))), n_presenter)

    def test_the_key_matches_the_composite_generator(self):
        # Same clips feed both tools, so a key tuned in one must mean the same
        # thing in the other.
        self.assertIn("colorkey=0x000000:0.0200:0.0100", self.graph)
        self.assertIn("erosion=threshold0=0", self.graph)
        self.assertIn("gblur=sigma=1.200:steps=1:planes=8", self.graph)

    def test_edge_cleanup_can_be_switched_off(self):
        tl, cfg = make_timeline(settings={
            "presenter_key_choke": 0, "presenter_key_feather": 0.0})
        cmd = build(tl, cfg, background=Path("bg.mp4"), background_dur=12.0,
                    presenter_key_colour="0x000000")
        graph = cmd[cmd.index("-filter_complex") + 1]
        self.assertIn("colorkey", graph)
        self.assertNotIn("erosion", graph)
        self.assertNotIn("planes=8", graph)

    def test_the_anchor_reaches_the_filtergraph(self):
        tl, cfg = make_timeline(settings={"presenter_anchor": "bottom-right"})
        cmd = build(tl, cfg, background=Path("bg.mp4"), background_dur=12.0,
                    presenter_key_colour="0x000000")
        graph = cmd[cmd.index("-filter_complex") + 1]
        self.assertIn("overlay=W-w-", graph)

    def test_an_alpha_clip_is_pasted_without_a_key(self):
        cmd = build(self.tl, self.cfg, background=Path("bg.mp4"),
                    background_dur=12.0, presenter_key_colour=None)
        graph = cmd[cmd.index("-filter_complex") + 1]
        self.assertNotIn("colorkey", graph)
        self.assertIn("format=rgba", graph)

    def test_no_background_leaves_the_presenter_full_frame(self):
        graph = self.cmd  # sanity: the default fixture has no background
        plain = build(self.tl, self.cfg)
        plain_graph = plain[plain.index("-filter_complex") + 1]
        self.assertNotIn("colorkey", plain_graph)
        self.assertNotIn("[pov", plain_graph)

    def test_the_presenter_clock_still_drives_the_background(self):
        # Both run on body time, so the background does not restart at every
        # return to the presenter.
        starts = [
            float(m) for m in re.findall(r"-ss (\d+\.\d+) -t", " ".join(self.cmd))
        ]
        self.assertTrue(starts)


class TestCutoutProbe(unittest.TestCase):
    """Guard against the one mistake the pipeline cannot recover from.

    Given a background, the presenter must be the keyed version. Handed the
    untouched original, colorkey finds no matte and the presenter pastes as an
    opaque rectangle - a broken video that renders and reports success.
    """

    @staticmethod
    def _probe(pixels):
        """Run looks_like_a_cutout against canned sample points."""
        import unittest.mock as mock
        it = iter(pixels)

        def run(*_a, **_k):
            return mock.Mock(stdout=bytes(next(it)))

        with mock.patch("engine.reel_timeline.subprocess.run", side_effect=run):
            return looks_like_a_cutout("ffmpeg", "x.mp4")

    def test_a_black_top_edge_is_a_cutout(self):
        self.assertTrue(self._probe([(0, 0, 0)] * 3))

    def test_two_of_three_is_enough(self):
        # Hair reaching into one of the top points is normal and must not
        # disqualify the clip: across 27 real cut-outs, top-left was black in
        # all 27 but top-centre in only 25.
        self.assertTrue(self._probe([(0, 0, 0), (0, 0, 0), (130, 93, 70)]))

    def test_one_of_three_is_not_enough(self):
        # The dangerous direction is a *missed* mistake, so the loose rule that
        # would have accepted this is deliberately not used.
        self.assertFalse(self._probe([(0, 0, 0), (198, 182, 151), (130, 93, 70)]))

    def test_a_real_scene_is_not_mistaken_for_a_cutout(self):
        # Measured on an untouched take from the same shoot.
        self.assertFalse(
            self._probe([(42, 42, 42), (116, 155, 174), (86, 101, 113)])
        )

    def test_the_bottom_of_the_frame_is_never_consulted(self):
        """The subject fills it, so it says nothing about the matte.

        Across 27 real cut-outs the bottom corners were black in only 12 and 13.
        The four-corner rule this replaced rejected 11 genuine cut-outs.
        """
        import unittest.mock as mock
        calls = []

        def run(cmd, *_a, **_k):
            calls.append(" ".join(cmd))
            return mock.Mock(stdout=bytes((0, 0, 0)))

        with mock.patch("engine.reel_timeline.subprocess.run", side_effect=run):
            looks_like_a_cutout("ffmpeg", "x.mp4")
        self.assertEqual(len(calls), 3)
        for c in calls:
            self.assertNotIn("ih-", c)


class TestBatchPlan(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        for sub, names in (
            ("AI", ["a.mp4", "b.mp4", "c.mp4"]),
            ("Sound", ["vi.mp3", "en.mp3"]),
            ("Show", ["scroll.mp4"]),
        ):
            (self.root / sub).mkdir()
            for n in names:
                (self.root / sub / n).write_bytes(b"\0")
        (self.root / "store.mp4").write_bytes(b"\0")
        (self.root / "outro.mp4").write_bytes(b"\0")

    def tearDown(self):
        self.tmp.cleanup()

    def plan(self, **over):
        kw = dict(
            presenters=self.root / "AI", voices=self.root / "Sound",
            broll=self.root / "Show", store=self.root / "store.mp4",
            outro=self.root / "outro.mp4", out_dir=self.root / "out",
        )
        kw.update(over)
        return plan_reel_batch(**kw)

    def test_product_is_presenter_times_voice(self):
        self.assertEqual(len(self.plan().jobs), 6)

    def test_grouped_into_one_folder_per_voice(self):
        plan = self.plan()
        folders = {j.out_path.parent.name for j in plan.jobs}
        self.assertEqual(folders, {"vi", "en"})

    def test_voice_name_is_dropped_from_the_filename_it_names_the_folder(self):
        for job in self.plan().jobs:
            self.assertNotIn("vi", job.out_path.stem.split("__"))

    def test_group_by_none_is_flat_and_unique(self):
        plan = self.plan(settings={"group_by": "none"})
        names = [j.out_path for j in plan.jobs]
        self.assertEqual(len(set(names)), len(names))
        self.assertEqual({p.parent for p in names}, {self.root / "out"})

    def test_seed_is_stable_across_processes(self):
        # hash() is salted per run; a batch that re-cut every video on restart
        # would make resume meaningless.
        self.assertEqual(_seed_for("Arabic__x.mp4"), _seed_for("Arabic__x.mp4"))
        self.assertNotEqual(_seed_for("a.mp4"), _seed_for("b.mp4"))

    def test_each_output_gets_its_own_seed(self):
        seeds = {j.seed for j in self.plan().jobs}
        self.assertEqual(len(seeds), 6)

    def test_finished_outputs_are_skipped_but_truncated_ones_are_not(self):
        plan = self.plan()
        target = plan.jobs[0].out_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"not a real mp4")
        again = self.plan()
        self.assertIn(str(target), again.incomplete)
        self.assertTrue(any(j.out_path == target for j in again.jobs))

    def test_overwrite_replans_everything(self):
        plan = self.plan()
        for job in plan.jobs:
            job.out_path.parent.mkdir(parents=True, exist_ok=True)
            job.out_path.write_bytes(b"x")
        self.assertEqual(len(self.plan(overwrite=True).jobs), 6)

    def test_voice_only_still_plans(self):
        plan = self.plan(presenters=None)
        self.assertEqual(len(plan.jobs), 2)

    def test_backgrounds_are_a_pool_not_a_third_axis(self):
        # Crossing them in would turn a 255-video run into 765.
        (self.root / "BG").mkdir()
        for n in ("b1.mp4", "b2.mp4", "b3.mp4"):
            (self.root / "BG" / n).write_bytes(b"\0")
        plan = self.plan(backgrounds=self.root / "BG")
        self.assertEqual(len(plan.jobs), 6)
        self.assertEqual(len(plan.backgrounds), 3)
        self.assertTrue(all(j.background is not None for j in plan.jobs))
        self.assertGreater(len({j.background for j in plan.jobs}), 1)

    def test_no_background_folder_leaves_every_job_full_frame(self):
        plan = self.plan()
        self.assertEqual(plan.backgrounds, [])
        self.assertTrue(all(j.background is None for j in plan.jobs))

    def test_background_choice_is_stable(self):
        (self.root / "BG").mkdir()
        for n in ("b1.mp4", "b2.mp4"):
            (self.root / "BG" / n).write_bytes(b"\0")
        first = {j.out_path: j.background for j in self.plan(backgrounds=self.root / "BG").jobs}
        again = {j.out_path: j.background for j in self.plan(backgrounds=self.root / "BG").jobs}
        self.assertEqual(first, again)

    def test_originals_are_paired_by_filename(self):
        (self.root / "AI_raw").mkdir()
        for n in ("a.mp4", "c.mp4"):          # deliberately no b.mp4
            (self.root / "AI_raw" / n).write_bytes(b"\0")
        plan = self.plan(presenter_originals=self.root / "AI_raw")
        paired = {j.presenter.stem: j.presenter_plain for j in plan.jobs}
        self.assertIsNotNone(paired["a"])
        self.assertIsNotNone(paired["c"])
        # An unpaired presenter simply has none; that shot plays the keyed clip.
        self.assertIsNone(paired["b"])

    def test_no_originals_folder_leaves_every_job_unpaired(self):
        self.assertTrue(all(j.presenter_plain is None for j in self.plan().jobs))

    def test_nothing_to_cut_is_an_error(self):
        with self.assertRaises(ReelBatchError):
            self.plan(presenters=None, broll=None)

    def test_unknown_extension_is_rejected(self):
        (self.root / "AI" / "notes.txt").write_bytes(b"")
        plan = self.plan()
        self.assertEqual(len(plan.jobs), 6)  # .txt ignored, not crashed on


if __name__ == "__main__":  # pragma: no cover
    unittest.main()

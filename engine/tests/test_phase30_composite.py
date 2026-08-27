"""Phase H — batch composite generator: settings, filtergraph, batch planning.

These tests never invoke ffmpeg. ``build_composite_command`` is pure, so the
filtergraph is asserted as a string, and ``plan_batch`` only touches the
filesystem through existence checks — both stay fast and run on CI without media.

The end-to-end render is covered separately by scripts/composite_smoke.py, which
synthesizes real media with ffmpeg.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine import composite_batch
from engine.composite_settings import (
    CompositeSettingsError,
    anchor_expression,
    normalize_composite_settings,
    transforms_active,
)
from engine.video_composite import _target_dimensions, build_composite_command


def _touch(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\0")
    return path


def _finished_mp4(path: Path) -> Path:
    """Smallest byte string that reads as a *completed* render: an ftyp box
    followed by a moov box, which is what plan_batch's skip check looks for."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(
        b"\x00\x00\x00\x10ftypisom\x00\x00\x00\x00" b"\x00\x00\x00\x08moov"
    )
    return path


class TestCompositeSettings(unittest.TestCase):
    def test_defaults_are_complete(self):
        s = normalize_composite_settings({})
        for key in (
            "aspect_ratio", "overlay_anchor", "overlay_scale", "overlay_opacity",
            "overlay_margin_x", "overlay_margin_y", "logo_anchor", "logo_scale",
            "voice_gain_db", "bgm_gain_db", "background_gain_db",
            "overlay_key_choke", "overlay_key_feather", "crf", "preset",
        ):
            self.assertIn(key, s, f"missing default: {key}")
        self.assertEqual(s["aspect_ratio"], "9:16")
        # The background's audio is a level now, not a switch, and off by default.
        self.assertEqual(s["background_gain_db"], -60.0)
        self.assertNotIn("mute_background", s)

    def test_rejects_out_of_range(self):
        with self.assertRaises(CompositeSettingsError):
            normalize_composite_settings({"overlay_scale": 3.0})
        with self.assertRaises(CompositeSettingsError):
            normalize_composite_settings({"aspect_ratio": "4:3"})
        with self.assertRaises(CompositeSettingsError):
            normalize_composite_settings({"overlay_anchor": "middle"})
        with self.assertRaises(CompositeSettingsError):
            normalize_composite_settings({"preset": "turbo"})

    def test_resolution_override_requires_both(self):
        with self.assertRaises(CompositeSettingsError):
            normalize_composite_settings({"output_width": 1080})
        s = normalize_composite_settings({"output_width": 1079, "output_height": 1919})
        self.assertEqual((s["output_width"], s["output_height"]), (1080, 1920))

    def test_key_modes(self):
        from engine.composite_settings import resolve_key_colour

        self.assertEqual(normalize_composite_settings({})["overlay_key"], "auto")
        self.assertIsNone(resolve_key_colour("none"))
        self.assertIsNone(resolve_key_colour("auto"))  # decided at render time
        self.assertEqual(resolve_key_colour("black"), "0x000000")
        self.assertEqual(resolve_key_colour("green"), "0x00FF00")
        self.assertEqual(resolve_key_colour("#1A2B3C"), "0x1A2B3C")
        with self.assertRaises(CompositeSettingsError):
            normalize_composite_settings({"overlay_key": "chartreuse"})

    def test_transforms_active(self):
        self.assertFalse(transforms_active(normalize_composite_settings({})))
        self.assertTrue(
            transforms_active(normalize_composite_settings({"transform_hflip": True}))
        )
        self.assertTrue(
            transforms_active(normalize_composite_settings({"transform_speed": 1.05}))
        )


class TestAnchorExpression(unittest.TestCase):
    def test_corners_and_center(self):
        self.assertEqual(
            anchor_expression("top-left", margin_x=0.1, margin_y=0.2),
            "W*0.100000:H*0.200000",
        )
        self.assertEqual(
            anchor_expression("bottom-right", margin_x=0.1, margin_y=0.2),
            "W-w-W*0.100000:H-h-H*0.200000",
        )
        self.assertEqual(
            anchor_expression("center", margin_x=0.1, margin_y=0.1),
            "(W-w)/2:(H-h)/2",
        )
        self.assertEqual(
            anchor_expression("bottom-center", margin_x=0.0, margin_y=0.05),
            "(W-w)/2:H-h-H*0.050000",
        )

    def test_every_allowed_anchor_builds(self):
        from engine.composite_settings import ALLOWED_ANCHORS

        for anchor in ALLOWED_ANCHORS:
            expr = anchor_expression(anchor, margin_x=0.03, margin_y=0.03)
            self.assertEqual(expr.count(":"), 1, f"bad expression for {anchor}: {expr}")


class TestTargetDimensions(unittest.TestCase):
    def test_ratios(self):
        self.assertEqual(_target_dimensions(1920, 1080, "9:16"), (1080, 1920))
        self.assertEqual(_target_dimensions(1080, 1920, "1:1"), (1080, 1080))
        self.assertEqual(_target_dimensions(1080, 1920, "source"), (1080, 1920))

    def test_always_even(self):
        w, h = _target_dimensions(1079, 1921, "source")
        self.assertEqual((w % 2, h % 2), (0, 0))


class TestBuildCommand(unittest.TestCase):
    def _cmd(self, **kwargs):
        defaults = dict(
            background=Path("bg.mp4"),
            voice=Path("vo.m4a"),
            out_path=Path("out.mp4"),
            settings=normalize_composite_settings(kwargs.pop("settings", {})),
            ffmpeg="ffmpeg",
            target_w=1080,
            target_h=1920,
            fps=30.0,
            duration=44.5,
        )
        defaults.update(kwargs)
        return build_composite_command(**defaults)

    def _graph(self, cmd: list[str]) -> str:
        return cmd[cmd.index("-filter_complex") + 1]

    def test_background_and_presenter_loop_but_voice_does_not(self):
        cmd = self._cmd(overlay=Path("ai.webm"), bgm=Path("bgm.mp3"))
        joined = " ".join(cmd)
        # Every looped asset is preceded by -stream_loop -1 ...
        self.assertIn("-stream_loop -1 -i bg.mp4", joined)
        self.assertIn("-stream_loop -1 -i ai.webm", joined)
        self.assertIn("-stream_loop -1 -i bgm.mp3", joined)
        # ... while the voice-over, the master clock, is read exactly once.
        self.assertNotIn("-stream_loop -1 -i vo.m4a", joined)

    def test_duration_comes_from_the_voice_over(self):
        cmd = self._cmd(duration=44.5)
        self.assertEqual(cmd[cmd.index("-t") + 1], "44.500000")

    def test_background_covers_the_frame(self):
        graph = self._graph(self._cmd())
        self.assertIn(
            "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920", graph
        )

    def test_presenter_keeps_alpha_and_is_anchored(self):
        graph = self._graph(
            self._cmd(
                overlay=Path("ai.webm"),
                settings={"overlay_anchor": "bottom-left", "overlay_scale": 0.5},
            )
        )
        self.assertIn("scale=540:-2,format=rgba", graph)
        self.assertIn("overlay=W*0.030000:H-h-H*0.030000:format=auto", graph)

    def test_layer_order_is_background_presenter_logo(self):
        graph = self._graph(
            self._cmd(overlay=Path("ai.webm"), logo=Path("logo.png"))
        )
        self.assertLess(graph.index("[base][ov]"), graph.index("[vov][lg]"))
        self.assertIn("[vlg]", graph)

    def test_logo_is_stilled_not_looped(self):
        joined = " ".join(self._cmd(logo=Path("logo.png")))
        self.assertIn("-loop 1 -i logo.png", joined)

    def test_mix_preserves_dialled_gains(self):
        graph = self._graph(
            self._cmd(
                bgm=Path("bgm.mp3"),
                settings={"voice_gain_db": 0.0, "bgm_gain_db": -18.0},
            )
        )
        self.assertIn("volume=-18.0000dB", graph)
        self.assertIn("amix=inputs=2:duration=first:normalize=0", graph)

    def test_no_bgm_still_produces_an_audio_label(self):
        graph = self._graph(self._cmd())
        self.assertNotIn("amix", graph)
        self.assertIn("[a]", graph)

    def test_bgm_sits_five_times_under_the_voice_by_default(self):
        """The default must leave the music clearly under the voice-over.

        amplitude_ratio = 10 ** (-gain_db / 20), so -14 dB is 5:1. Measured
        end-to-end from equal-amplitude tones: voice -30.1 dB, music -44.6 dB.
        """
        s = normalize_composite_settings({})
        self.assertEqual(s["bgm_gain_db"], -14.0)
        self.assertEqual(s["voice_gain_db"], 0.0)
        ratio = 10 ** (-s["bgm_gain_db"] / 20)
        self.assertAlmostEqual(ratio, 5.0, delta=0.1)

    def test_bgm_gain_reaches_the_filtergraph(self):
        graph = self._graph(self._cmd(bgm=Path("bgm.mp3")))
        self.assertIn("volume=-14.0000dB", graph)   # music
        self.assertIn("volume=0.0000dB", graph)     # voice, untouched

    def test_bgm_fade_lands_before_the_end(self):
        graph = self._graph(
            self._cmd(bgm=Path("bgm.mp3"), duration=40.0,
                      settings={"bgm_fade_out_sec": 2.0})
        )
        self.assertIn("afade=t=out:st=38.000000:d=2.000000", graph)

    def test_tail_padding_extends_the_voice_track(self):
        graph = self._graph(self._cmd(settings={"tail_padding_sec": 3.0}))
        self.assertIn("apad=pad_dur=3.000000", graph)

    def test_transforms_apply_to_video_only(self):
        graph = self._graph(
            self._cmd(settings={"transform_hflip": True, "transform_speed": 1.05})
        )
        self.assertIn("hflip", graph)
        self.assertIn("setpts=PTS/1.050000", graph)
        # The voice-over must not be retimed with the picture.
        self.assertNotIn("atempo", graph)

    def test_alpha_decoder_is_pinned_to_the_presenter_input(self):
        # ffmpeg's native vp9 decoder drops the alpha plane, so a WebM presenter
        # must be decoded by libvpx-vp9 — and the override has to sit in front of
        # the -i it belongs to, not anywhere in the argv.
        cmd = self._cmd(overlay=Path("ai.webm"), overlay_decoder="libvpx-vp9")
        i = cmd.index("ai.webm")
        self.assertEqual(
            cmd[i - 5:i], ["-c:v", "libvpx-vp9", "-stream_loop", "-1", "-i"]
        )
        # ...and must not be mistaken for the output encoder.
        self.assertEqual(cmd[cmd.index("-c:v", i) + 1], "libx264")

    def test_no_decoder_override_when_not_needed(self):
        cmd = self._cmd(overlay=Path("ai.mov"))
        self.assertEqual(cmd.count("-c:v"), 1)  # output encoder only

    def test_colorkey_runs_after_rgba_conversion(self):
        graph = self._graph(
            self._cmd(overlay=Path("ai.mp4"), key_colour="0x000000")
        )
        self.assertIn("format=rgba,colorkey=0x000000:0.0200:0.0100", graph)

    def test_key_is_tight_enough_to_keep_dark_hair_and_clothing(self):
        """The key must not reach the subject's own dark detail.

        colorkey keys when sqrt((r^2+g^2+b^2)/(3*255^2)) < similarity. Measured
        on a real presenter clip the darkest hair is 0.082 and a black top 0.089,
        while clean matte sits under 0.02 - so the threshold has to stay below
        0.08 or it deletes the subject instead of the background.
        """
        import math

        s = normalize_composite_settings({})
        def dist(rgb):
            return math.sqrt(sum(c * c for c in rgb) / (3 * 255 ** 2))

        darkest_hair = dist((29, 15, 16))
        black_top = dist((35, 12, 13))
        self.assertLess(s["overlay_key_similarity"], darkest_hair)
        self.assertLess(s["overlay_key_similarity"], black_top)
        # ...and the ramp must finish below them too, or they end up half-erased.
        ramp_top = s["overlay_key_similarity"] + s["overlay_key_blend"]
        self.assertLess(ramp_top, darkest_hair)

    def test_no_colorkey_when_clip_has_alpha(self):
        graph = self._graph(self._cmd(overlay=Path("ai.webm"), key_colour=None))
        self.assertNotIn("colorkey", graph)

    def test_encoder_quality_flags_match_the_encoder(self):
        from engine.composite_settings import encoder_quality_args

        # x264's -crf/-preset are meaningless (or fatal) to the hardware
        # encoders, so each family gets its own spelling of the same two knobs.
        self.assertEqual(encoder_quality_args("libx264", crf=20, preset="medium"),
                         ["-preset", "medium", "-crf", "20"])
        self.assertEqual(encoder_quality_args("h264_qsv", crf=20, preset="medium"),
                         ["-preset", "medium", "-global_quality", "20"])
        nvenc = encoder_quality_args("h264_nvenc", crf=20, preset="medium")
        self.assertIn("-cq", nvenc)
        self.assertEqual(nvenc[nvenc.index("-preset") + 1], "p4")  # not "medium"
        self.assertNotIn("-crf", nvenc)

    def test_encoder_is_selectable(self):
        cmd = self._cmd(settings={"video_encoder": "h264_qsv"})
        self.assertEqual(cmd[cmd.index("-c:v") + 1], "h264_qsv")
        self.assertIn("-global_quality", cmd)
        self.assertNotIn("-crf", cmd)

    def test_rejects_unknown_encoder(self):
        with self.assertRaises(CompositeSettingsError):
            normalize_composite_settings({"video_encoder": "h264_magic"})

    def test_nostdin_so_parallel_renders_cannot_wedge(self):
        self.assertIn("-nostdin", self._cmd())

    def test_output_is_yuv420p_for_player_compatibility(self):
        graph = self._graph(self._cmd(overlay=Path("ai.webm")))
        self.assertTrue(graph.endswith("[v];[0:v]") or "format=yuv420p[v]" in graph)


class TestPlanBatch(unittest.TestCase):
    def _fixture(self, d: str, *, n_overlays: int = 2, n_voices: int = 3):
        root = Path(d)
        bg = _touch(root / "nen.mp4")
        logo = _touch(root / "logo.png")
        bgm = _touch(root / "nhac.mp3")
        ov_dir = root / "ai"
        for i in range(n_overlays):
            _touch(ov_dir / f"ai_{i + 1:02d}.webm")
        vo_dir = root / "sound"
        for name in ["indo", "malay", "tukish"][:n_voices]:
            _touch(vo_dir / f"{name}_nam.m4a")
        return root, bg, logo, bgm, ov_dir, vo_dir

    def test_backgrounds_cross_into_the_product(self):
        with TemporaryDirectory() as d:
            root, bg, _logo, _bgm, ov_dir, vo_dir = self._fixture(d)
            bg2 = _touch(root / "nen2.mp4")
            plan = composite_batch.plan_batch(
                background=[bg, bg2], overlays=ov_dir, voices=vo_dir,
                out_dir=root / "out", settings={"group_by": "none"},
            )
            self.assertEqual(len(plan.jobs), 12)  # 2 bg x 2 presenters x 3 voices
            self.assertEqual(len(plan.backgrounds), 2)
            # With several backgrounds the name carries which one it came from.
            names = sorted(j.out_path.name for j in plan.jobs)
            self.assertIn("nen__ai_01__indo_nam.mp4", names)
            self.assertIn("nen2__ai_01__indo_nam.mp4", names)

    def test_single_background_stays_out_of_the_name(self):
        with TemporaryDirectory() as d:
            root, bg, _logo, _bgm, ov_dir, vo_dir = self._fixture(d)
            plan = composite_batch.plan_batch(
                background=bg, overlays=ov_dir, voices=vo_dir, out_dir=root / "out",
                settings={"group_by": "none"},
            )
            self.assertIn("ai_01__indo_nam.mp4",
                          [j.out_path.name for j in plan.jobs])

    def test_cartesian_product(self):
        with TemporaryDirectory() as d:
            root, bg, logo, bgm, ov_dir, vo_dir = self._fixture(d)
            plan = composite_batch.plan_batch(
                background=bg, overlays=ov_dir, voices=vo_dir,
                logo=logo, bgm=bgm, out_dir=root / "out",
                settings={"group_by": "none"},
            )
            self.assertEqual(len(plan.jobs), 6)  # 2 presenters x 3 voice-overs
            names = sorted(j.out_path.name for j in plan.jobs)
            self.assertIn("ai_01__indo_nam.mp4", names)
            self.assertIn("ai_02__tukish_nam.mp4", names)

    def test_grouped_by_voice_by_default(self):
        # A flat folder of 400 files is unusable; a batch is handed off per
        # language, so one folder per sound track is the useful default.
        with TemporaryDirectory() as d:
            root, bg, _logo, _bgm, ov_dir, vo_dir = self._fixture(d)
            plan = composite_batch.plan_batch(
                background=bg, overlays=ov_dir, voices=vo_dir, out_dir=root / "out",
            )
            folders = {j.out_path.parent.name for j in plan.jobs}
            self.assertEqual(folders, {"indo_nam", "malay_nam", "tukish_nam"})
            # The folder already names the voice, so the file does not repeat it.
            for j in plan.jobs:
                self.assertNotIn(j.voice.stem, j.out_path.stem)

    def test_group_by_none_stays_flat(self):
        with TemporaryDirectory() as d:
            root, bg, _logo, _bgm, ov_dir, vo_dir = self._fixture(d)
            plan = composite_batch.plan_batch(
                background=bg, overlays=ov_dir, voices=vo_dir, out_dir=root / "out",
                settings={"group_by": "none"},
            )
            self.assertTrue(all(j.out_path.parent.name == "out" for j in plan.jobs))
            self.assertIn("ai_01__indo_nam.mp4", [j.out_path.name for j in plan.jobs])

    def test_group_by_background(self):
        with TemporaryDirectory() as d:
            root, bg, _logo, _bgm, ov_dir, vo_dir = self._fixture(d)
            bg2 = _touch(root / "nen2.mp4")
            plan = composite_batch.plan_batch(
                background=[bg, bg2], overlays=ov_dir, voices=vo_dir,
                out_dir=root / "out", settings={"group_by": "background"},
            )
            self.assertEqual({j.out_path.parent.name for j in plan.jobs}, {"nen", "nen2"})

    def test_names_stay_unique_within_each_group(self):
        with TemporaryDirectory() as d:
            root, bg, _logo, _bgm, ov_dir, vo_dir = self._fixture(d)
            plan = composite_batch.plan_batch(
                background=bg, overlays=ov_dir, voices=vo_dir, out_dir=root / "out",
            )
            paths = [str(j.out_path) for j in plan.jobs]
            self.assertEqual(len(paths), len(set(paths)))

    def test_output_paths_are_unique(self):
        # Bare filenames repeat across folders once grouping is on, which is the
        # point of grouping; the full path is what must never collide.
        with TemporaryDirectory() as d:
            root, bg, _logo, _bgm, ov_dir, vo_dir = self._fixture(d)
            plan = composite_batch.plan_batch(
                background=bg, overlays=ov_dir, voices=vo_dir, out_dir=root / "out",
            )
            paths = [str(j.out_path) for j in plan.jobs]
            self.assertEqual(len(paths), len(set(paths)))

    def test_existing_outputs_are_skipped_unless_overwrite(self):
        with TemporaryDirectory() as d:
            root, bg, _logo, _bgm, ov_dir, vo_dir = self._fixture(d)
            out = root / "out"
            _finished_mp4(out / "ai_01__indo_nam.mp4")

            plan = composite_batch.plan_batch(
                background=bg, overlays=ov_dir, voices=vo_dir, out_dir=out,
                settings={"group_by": "none"},
            )
            self.assertEqual(len(plan.jobs), 5)
            self.assertEqual(len(plan.skipped), 1)

            plan2 = composite_batch.plan_batch(
                background=bg, overlays=ov_dir, voices=vo_dir, out_dir=out,
                overwrite=True, settings={"group_by": "none"},
            )
            self.assertEqual(len(plan2.jobs), 6)
            self.assertEqual(plan2.skipped, [])

    def test_truncated_output_is_re_rendered_not_skipped(self):
        # A batch killed mid-encode leaves 0-byte / truncated .mp4 files. Skipping
        # those on resume would bake the damage in, so only a file carrying a moov
        # atom counts as finished.
        with TemporaryDirectory() as d:
            root, bg, _logo, _bgm, ov_dir, vo_dir = self._fixture(d)
            out = root / "out"
            truncated = _touch(out / "ai_01__indo_nam.mp4")   # 1 byte, no moov
            plan = composite_batch.plan_batch(
                background=bg, overlays=ov_dir, voices=vo_dir, out_dir=out,
                settings={"group_by": "none"},
            )
            self.assertEqual(len(plan.jobs), 6)      # nothing skipped
            self.assertEqual(plan.skipped, [])
            self.assertEqual(plan.incomplete, [str(truncated)])

    def test_batch_without_any_voice_over(self):
        with TemporaryDirectory() as d:
            root, bg, _logo, _bgm, ov_dir, _vo = self._fixture(d)
            plan = composite_batch.plan_batch(
                background=bg, overlays=ov_dir, voices=None, out_dir=root / "out",
            )
            self.assertEqual(len(plan.jobs), 2)   # 2 presenters, no voice axis
            self.assertTrue(all(j.voice is None for j in plan.jobs))
            # Grouping by voice is meaningless without one, so it stays flat.
            self.assertTrue(all(j.out_path.parent.name == "out" for j in plan.jobs))
            self.assertIn("no-voice", plan.jobs[0].label())

    def test_presenter_is_optional(self):
        with TemporaryDirectory() as d:
            root, bg, _logo, _bgm, _ov, vo_dir = self._fixture(d)
            plan = composite_batch.plan_batch(
                background=bg, overlays=None, voices=vo_dir, out_dir=root / "out",
            )
            self.assertEqual(len(plan.jobs), 3)
            self.assertTrue(all(j.overlay is None for j in plan.jobs))

    def test_accepts_mp4_presenter_for_keying(self):
        # An .mp4 cut-out has no alpha but is the common export; it is accepted
        # and rescued by the colour key rather than rejected at the door.
        with TemporaryDirectory() as d:
            root, bg, _logo, _bgm, _ov, vo_dir = self._fixture(d)
            flat = _touch(root / "ai_flat" / "person.mp4")
            plan = composite_batch.plan_batch(
                background=bg, overlays=[flat], voices=vo_dir, out_dir=root / "out",
            )
            self.assertEqual(len(plan.jobs), 3)

    def test_rejects_unsupported_presenter_container(self):
        with TemporaryDirectory() as d:
            root, bg, _logo, _bgm, _ov, vo_dir = self._fixture(d)
            bad = _touch(root / "ai_bad" / "person.gif")
            with self.assertRaises(composite_batch.CompositeBatchError) as ctx:
                composite_batch.plan_batch(
                    background=bg, overlays=[bad], voices=vo_dir, out_dir=root / "out",
                )
            self.assertIn("unsupported extension", str(ctx.exception))

    def test_missing_asset_is_reported_clearly(self):
        with TemporaryDirectory() as d:
            root, _bg, _logo, _bgm, ov_dir, vo_dir = self._fixture(d)
            with self.assertRaises(composite_batch.CompositeBatchError) as ctx:
                composite_batch.plan_batch(
                    background=root / "khong-ton-tai.mp4",
                    overlays=ov_dir, voices=vo_dir, out_dir=root / "out",
                )
            self.assertIn("background video path not found", str(ctx.exception))

    def test_empty_voice_folder_is_an_error(self):
        with TemporaryDirectory() as d:
            root, bg, _logo, _bgm, ov_dir, _vo = self._fixture(d)
            empty = root / "sound_empty"
            empty.mkdir()
            with self.assertRaises(composite_batch.CompositeBatchError):
                composite_batch.plan_batch(
                    background=bg, overlays=ov_dir, voices=empty, out_dir=root / "out",
                )

    def test_combination_cap(self):
        with TemporaryDirectory() as d:
            root, bg, _logo, _bgm, _ov, _vo = self._fixture(d)
            many_ov = root / "many_ai"
            for i in range(60):
                _touch(many_ov / f"a{i:03d}.webm")
            many_vo = root / "many_vo"
            for i in range(40):
                _touch(many_vo / f"v{i:03d}.m4a")
            with self.assertRaises(composite_batch.CompositeBatchError) as ctx:
                composite_batch.plan_batch(
                    background=bg, overlays=many_ov, voices=many_vo,
                    out_dir=root / "out",
                )
            self.assertIn("above the", str(ctx.exception))


class TestFlexibleAssets(unittest.TestCase):
    """Sound, logo and music are all optional, and the background's own audio is
    a level rather than a switch - a batch that keeps the source audio and has no
    voice-over at all is a normal thing to want."""

    def _cmd(self, **kw):
        d = dict(background=Path("bg.mp4"), voice=Path("vo.m4a"),
                 out_path=Path("out.mp4"), ffmpeg="ffmpeg",
                 settings=normalize_composite_settings(kw.pop("settings", {})),
                 target_w=1080, target_h=1920, fps=30.0, duration=20.0)
        d.update(kw)
        return build_composite_command(**d)

    def _graph(self, cmd):
        return cmd[cmd.index("-filter_complex") + 1]

    def test_background_audio_is_off_by_default(self):
        graph = self._graph(self._cmd(background_has_audio=True))
        self.assertNotIn("[abgv]", graph)

    def test_background_audio_mixes_in_when_turned_up(self):
        graph = self._graph(self._cmd(background_has_audio=True,
                                      settings={"background_gain_db": -6.0}))
        self.assertIn("volume=-6.0000dB", graph)
        self.assertIn("amix=inputs=2", graph)

    def test_no_voice_over_still_produces_an_audio_track(self):
        # Several ad platforms reject or silently re-encode a video with no
        # audio stream at all, so silence is generated rather than omitted.
        graph = self._graph(self._cmd(voice=None))
        self.assertIn("anullsrc", graph)
        self.assertNotIn("[avoice]", graph)

    def test_no_voice_over_but_background_audio_kept(self):
        graph = self._graph(self._cmd(voice=None, background_has_audio=True,
                                      settings={"background_gain_db": 0.0}))
        self.assertIn("[abgv]", graph)
        self.assertNotIn("anullsrc", graph)
        self.assertNotIn("amix", graph)   # only one source: no mixing needed

    def test_voice_leads_the_mix_so_duration_first_means_the_voice(self):
        graph = self._graph(self._cmd(background_has_audio=True, bgm=Path("m.mp3"),
                                      settings={"background_gain_db": -20.0}))
        self.assertIn("[avoice][abgv][abgm]amix=inputs=3:duration=first", graph)

    def test_key_edge_is_choked_and_feathered(self):
        # The tight key keeps dark clothing but leaves a dark rim; the rim is
        # removed spatially, on the alpha plane only, so colour is untouched.
        graph = self._graph(self._cmd(overlay=Path("ai.mp4"), key_colour="0x000000"))
        self.assertIn("erosion=threshold0=0:threshold1=0:threshold2=0:threshold3=255",
                      graph)
        self.assertIn("gblur=sigma=1.200:steps=1:planes=8", graph)

    def test_edge_cleanup_can_be_switched_off(self):
        graph = self._graph(self._cmd(
            overlay=Path("ai.mp4"), key_colour="0x000000",
            settings={"overlay_key_choke": 0, "overlay_key_feather": 0}))
        self.assertNotIn("erosion", graph)
        self.assertNotIn("gblur", graph)


class TestStallWatchdog(unittest.TestCase):
    """A wedged render is caught by the output file going quiet, not by a timeout.

    Renders occasionally park with every thread idle at 0% CPU. The cause is not
    pinned down and it is intermittent, so the guard keys off the one reliable
    signature — the output file stops growing — rather than waiting out an
    end-to-end ceiling measured in minutes.
    """

    def test_stall_is_detected_from_a_file_that_stops_growing(self):
        import subprocess as sp

        from engine.video_composite import _run_watched

        with TemporaryDirectory() as d:
            out = Path(d) / "never_written.mp4"
            log = Path(d) / "log.txt"
            # A process that outlives the stall window without ever writing the
            # output file is exactly the shape of a wedged ffmpeg.
            cmd = [sys.executable, "-c", "import time; time.sleep(30)"]
            with log.open("wb") as fh:
                rc, stalled, waited = _run_watched(
                    cmd, fh, timeout=None, out_path=out, stall_after=6.0
                )
            self.assertTrue(stalled)
            self.assertIsNone(rc)
            self.assertLess(waited, 25, "should not have waited for the process to end")

    def test_healthy_process_is_not_killed(self):
        from engine.video_composite import _run_watched

        with TemporaryDirectory() as d:
            out = Path(d) / "done.mp4"
            log = Path(d) / "log.txt"
            cmd = [sys.executable, "-c", "pass"]
            with log.open("wb") as fh:
                rc, stalled, _ = _run_watched(
                    cmd, fh, timeout=None, out_path=out, stall_after=6.0
                )
            self.assertEqual(rc, 0)
            self.assertFalse(stalled)


class TestRunLog(unittest.TestCase):
    """The GUI build has no console, so without a file on disk a failure that
    happened hours ago leaves no trace once the app is closed."""

    def test_log_records_start_end_and_failures(self):
        from engine.ffmpeg_bins import resolve_ffmpeg_executable

        ffmpeg, _ = resolve_ffmpeg_executable()
        if not ffmpeg:
            self.skipTest("ffmpeg unavailable")
        with TemporaryDirectory() as d:
            root, bg, _logo, _bgm, ov_dir, vo_dir = TestPlanBatch()._fixture(d)
            out = Path(d) / "out"
            plan = composite_batch.plan_batch(
                background=bg, overlays=ov_dir, voices=vo_dir, out_dir=out,
            )
            # The fixture assets are touch-files, not media, so every render
            # fails at the probe. What is under test is that it reaches the log.
            res = composite_batch.run_batch(
                plan, max_workers=1, retries=0, timeout_per_video=30
            )
            log = out / composite_batch.RUN_LOG_NAME
            self.assertTrue(log.is_file(), "no run log written")
            body = log.read_text(encoding="utf-8")
            self.assertIn("run start", body)
            self.assertIn("run end", body)
            self.assertIn("FAIL", body)
            self.assertEqual(len(res["rendered"]), 0)
            self.assertEqual(len(res["failed"]), len(plan.jobs))


class TestWorkerResolution(unittest.TestCase):
    def test_explicit_value_is_capped(self):
        self.assertEqual(composite_batch.resolve_max_workers(99),
                         composite_batch.MAX_MAX_WORKERS)

    def test_default_is_at_least_one(self):
        self.assertGreaterEqual(composite_batch.resolve_max_workers(None), 1)

    def test_rejects_zero(self):
        with self.assertRaises(composite_batch.CompositeBatchError):
            composite_batch.resolve_max_workers(0)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()

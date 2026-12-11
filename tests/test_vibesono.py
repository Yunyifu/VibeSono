"""VibeSono tests: python3 -m unittest discover -s tests  (from the repository root)."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

SKILL = Path(__file__).resolve().parent.parent / "skills" / "vibesono"
sys.path.insert(0, str(SKILL))

import vibesono as vs  # noqa: E402
from vibesono import dsp, loudness, mix, score, sfx, styles, theory  # noqa: E402
from vibesono.timing import Timing  # noqa: E402


def sine(freq, sec, amp_db=-20.0):
    t = np.arange(int(sec * vs.SR)) / vs.SR
    x = (10 ** (amp_db / 20) * np.sin(2 * np.pi * freq * t)).astype(np.float32)
    return np.vstack([x, x])


class Loudness(unittest.TestCase):
    def test_reference_sine(self):
        # BS.1770: a 997 Hz sine at -20 dBFS peak in both channels reads -20.0 LUFS (±0.1)
        self.assertAlmostEqual(loudness.integrated(sine(997, 10)), -20.0, delta=0.1)

    def test_gating_ignores_silence(self):
        x = np.concatenate([sine(997, 5), np.zeros((2, 5 * vs.SR), np.float32)], axis=1)
        self.assertAlmostEqual(loudness.integrated(x), -20.0, delta=0.15)

    def test_lra_steps(self):
        x = np.concatenate([sine(997, 20, -20), sine(997, 20, -30)], axis=1)
        self.assertAlmostEqual(loudness.loudness_range(x), 10.0, delta=0.6)

    def test_true_peak_catches_intersample(self):
        n = np.arange(4800)
        x = np.sin(np.pi / 2 * n + np.pi / 4).astype(np.float32)  # fs/4 sine sampled at ±0.707
        self.assertGreater(loudness.true_peak_db(np.vstack([x, x])) - loudness.sample_peak_db(x), 2.5)

    def test_master_hits_targets(self):
        rng = np.random.default_rng(0)
        x = (rng.standard_normal((2, 10 * vs.SR)) * 0.05).astype(np.float32)
        x[:, 24000:24100] = 0.95
        y, m = loudness.master(x, -16.0, -1.0)
        self.assertAlmostEqual(m["integrated_lufs"], -16.0, delta=0.15)
        self.assertLessEqual(m["true_peak_dbtp"], -0.95)

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg not installed")
    def test_matches_ffmpeg_ebur128(self):
        rng = np.random.default_rng(3)
        x = dsp.lowpass(rng.standard_normal((2, 8 * vs.SR)) * 0.1, 3000) + sine(220, 8, -24)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.wav"
            vs.write_wav(p, x, bits=32)
            r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(p), "-af", "ebur128", "-f", "null", "-"],
                               capture_output=True, text=True)
        tail = r.stderr[r.stderr.rindex("Summary"):]
        ff = float(tail.split("I:")[1].split("LUFS")[0])
        self.assertAlmostEqual(loudness.integrated(x), ff, delta=0.2)


class DSP(unittest.TestCase):
    def test_limiter_never_exceeds_ceiling(self):
        rng = np.random.default_rng(1)
        x = rng.standard_normal((2, vs.SR)).astype(np.float32)
        y = dsp.limit(x, -3.0)
        self.assertLessEqual(float(np.max(np.abs(y))), 10 ** (-3 / 20) + 1e-6)

    def test_saw_is_bandlimited_and_bounded(self):
        s = dsp.saw(440, 0.5)
        self.assertLess(float(np.max(np.abs(s))), 1.2)
        spec = np.abs(np.fft.rfft(s * np.hanning(len(s))))
        f = np.fft.rfftfreq(len(s), 1 / vs.SR)
        self.assertLess(spec[f > 22000].max() / spec.max(), 0.01)

    def test_wav_roundtrip(self):
        x = sine(440, 0.2, -6)
        for bits in (16, 24, 32):
            with tempfile.TemporaryDirectory() as d:
                p = vs.write_wav(Path(d) / "t.wav", x, bits=bits)
                y, sr = vs.read_wav(p)
            self.assertEqual(sr, vs.SR)
            self.assertLess(float(np.max(np.abs(y - x))), 2e-4 if bits == 16 else 1e-6)


class Theory(unittest.TestCase):
    def test_notes_and_chords(self):
        self.assertEqual(theory.note("C4"), 60)
        self.assertEqual(theory.note("F#3"), 54)
        self.assertEqual(theory.chord("Fmaj7").pcs, sorted({5, 9, 0, 4}))
        k = theory.key("D major")
        self.assertEqual(theory.chord("vi7", k).pcs, sorted({11, 2, 6, 9}))   # Bm7
        self.assertEqual(theory.chord("bVII", k).root, 0)                      # C
        self.assertEqual(theory.chord("VI", theory.key("A minor")).root, 5)    # F in A minor
        self.assertEqual(theory.chord("C/E").bass_pc, 4)

    def test_progression_splits_bars(self):
        bars = theory.progression("I vi IV,V .", theory.key("C"))
        self.assertEqual(len(bars), 4)
        self.assertEqual([o for o, _ in bars[2]], [0.0, 2.0])
        self.assertIs(bars[3], bars[2])

    def test_voice_leading_is_smooth(self):
        k = theory.key("C")
        a = theory.voice(theory.chord("I", k))
        b = theory.voice(theory.chord("IV", k), a)
        self.assertLessEqual(sum(min(abs(n - p) for p in a) for n in b), 6)


class Timing_(unittest.TestCase):
    VOICE = {"duration": 6.0, "segments": [
        {"id": "s01", "start": 0.0, "end": 2.6, "words": [
            {"text": "你好", "start": 0.10, "end": 0.50}, {"text": "世界", "start": 0.55, "end": 1.00}]},
        {"id": "s02", "start": 2.6, "end": 6.0, "words": [
            {"text": "这", "start": 3.00, "end": 3.20}, {"text": "才是", "start": 3.21, "end": 3.60},
            {"text": "重点", "start": 3.62, "end": 4.10}]}]}

    def test_references(self):
        t = Timing(voice=self.VOICE, fps=30, markers={"hook": "s02:重点", "x": {"marker": "hook", "offset": 1}})
        self.assertAlmostEqual(t.resolve("s02:重点"), round(3.62 * 30) / 30)
        self.assertAlmostEqual(t.resolve("s01.end"), 2.6)
        self.assertAlmostEqual(t.resolve("f:45"), 1.5)
        self.assertAlmostEqual(t.resolve("x"), round(4.62 * 30) / 30)
        self.assertAlmostEqual(t.resolve("end"), 6.0)
        self.assertEqual(len(t.speech()), 2)


class Score(unittest.TestCase):
    def spec(self):
        return {"duration": 20, "fps": 30, "seed": 3, "markers": {"hit": 9.37},
                "sections": [{"style": "warm", "to": "hit", "end": ["riser", "cut"]},
                             {"style": "uplift", "to": 18.0, "start": "hit", "end": "final"}],
                "hits": [{"at": "hit", "sfx": "impact_soft"}]}

    def test_section_lands_on_downbeat(self):
        p = score.plan(self.spec())
        s = p.sections[0]
        self.assertTrue(s.fitted)
        self.assertAlmostEqual(s.beats % s.bpb, 0.0, places=6)
        lo, hi = s.style.bpm_range
        self.assertTrue(lo <= s.bpm <= hi)
        self.assertAlmostEqual(p.sections[1].t0, round(9.37 * 30) / 30)

    def test_short_section_falls_back_to_a_finer_line(self):
        p = score.plan({"duration": 8, "sections": [{"style": "warm", "to": 3.6}, {"style": "warm"}]})
        s = p.sections[0]
        lo, hi = s.style.bpm_range
        self.assertIn(s.land, ("half", "beat"))
        self.assertTrue(lo <= s.bpm <= hi, s.bpm)
        self.assertFalse(p.warnings)

    def test_render_is_deterministic_and_synced(self):
        p1, p2 = score.plan(self.spec()), score.plan(self.spec())
        a, _, rep = score.render(p1, log=lambda *x: None)
        b, _, _ = score.render(p2, log=lambda *x: None)
        self.assertTrue(np.array_equal(a, b))
        self.assertAlmostEqual(rep["loudness"]["integrated_lufs"], -16.0, delta=0.3)
        from vibesono.analyze import sync_check
        chk = sync_check(a, {"hit": p1.markers["hit"]})[0]
        self.assertTrue(chk["ok"], chk)

    def test_every_style_renders(self):
        for name in styles.STYLES:
            if name == "rest":
                continue
            p = score.plan({"duration": 6, "sections": [{"style": name, "energy": 1.0}]})
            a, _, _ = score.render(p, log=lambda *x: None)
            self.assertTrue(np.isfinite(a).all(), name)
            self.assertGreater(float(np.max(np.abs(a))), 0.1, name)


class SFX(unittest.TestCase):
    def test_all_effects_render_at_common_level(self):
        for name in sfx.REGISTRY:
            a = sfx.make(name)
            self.assertEqual(a.shape[0], 2, name)
            self.assertTrue(np.isfinite(a).all(), name)
            self.assertLessEqual(float(np.max(np.abs(a))), 10 ** (-1 / 20) + 1e-4, name)
            m = float(np.max(loudness.momentary(a)))
            self.assertLessEqual(m, sfx.TARGET_MOMENTARY + 0.2, name)

    def test_variants_differ(self):
        self.assertFalse(np.array_equal(sfx.variant("pop", 0), sfx.variant("pop", 1)))

    def test_riser_syncs_at_its_top(self):
        a = sfx.make("riser")
        off = sfx.anchor_offset("riser", a)
        self.assertGreater(off, 1.5)


DEMO_PACK = '''
PACK = {"version": "0.0.1"}
import numpy as np
from .. import sfx, styles


@sfx.register("ui", pack="demo_pack")
def demo_beep(seed=0, length=1.0):
    """Test beep."""
    return np.sin(2 * np.pi * 1000 * np.arange(4800) / 48000)


styles.add(styles.Style("demo_style", "Test style.", "light", 100, (90, 110), "C major", "I", {}, styles.rest,
                        pack="demo_pack"))
'''


class Packs(unittest.TestCase):
    def test_core_alone_has_the_documented_counts(self):
        core_styles = [n for n, s in styles.STYLES.items() if s.pack == "core"]
        core_sfx = [n for n, e in sfx.REGISTRY.items() if e.pack == "core"]
        self.assertEqual(len(core_styles), 8)    # README, SKILL.md and references say 8 and 58
        self.assertEqual(len(core_sfx), 58)
        self.assertFalse(vs.packs.FAILED)

    def test_pack_is_discovered_and_cannot_override(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "demo_pack").mkdir()
            (Path(d) / "demo_pack" / "__init__.py").write_text(DEMO_PACK)
            vs.__path__.append(d)
            try:
                self.assertIn("demo_pack", vs.packs.load())
                self.assertEqual(sfx.REGISTRY["demo_beep"].pack, "demo_pack")
                self.assertEqual(sfx.make("demo_beep").shape[0], 2)
                self.assertEqual(styles.get("demo_style").pack, "demo_pack")
                with self.assertRaises(ValueError):
                    sfx.register("ui", name="pop")(lambda seed=0, length=1.0: None)
                with self.assertRaises(ValueError):
                    styles.add(styles.get("warm"))
            finally:
                vs.__path__.remove(d)
                sfx.REGISTRY.pop("demo_beep", None)
                styles.STYLES.pop("demo_style", None)
                vs.packs.LOADED.pop("demo_pack", None)
                sys.modules.pop("vibesono.demo_pack", None)


class Mix(unittest.TestCase):
    def test_duck_curve_leads_speech(self):
        g = mix.duck_curve(3 * vs.SR, [(1.0, 2.0)], 8.0)
        at = lambda t: 20 * np.log10(g[int(t * vs.SR)])  # noqa: E731
        self.assertAlmostEqual(at(0.5), 0.0, delta=0.05)
        self.assertLess(at(1.0), -7.5)   # already down when the first word starts
        self.assertGreater(at(2.9), -0.5)

    def test_mix_report(self):
        rng = np.random.default_rng(2)
        t = np.arange(8 * vs.SR) / vs.SR
        gate = ((t % 2) < 1.2).astype(np.float32)
        voice = (dsp.bandpass(rng.standard_normal(len(t)), 200, 3000) * 0.2 * gate).astype(np.float32)
        music = sine(330, 8, -12)
        out, rep = mix.mix(voice=voice, music=music, log=lambda *x: None)
        self.assertTrue(rep["checks"]["loudness"] and rep["checks"]["true_peak"], rep)
        self.assertLess(rep["bed_under_voice_lu"], -9.0)

    def test_rider_narrows_loudness_range(self):
        x = np.concatenate([sine(440, 15, -14), sine(440, 15, -26)], axis=1)
        before = loudness.loudness_range(x)
        after = loudness.loudness_range(mix.ride(x, 0.6))
        self.assertLess(after, before * 0.7)


class CLI(unittest.TestCase):
    def test_plan_and_score_commands(self):
        launcher = SKILL / "scripts" / "vibesono.py"
        with tempfile.TemporaryDirectory() as d:
            spec = Path(d) / "s.json"
            spec.write_text(json.dumps({"duration": 5, "sections": [{"style": "lofi"}]}))
            r = subprocess.run([sys.executable, str(launcher), "plan", str(spec)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = subprocess.run([sys.executable, str(launcher), "score", str(spec), "-o", str(Path(d) / "o.wav"), "-q"],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue((Path(d) / "o.wav").exists())


if __name__ == "__main__":
    unittest.main()

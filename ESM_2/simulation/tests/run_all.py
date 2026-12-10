"""Unit tests (standard-library unittest) plus the Section 3.20 verification.

Run from the ``simulation`` folder:   python tests/run_all.py
(add ``--quick`` to skip the verification suite of fruitcrate.verify).
"""
from __future__ import annotations

import math
import shutil
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from fruitcrate import actuator as act                      # noqa: E402
from fruitcrate.controllers import (FruitObserver, Supervisor,  # noqa: E402
                                    optimize_schedule, tune_passive)
from fruitcrate.metrics import (bri, dominates, energy_grid,  # noqa: E402
                                exceedance_curve, percent_improvement,
                                rising_edges, running_rms, wk_analog_gain)
from fruitcrate.params import (DEFAULT_SCHEDULE, G, DamperParams,  # noqa: E402
                               RoadParams, demo_config, fragility_classes)
from fruitcrate.road import synthesize_road                 # noqa: E402
from fruitcrate.simulate import build_road, run              # noqa: E402
from fruitcrate.verify import ISO_WK_TABLE                   # noqa: E402

TMP = ROOT / "results" / "_test_tmp"


class TestParams(unittest.TestCase):
    def test_run_name(self) -> None:
        self.assertEqual(demo_config("E").run_name(), "S2_E_D_20_050_FR_P_LF_s0007")

    def test_fragility_classes(self) -> None:
        self.assertEqual(len(list(fragility_classes())), 18)

    def test_derived_values(self) -> None:
        c = demo_config()
        self.assertAlmostEqual(c.platform.mp, 87.5)
        self.assertAlmostEqual(c.platform.ks, (2 * math.pi * 2.5) ** 2 * 87.5)   # fs selected in Stage 1 (Round 2)
        self.assertAlmostEqual(c.fruit.gap, 6e-3)
        self.assertAlmostEqual(c.fruit.cc, 2 * 0.15 * math.sqrt(6e3 * 0.3))
        liner = c.updated(fruit={"packing": "liner", "fill": "full"}).fruit
        self.assertAlmostEqual(liner.gap, 0.75e-3)
        self.assertAlmostEqual(liner.kc, 4.2e3)
        none = c.updated(fruit={"packing": "none"}).fruit
        self.assertAlmostEqual(none.gap, 8e-3)
        self.assertAlmostEqual(none.kc, 9e3)
        self.assertEqual(c.t_total, 2.0 + 120.0 / (20 / 3.6))

    def test_param_hash(self) -> None:
        a = demo_config("A")
        self.assertEqual(a.param_hash(), demo_config("E").updated(seed=3).param_hash())
        self.assertNotEqual(a.param_hash(), a.updated(vehicle={"kv": 61e3}).param_hash())
        self.assertIn("ks:", a.to_yaml())


class TestActuator(unittest.TestCase):
    def test_current_map_roundtrip(self) -> None:
        d = DamperParams()
        c = np.linspace(d.cmin, d.cmax, 50)
        self.assertTrue(np.allclose(act.c_from_current(act.current_from_c(c, d), d), c))
        self.assertAlmostEqual(act.c_from_current(0.0, d), d.cmin)
        self.assertAlmostEqual(act.c_from_current(d.imax, d), d.cmax)
        self.assertAlmostEqual(act.current_from_c(5000.0, d), d.imax)   # clipped
        self.assertAlmostEqual(act.pwm_duty(2.0, d), 2.0 * 4.0 / 12.6)
        self.assertAlmostEqual(act.control_power(2.0, d), 12.6 * (8.0 / 12.6) * 2.0)

    def test_delay_and_lag(self) -> None:
        d = DamperParams()
        a = act.SemiActiveActuator(d, 0.002, c_init=d.cmin)
        tgt, c0, t0, inv_tau = a.begin_tick(0.0, d.cmax)      # applied = previous (cmin)
        self.assertAlmostEqual(tgt, d.cmin)
        a.end_tick(0.002)
        tgt, c0, _, _ = a.begin_tick(0.002, d.cmin)           # applied = cmax now
        self.assertAlmostEqual(tgt, d.cmax)
        self.assertAlmostEqual(a.value(0.002 + d.tau_a),
                               d.cmax + (d.cmin - d.cmax) * math.exp(-1.0))

    def test_pwm_lost(self) -> None:
        d = DamperParams()
        a = act.SemiActiveActuator(d, 0.002, pwm_lost=True)
        for k in range(5):
            tgt, *_ = a.begin_tick(0.002 * k, d.cmax)
            a.end_tick(0.002 * (k + 1))
        self.assertAlmostEqual(tgt, d.cmin)
        self.assertAlmostEqual(a.c_now, d.cmin)


class TestRoad(unittest.TestCase):
    def test_reproducible_and_exact(self) -> None:
        rp = demo_config().road
        r1 = synthesize_road(rp, 7, 140.0)
        r2 = synthesize_road(rp, 7, 140.0)
        r3 = synthesize_road(rp, 8, 140.0)
        self.assertTrue(np.array_equal(r1.z, r2.z))
        self.assertFalse(np.allclose(r1.z, r3.z))
        x = np.linspace(0.0, 130.0, 777)
        direct = r1.zr_direct(x)
        grid = np.interp(x, r1.x, r1.z_random)
        idx = (x / r1.dx).astype(int)
        nodes = r1.x[idx]
        self.assertLess(np.max(np.abs(r1.zr_direct(nodes) - r1.z_random[idx])), 1e-10)
        self.assertLess(np.max(np.abs(direct - grid)), 2e-3 * np.max(np.abs(direct)))
        self.assertLessEqual(r1.dn, 0.005)

    def test_events(self) -> None:
        cfg = demo_config()
        r = build_road(cfg)
        kinds = {e.kind: e for e in r.events}
        self.assertAlmostEqual(kinds["pothole"].x_start, 40.0)
        self.assertAlmostEqual(kinds["hump"].x_start, 80.0)
        x = np.array([40.25, 81.0])
        dz = r.zr_at_x(x) - np.interp(x, r.x, r.z_random)
        self.assertAlmostEqual(dz[0], -0.070, places=4)
        self.assertAlmostEqual(dz[1], 0.060, places=4)
        self.assertAlmostEqual(kinds["hump"].t_window_end, (82.0) / (20 / 3.6) + 1.5)

    def test_band_limit_option(self) -> None:
        r = synthesize_road(RoadParams(n_max=2.83), 1, 50.0)
        self.assertLessEqual(r.n.max(), 2.83)


class TestMetrics(unittest.TestCase):
    def test_wk_table(self) -> None:
        f = np.array(sorted(ISO_WK_TABLE))
        ref = np.array([ISO_WK_TABLE[x] for x in f])
        self.assertLess(np.max(np.abs(wk_analog_gain(f) / ref - 1)), 0.01)

    def test_helpers(self) -> None:
        self.assertAlmostEqual(percent_improvement(0.8, 1.0), 20.0)
        self.assertEqual(rising_edges(np.array([0, 1, 1, 0, 1, 0], bool)), 2)
        rr = running_rms(np.ones(10), 3)
        self.assertTrue(np.allclose(rr, 1.0))

    def test_bri_always_defined(self) -> None:
        e0 = 0.5 * 0.30 * 0.01 ** 2
        self.assertEqual(bri(0.0, 0.0, e0), 1.0)            # impact-free run
        self.assertTrue(math.isfinite(bri(1e-3, 0.0, e0)))   # Case A without impacts
        self.assertAlmostEqual(bri(1e-3, 2e-3, e0), (1e-3 + e0) / (2e-3 + e0))
        grid = energy_grid(e0)
        self.assertAlmostEqual(grid[0], e0)
        self.assertAlmostEqual(grid[-1], 2.0)
        n = exceedance_curve(np.array([1e-4, 1e-3, 1e-3, 0.5]), np.array([1e-4, 1e-3, 1.0]))
        self.assertEqual(list(n), [3, 1, 0])
        self.assertTrue(dominates(np.array([1, 0, 0]), np.array([3, 1, 0])))
        self.assertFalse(dominates(np.array([4, 0, 0]), np.array([3, 1, 0])))
        f = demo_config().fruit
        self.assertAlmostEqual(f.eth, 0.5 * f.mf * G * 0.5)  # FR: factor 0.5 x mf g h0


class TestControllers(unittest.TestCase):
    def test_guard_prediction(self) -> None:
        f = demo_config().fruit
        obs = FruitObserver(f.mf, f.kc, f.cc, f.gap, f.kimp, 1e-3)
        closes, v = obs.predict_closure(-150.0, 0.020)
        self.assertTrue(closes)
        self.assertGreater(abs(v), 0.03)
        self.assertFalse(obs.predict_closure(-5.0, 0.020)[0])

    def test_unilateral_observer_predicts_landing(self) -> None:
        f = demo_config().fruit
        obs = FruitObserver(f.mf, f.kc, f.cc, f.gap, f.kimp, 1e-3, unilateral=True)
        obs.d, obs.dd = obs.dst + 0.002, -0.30          # airborne, falling toward the packing
        closes, v = obs.predict_closure(0.0, 0.020)
        self.assertTrue(closes)
        self.assertLess(v, -0.30)
        obs.d, obs.dd = 0.0, 0.0                         # resting on the packing, no excitation
        self.assertFalse(obs.predict_closure(0.0, 0.020)[0])

    def test_skyhook_off_state_floor(self) -> None:
        from fruitcrate.controllers import SkyhookController
        for alpha in (0.0, 0.5):
            cfg = demo_config("C").updated(controller={"sky_floor": alpha})
            c = SkyhookController(cfg, cfg.platform.mp, 0.5, 2 * G, 0.04)
            c.est.vp, c.est.vrel = 0.1, -0.1             # opposite signs -> off state
            off = c.law(0.0, None)
            self.assertAlmostEqual(off, max(cfg.damper.cmin, alpha * c.c_on_fixed))
            c.est.vp, c.est.vrel = 0.1, 0.1              # same sign -> on state
            self.assertAlmostEqual(c.law(0.0, None), c.c_on_fixed)

    def test_reported_class(self) -> None:
        from fruitcrate import campaign as CMP
        from fruitcrate.controllers import case_zeta
        st = {"schedule": {"FR/partial/loose": 0.3, "MG/partial/loose": 0.6},
              "guard_classes": {"FR/partial/loose": 2.0, "MG/partial/loose": 0.0}, "fs": 4.0}
        ok = CMP.make_cfg(dict(case="E", seed=1, ripeness="FR", fill="partial"), st)
        mis = CMP.make_cfg(dict(case="Ex", seed=1, ripeness="FR", fill="partial"), st)
        self.assertEqual(case_zeta(ok), 0.3)
        self.assertTrue(ok.controller.guard)
        self.assertEqual(ok.controller.guard_vth_scale, 2.0)
        self.assertEqual(mis.fruit.ripeness, "FR")                 # plant keeps the true class
        self.assertEqual(mis.controller.phi_reported, ("MG", "partial", "loose"))
        self.assertEqual(case_zeta(mis), 0.6)
        self.assertFalse(mis.controller.guard)

    def test_rate_limit(self) -> None:
        cfg = demo_config("C").updated(damper={"rate_limit": 1.0e5})
        sup = Supervisor(cfg, 0.002, 2 * 9.80665, 0.04)
        self.assertAlmostEqual(sup.finalize(200.0), 200.0)
        self.assertAlmostEqual(sup.finalize(3000.0), 400.0)      # 1e5 * 2 ms = 200 per tick

    def test_schedule_table(self) -> None:
        self.assertEqual(DEFAULT_SCHEDULE[("FR", "partial")], DEFAULT_SCHEDULE[("FR", "partial", "loose")])
        self.assertEqual(len(DEFAULT_SCHEDULE), 24)        # 18 fragility classes + 6 fallbacks
        self.assertTrue(all(0.1 <= z <= 1.2 for z in DEFAULT_SCHEDULE.values()))


class TestSimulation(unittest.TestCase):
    """Short closed-loop runs (each a few seconds of wall-clock time)."""

    def test_soft_guard_holds_cmin(self) -> None:
        cfg = demo_config("E").updated(road={"road_class": "E", "speed_kmh": 40.0, "run_length": 60.0},
                                       controller={"guard": True, "guard_action": "soft", "class_schedules": False})
        ts = run(cfg).timeseries
        g = ts["guard_active"].to_numpy() & ~ts["shock_mode"].to_numpy()
        self.assertGreater(int(g.sum()), 0)
        self.assertTrue(np.all(ts["cs_cmd"].to_numpy()[g] <= cfg.damper.cmin + 1e-9))

    def test_pwm_lost_run(self) -> None:
        r = run(demo_config("E").updated(pwm_lost=True, road={"run_length": 20.0}))
        cs = r.timeseries["cs"].to_numpy()
        self.assertTrue(np.allclose(cs, 200.0))
        self.assertEqual(r.metrics["control_energy"], 0.0)

    def test_sensor_fault_mid_range(self) -> None:
        r = run(demo_config("D").updated(road={"run_length": 20.0},
                                         sensors={"fault_travel_stuck_at": 3.0}))
        ts = r.timeseries
        self.assertTrue(r.metrics["fault_latched"])
        t_fault = ts["t"][ts["fault_mode"]].iloc[0]
        self.assertGreater(t_fault, 3.05)
        self.assertLess(t_fault, 3.06)
        late = ts["t"] > t_fault + 0.3        # > 30 actuator time constants
        self.assertTrue(np.allclose(ts["cs"][late], 1600.0, atol=1e-6))

    def test_rls_converges_from_biased_loadcell(self) -> None:
        for bias in (0.2, -0.2):
            r = run(demo_config("D").updated(road={"run_length": 60.0},
                                             sensors={"loadcell_bias": bias}))
            mp, m0, mf = r.metadata["mp_true"], r.metadata["loadcell_mp"], r.metrics["mp_hat_final"]
            self.assertLess(abs(mf - mp) / mp, 0.05, f"bias {bias}: final {mf:.2f} kg")
            self.assertLess(abs(mf - mp), abs(m0 - mp) / 3.0)

    def test_tire_liftoff_monitor(self) -> None:
        # (a) a deep pothole on an otherwise flat road must give >= 1 lift-off episode
        cfg = demo_config("B").updated(road={"run_length": 40.0, "pothole_frac": 0.5,
                                             "pothole_depth": 0.10, "hump_height": 0.0})
        road = build_road(cfg)
        road.z = road.z - road.z_random
        road.z_random = np.zeros_like(road.z_random)
        r = run(cfg, road=road)
        self.assertGreaterEqual(r.metrics["tire_liftoff_count"], 1)
        self.assertGreater(r.metrics["tire_liftoff_time_s"], 0.0)
        ts = r.timeseries
        v, p, f = cfg.vehicle, cfg.platform, cfg.fruit
        w0 = (v.mt + v.mv + p.mp + f.mf) * G
        flag = v.kt * (ts["zt"].to_numpy() - ts["zr"].to_numpy()) > w0  # total tyre force < 0
        self.assertTrue(np.array_equal(ts["tire_liftoff"].to_numpy(), flag))
        pot = next(e for e in road.events if e.kind == "pothole")
        t_lift = ts["t"].to_numpy()[flag]
        self.assertTrue(np.all((t_lift >= pot.t_start) & (t_lift <= pot.t_window_end)))
        # (b) a smooth road (ISO Class A, no events) must give none
        smooth = run(demo_config("B").updated(road={"run_length": 40.0, "road_class": "A",
                                                    "events": False}))
        self.assertEqual(smooth.metrics["tire_liftoff_count"], 0)
        self.assertEqual(smooth.metrics["tire_liftoff_time_s"], 0.0)

    def test_parquet_roundtrip(self) -> None:
        r = run(demo_config("B").updated(road={"run_length": 20.0}))
        try:
            paths = r.save(TMP)
            back = pd.read_parquet(paths["timeseries"])
            self.assertEqual(len(back), len(r.timeseries))
            self.assertTrue(np.allclose(back["ap"], r.timeseries["ap"]))
            self.assertIn(r.name, paths["meta"].name)
        finally:
            shutil.rmtree(TMP, ignore_errors=True)

    def test_tune_passive_tiny(self) -> None:
        base = demo_config("B").updated(road={"run_length": 20.0})
        best, table = tune_passive(base, zetas=(0.2, 0.6))
        self.assertIn(best, (0.2, 0.6))
        self.assertEqual(len(table), 2)

    def test_optimize_schedule_tiny(self) -> None:
        base = demo_config("E").updated(road={"run_length": 30.0})
        sched, rows = optimize_schedule(base, classes=[("FR", "full", "liner")],
                                        zeta_grid=(0.5, 1.0), train_seeds=(7,))
        self.assertIn(sched[("FR", "full", "liner")], (0.5, 1.0))
        self.assertEqual(len(rows), 2)
        self.assertEqual(sum(1 for r in rows if r.get("selected")), 1)


def main() -> int:
    quick = "--quick" in sys.argv
    argv = [a for a in sys.argv if a != "--quick"]
    prog = unittest.main(argv=argv, exit=False, verbosity=2)
    ok = prog.result.wasSuccessful()
    if not quick:
        from fruitcrate.verify import main as verify_main
        print("\n" + "=" * 72)
        ok = (verify_main() == 0) and ok
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())

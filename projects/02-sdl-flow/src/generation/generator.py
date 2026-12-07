"""SDL Flow synthetic dataset generator (raw tables and ground truth).

Dimensions and demand are drawn here on named SeedFactory streams. The fact tables (production
events, downtime, maintenance) are the event log of the SimPy plant engine in
src/simulation/plant.py run with the baseline process parameters and the injected anomalies, so
quantities, queues, blocking and starvation are consistent by construction. The causal chain
(run hours since preventive maintenance -> wear -> cycle time, failures, scrap) is applied inside
the engine before any noise. Ground truth (hidden machine traits, structural bottleneck and
injected anomalies) goes to separate tables and never to model features.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from sdl.synthetic_core import (
    DatasetGenerator,
    GenerationContext,
    GenerationResult,
    SeedFactory,
    build_calendar,
    seasonal_index,
)
from sdl.synthetic_core.config import deep_merge

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]


def _load_plant():
    name = "sdl_flow_plant"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, PROJECT / "src/simulation/plant.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def build_plant_layout(raw: dict) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Lines, work centers (stations) and machines from config.plant. Ids are sequential."""
    plant = raw["plant"]
    types = plant["station_types"]
    lines, wcs, machines = [], [], []
    wc_id = m_id = 0
    for line in plant["lines"]:
        lines.append({"line_id": line["line_id"], "line_name": line["name"]})
        for pos, (stype, n) in enumerate(zip(types, line["machines_per_station"], strict=True), 1):
            wc_id += 1
            wcs.append(
                {
                    "work_center_id": wc_id,
                    "line_id": line["line_id"],
                    "station_type": stype,
                    "flow_position": pos,
                    "operators_per_shift": n,
                    "buffer_capacity_jobs": int(raw["process"]["buffer_jobs"]),
                }
            )
            for k in range(1, n + 1):
                m_id += 1
                machines.append(
                    {
                        "machine_id": m_id,
                        "work_center_id": wc_id,
                        "machine_name": f"L{line['line_id']}-{stype[:3]}-{k}",
                    }
                )
    return pd.DataFrame(lines), pd.DataFrame(wcs), pd.DataFrame(machines)


class FlowGenerator(DatasetGenerator):
    project = "02-sdl-flow"

    # ------------------------------------------------------------------ public
    def generate(self, ctx: GenerationContext) -> GenerationResult:
        cfg = ctx.config
        self._prepare(cfg, cfg.raw, ctx.seeds, ctx.seeds)
        raw = self.raw
        ent = raw["entities_demo"]
        lines, wcs, machines = build_plant_layout(raw)
        dims = self._dimensions(lines, wcs, machines)
        products = self._products(cfg.count(ent["products"], minimum=len(self.fams)))
        orders = self._orders(products, *self._order_scale(cfg))
        specs, gt_machine = self._machine_specs(dims["dim_machine"], wcs)
        anomalies, gt_anom = self._anomalies(specs, lines)
        log = self._run_plant(specs, orders, anomalies)

        tables = {**dims, "dim_product": products["table"]}
        tables.update(self._facts(log, orders, specs))
        gt_machine = self._flag_bottleneck(gt_machine, orders, specs)
        return GenerationResult(
            tables=tables,
            ground_truth={"gt_machine_profile": gt_machine, "gt_injected_anomaly": gt_anom},
        )

    def _prepare(self, cfg, raw, seeds, rep_seeds) -> None:
        """`seeds` draw the plant (dimensions, machine traits); `rep_seeds` draw everything that
        varies between replications (orders, anomalies, process noise). They are the same stream
        factory for the fact tables."""
        self.seeds = seeds
        self.rep_seeds = rep_seeds
        self.raw = raw
        self.origin = pd.Timestamp(cfg.start_date)
        self.n_days = (pd.Timestamp(cfg.end_date) - self.origin).days + 1
        self.horizon = self.n_days * 1440.0
        self.fams = {f["code"]: f for f in raw["product_families"]}
        self.types = raw["plant"]["station_types"]
        self.ct = raw["plant"]["ideal_cycle_seconds"]

    def _order_scale(self, cfg) -> tuple[int, float]:
        ent = self.raw["entities_demo"]
        n_orders = cfg.count(ent["production_orders"])
        # Fewer orders than demo means a lightly loaded plant, not giant batches (and stress keeps
        # the demo load with smaller batches), so batch sizes stay realistic in every mode.
        return n_orders, min(1.0, n_orders / ent["production_orders"])

    def _run_plant(self, specs, orders, anomalies, extra_process=None) -> dict:
        plant = _load_plant()
        process = {**self.raw["process"], "_family_order": list(self.fams), **(extra_process or {})}
        engine = plant.Plant(
            process, self.ct, specs, orders["jobs"], anomalies, self.rep_seeds, self.horizon
        )
        return engine.run()

    def simulate(self, cfg, replication: int, scenario: dict | None = None) -> dict:
        """One scenario run: same plant and demand model, replication-specific randomness.

        `scenario` keys: process (config overrides), add_machines ([[line_id, station_type]]),
        operators ({"line:station": n}), no anomalies are injected. Returns raw tables
        (no inspections) for the curated layer. Output is a hypothetical, never a fact.
        """
        sc = scenario or {}
        raw = deep_merge(cfg.raw, {"process": sc.get("process", {})})
        seeds = SeedFactory(cfg.seed)
        rep_seeds = SeedFactory(seeds.child_seed(f"replication:{replication}"))
        self._prepare(cfg, raw, seeds, rep_seeds)
        lines, wcs, machines = build_plant_layout(raw)
        dims = self._dimensions(lines, wcs, machines)
        products = self._products(
            cfg.count(raw["entities_demo"]["products"], minimum=len(self.fams))
        )
        orders = self._orders(products, *self._order_scale(cfg))
        specs, _ = self._machine_specs(dims["dim_machine"], wcs)
        dims["dim_machine"] = self._add_machines(
            dims["dim_machine"], wcs, specs, sc.get("add_machines", [])
        )
        extra = {"operators": sc.get("operators", {})}
        log = self._run_plant(specs, orders, [], extra)
        tables = {**dims, "dim_product": products["table"]}
        tables.update(self._facts(log, orders, specs, inspections=False))
        return tables

    def _add_machines(self, dim_machine, wcs, specs, added) -> pd.DataFrame:
        """Append machines (ids after the baseline ones) to existing stations; baseline machines
        and their hidden traits are untouched, new ones draw from their own stream."""
        if not added:
            return dim_machine
        proc = self.raw["process"]
        rng = self.seeds.rng("flow:trait_extra")
        rows = []
        next_id = int(dim_machine["machine_id"].max()) + 1
        wc = wcs.set_index(["line_id", "station_type"])["work_center_id"]
        count = {
            k: int(v)
            for k, v in dim_machine.merge(wcs, on="work_center_id")
            .groupby(["line_id", "station_type"])
            .size()
            .items()
        }
        for line_id, stype in added:
            k = count[(line_id, stype)] = count[(line_id, stype)] + 1
            factor = float(rng.uniform(*proc["machine_cycle_factor"]))
            wear = float(rng.lognormal(0.0, proc["wear"]["rate_sigma"]))
            fail = proc["failure"]["base_rate_per_hour_median"] * float(
                rng.lognormal(0.0, proc["failure"]["rate_sigma"])
            )
            scrap = float(rng.lognormal(0.0, proc["scrap_machine_sigma"]))
            rows.append(
                {"machine_id": next_id, "work_center_id": int(wc[(line_id, stype)]),
                 "machine_name": f"L{line_id}-{stype[:3]}-{k}", "install_date": self.origin.date(),
                 "nominal_cycle_factor": round(factor, 4),
                 "preventive_interval_hours": proc["pm_interval_run_hours"]}
            )  # fmt: skip
            specs.append(
                {"machine_id": next_id, "line_id": int(line_id), "station_type": stype,
                 "cycle_factor": round(factor, 4), "wear_rate": wear, "base_fail": fail,
                 "scrap_mult": scrap}
            )  # fmt: skip
            next_id += 1
        return pd.concat([dim_machine, pd.DataFrame(rows)], ignore_index=True)

    # ------------------------------------------------------------------ dimensions
    def _dimensions(self, lines, wcs, machines) -> dict[str, pd.DataFrame]:
        raw = self.raw
        rng = self.seeds.rng("flow:machines")
        lo, hi = raw["process"]["machine_cycle_factor"]
        machines = machines.copy()
        age_days = pd.to_timedelta(rng.integers(200, 3000, len(machines)), "D")
        machines["install_date"] = pd.Series(self.origin - age_days).dt.date.to_numpy()
        machines["nominal_cycle_factor"] = rng.uniform(lo, hi, len(machines)).round(4)
        machines["preventive_interval_hours"] = raw["process"]["pm_interval_run_hours"]
        cal = build_calendar(raw["generation"]["start_date"], raw["generation"]["end_date"])
        cal["is_working_day"] = True
        shifts = pd.DataFrame(raw["plant"]["shifts"]).rename(
            columns={"name": "shift_name", "start": "start_time"}
        )
        routing = pd.DataFrame(
            [{"routing_id": r, "n_steps": len(s)} for r, s in raw["routings"].items()]
        )
        steps = pd.DataFrame(
            [
                {"routing_id": r, "step_seq": i, "station_type": st}
                for r, seq in raw["routings"].items()
                for i, st in enumerate(seq, 1)
            ]
        )
        return {
            "dim_calendar": cal,
            "dim_shift": shifts[["shift_id", "shift_name", "start_time", "hours"]],
            "dim_production_line": lines,
            "dim_work_center": wcs,
            "dim_machine": machines,
            "dim_routing": routing,
            "dim_routing_step": steps,
        }

    def _products(self, n: int) -> dict:
        rng = self.seeds.rng("flow:products")
        lo, hi = self.raw["process"]["demand"]["batch_units_range"]
        codes = list(self.fams)
        rows = []
        for i in range(n):
            fam = self.fams[codes[i % len(codes)]]
            rows.append(
                {
                    "product_id": i + 1,
                    "product_name": f"Product P{i + 1:03d}",
                    "family_code": fam["code"],
                    "routing_id": fam["routing"],
                    "ideal_ct_multiplier": fam["ideal_ct_multiplier"],
                    "standard_batch_units": int(rng.integers(lo, hi + 1)),
                }
            )
        return {"table": pd.DataFrame(rows)}

    # ------------------------------------------------------------------ demand
    def _line_capacity_weight(self, line: dict) -> float:
        """Nominal units per second of the line's slowest station on routing R1."""
        r1 = self.raw["routings"][next(iter(self.raw["routings"]))]
        per_station = dict(zip(self.types, line["machines_per_station"], strict=True))
        return min(per_station[s] / self.ct[s] for s in r1)

    def _orders(self, products: dict, n_orders: int, load_scale: float) -> dict:
        d = self.raw["process"]["demand"]
        rng = self.rep_seeds.rng("flow:orders")
        plines = {ln["line_id"]: ln for ln in self.raw["plant"]["lines"]}
        weights = {k: self._line_capacity_weight(v) for k, v in plines.items()}
        prod = products["table"]
        pid = rng.integers(0, len(prod), n_orders)
        base = prod["standard_batch_units"].to_numpy()[pid] * rng.uniform(
            *d["size_jitter"], n_orders
        )
        fam_codes = prod["family_code"].to_numpy()[pid]
        line_ids = np.empty(n_orders, dtype=int)
        for i, fam in enumerate(fam_codes):
            elig = self.fams[fam]["eligible_lines"]
            w = np.array([weights[k] for k in elig])
            line_ids[i] = rng.choice(elig, p=w / w.sum())
        # release time: seasonal day, uniform minute, none in the tail
        rel_days = self.n_days - int(d["tail_days"])
        days = pd.Series(pd.date_range(self.origin, periods=rel_days, freq="D"))
        dw = seasonal_index(days, d["seasonal_amplitude"], d["peak_month"])
        day_idx = rng.choice(rel_days, size=n_orders, p=dw / dw.sum())
        release = day_idx * 1440.0 + rng.uniform(0, 1440.0, n_orders)
        # scale batch sizes per line so the bottleneck station carries the target nominal load
        window_sec = rel_days * 86400.0
        units = np.zeros(n_orders)
        self.line_station_load: dict[int, dict[str, float]] = {}
        for lid, line in plines.items():
            sel = np.flatnonzero(line_ids == lid)
            per = dict(zip(self.types, line["machines_per_station"], strict=True))
            load = dict.fromkeys(self.types, 0.0)
            for i in sel:
                fam = self.fams[fam_codes[i]]
                for s in self.raw["routings"][fam["routing"]]:
                    load[s] += base[i] * self.ct[s] * fam["ideal_ct_multiplier"] / per[s]
            peak = max(load.values()) or 1.0
            alpha = d["target_nominal_load"][lid] * load_scale * window_sec / peak
            units[sel] = np.maximum(20, np.round(base[sel] * alpha))
            self.line_station_load[lid] = {
                s: sum(
                    units[i] * self.ct[s] * self.fams[fam_codes[i]]["ideal_ct_multiplier"] / per[s]
                    for i in sel
                    if s in self.raw["routings"][self.fams[fam_codes[i]]["routing"]]
                )
                / window_sec
                for s in self.types
            }
        order_id = np.arange(1, n_orders + 1)
        jobs, rows = [], []
        for i in np.argsort(release, kind="stable"):
            fam = self.fams[fam_codes[i]]
            route = list(self.raw["routings"][fam["routing"]])
            per = dict(zip(self.types, plines[line_ids[i]]["machines_per_station"], strict=True))
            nominal_min = (
                sum(units[i] * self.ct[s] * fam["ideal_ct_multiplier"] / per[s] for s in route) / 60
            )
            due = release[i] + max(48 * 60.0, d["due_factor"] * nominal_min)
            oid = int(order_id[i])
            jobs.append(
                {
                    "order_id": oid, "line_id": int(line_ids[i]), "release_min": float(release[i]),
                    "qty": int(units[i]), "family": fam["code"],
                    "ct_mult": fam["ideal_ct_multiplier"],
                    "route": route,
                }
            )  # fmt: skip
            rows.append(
                {
                    "order_id": oid,
                    "product_id": int(prod["product_id"].to_numpy()[pid[i]]),
                    "line_id": int(line_ids[i]),
                    "release_min": float(release[i]),
                    "due_min": float(due),
                    "planned_qty": int(units[i]),
                }
            )
        return {
            "jobs": jobs,
            "table": pd.DataFrame(rows).sort_values("order_id", ignore_index=True),
        }

    # ------------------------------------------------------------------ machines and anomalies
    def _machine_specs(self, machines: pd.DataFrame, wcs: pd.DataFrame):
        proc = self.raw["process"]
        rng = self.seeds.rng("flow:machine_traits")
        merged = machines.merge(wcs, on="work_center_id")
        n = len(merged)
        wear = rng.lognormal(0.0, proc["wear"]["rate_sigma"], n)
        fail = proc["failure"]["base_rate_per_hour_median"] * rng.lognormal(
            0.0, proc["failure"]["rate_sigma"], n
        )
        scrap = rng.lognormal(0.0, proc["scrap_machine_sigma"], n)
        problem = np.zeros(n, dtype=bool)
        problem[rng.choice(n, size=2, replace=False)] = True  # two chronically unreliable machines
        fail = np.where(problem, fail * 2.5, fail)
        merged = merged.assign(
            wear_rate=wear.round(4), base_fail=fail.round(6), scrap_mult=scrap.round(4),
            is_problem_machine=problem,
        )  # fmt: skip
        specs = [
            {
                "machine_id": int(r.machine_id), "line_id": int(r.line_id),
                "station_type": r.station_type, "cycle_factor": float(r.nominal_cycle_factor),
                "wear_rate": float(r.wear_rate), "base_fail": float(r.base_fail),
                "scrap_mult": float(r.scrap_mult),
            }
            for r in merged.itertuples()
        ]  # fmt: skip
        gt = merged[
            ["machine_id", "wear_rate", "base_fail", "scrap_mult", "is_problem_machine"]
        ].rename(
            columns={"base_fail": "base_failure_rate_per_hour", "scrap_mult": "scrap_multiplier"}
        )
        gt["is_structural_bottleneck"] = False
        return specs, gt

    def _anomalies(self, specs: list[dict], lines: pd.DataFrame):
        a = self.raw["flow_anomalies"]
        rng = self.rep_seeds.rng("flow:anomalies")
        out, gt = [], []

        def window(days):
            length = float(rng.uniform(*days)) * 1440.0
            start = float(rng.uniform(10 * 1440.0, self.horizon - length - 10 * 1440.0))
            return start, start + length

        def add(kind, machine_id, line_id, shift_id, start, end, magnitude, **extra):
            out.append(
                {"kind": kind, "machine_id": machine_id, "line_id": line_id, "shift_id": shift_id,
                 "start_min": start, "end_min": end, "magnitude": magnitude, **extra}
            )  # fmt: skip
            gt.append(
                {"anomaly_id": len(gt) + 1, "kind": kind, "machine_id": machine_id,
                 "line_id": line_id, "shift_id": shift_id,
                 "start_ts": self.origin + pd.Timedelta(minutes=start),
                 "end_ts": self.origin + pd.Timedelta(minutes=end), "label": True}
            )  # fmt: skip

        ids = [s["machine_id"] for s in specs]
        by_id = {s["machine_id"]: s for s in specs}
        for _ in range(a["failure_burst"]["count"]):
            m = int(rng.choice(ids))
            add("failure_burst", m, by_id[m]["line_id"], None, *window(a["failure_burst"]["days"]),
                a["failure_burst"]["hazard_multiplier"])  # fmt: skip
        for _ in range(a["scrap_drift"]["count"]):
            m = int(rng.choice(ids))
            add("scrap_drift", m, by_id[m]["line_id"], None, *window(a["scrap_drift"]["days"]),
                a["scrap_drift"]["peak_multiplier"])  # fmt: skip
        for _ in range(a["degraded_shift"]["count"]):
            lid = int(rng.choice(lines["line_id"].to_numpy()))
            sh = int(rng.integers(1, len(self.raw["plant"]["shifts"]) + 1))
            add("degraded_shift", None, lid, sh, *window(a["degraded_shift"]["days"]),
                a["degraded_shift"]["cycle_multiplier"],
                scrap_multiplier=a["degraded_shift"]["scrap_multiplier"])  # fmt: skip
        return out, pd.DataFrame(gt)

    def _flag_bottleneck(
        self, gt_machine: pd.DataFrame, orders: dict, specs: list[dict]
    ) -> pd.DataFrame:
        """Structural bottleneck = station with the highest nominal load per line (ideal speed)."""
        flagged = set()
        for lid, loads in self.line_station_load.items():
            top = max(loads, key=loads.get)
            flagged |= {
                s["machine_id"] for s in specs if s["line_id"] == lid and s["station_type"] == top
            }
        gt_machine = gt_machine.copy()
        gt_machine["is_structural_bottleneck"] = gt_machine["machine_id"].isin(flagged)
        return gt_machine

    # ------------------------------------------------------------------ facts
    def _ts(self, minutes) -> pd.Series:
        return self.origin + pd.to_timedelta(pd.Series(minutes, dtype=float), unit="min")

    def _facts(
        self, log: dict, orders: dict, specs: list[dict], inspections: bool = True
    ) -> dict[str, pd.DataFrame]:
        prod = pd.DataFrame(log["production"]).sort_values(
            ["start_min", "machine_id"], ignore_index=True
        )
        prod.insert(0, "event_id", np.arange(1, len(prod) + 1))
        for col in ("ready", "start", "end"):
            prod[f"{col}_ts"] = self._ts(prod[f"{col}_min"])
        prod = prod.drop(columns=["ready_min", "start_min", "end_min"])

        dt = pd.DataFrame(log["downtime"]).sort_values(
            ["start_min", "machine_id"], ignore_index=True
        )
        dt["downtime_id"] = np.arange(1, len(dt) + 1)
        key_to_id = dict(zip(dt["_key"], dt["downtime_id"], strict=True))
        dt["duration_minutes"] = dt["end_min"] - dt["start_min"]
        dt["start_ts"], dt["end_ts"] = self._ts(dt["start_min"]), self._ts(dt["end_min"])
        dt = dt[["downtime_id", "machine_id", "start_ts", "end_ts", "duration_minutes", "category",
                 "is_planned", "cause_code"]]  # fmt: skip

        mt = pd.DataFrame(log["maintenance"]).sort_values(
            ["start_min", "machine_id"], ignore_index=True
        )
        mt.insert(0, "maintenance_id", np.arange(1, len(mt) + 1))
        mt["downtime_id"] = mt["_dkey"].map(key_to_id)
        mt["start_ts"], mt["end_ts"] = self._ts(mt["start_min"]), self._ts(mt["end_min"])
        mt = mt[["maintenance_id", "machine_id", "type", "start_ts", "end_ts", "downtime_id"]]

        o = orders["table"].copy()
        done = log["order_done"]
        o["status"] = np.where(o["order_id"].isin(done), "completed", "in_process")
        o["completed_ts"] = self._ts(o["order_id"].map(done))
        o["release_ts"], o["due_ts"] = self._ts(o["release_min"]), self._ts(o["due_min"])
        o = o[["order_id", "product_id", "line_id", "release_ts", "due_ts", "planned_qty", "status",
               "completed_ts"]]  # fmt: skip

        qi = self._inspections(prod, specs) if inspections else None
        out = {
            "production_order": o,
            "production_event": prod,
            "downtime_event": dt,
            "maintenance_event": mt,
        }
        if qi is not None:
            out["quality_inspection"] = qi
        return out

    def _inspections(self, prod: pd.DataFrame, specs: list[dict]) -> pd.DataFrame:
        ins = self.raw["process"]["inspection"]
        rng = self.seeds.rng("flow:inspection")
        stype = {s["machine_id"]: s["station_type"] for s in specs}
        ev = prod[prod["is_complete"]].reset_index(drop=True)
        full = ev["machine_id"].map(stype) == ins["full_at"]
        sample = np.maximum(1, np.ceil(ev["qty_in"] * ins["sample_fraction"])).astype(int)
        inspected = np.where(full, ev["qty_in"], sample)
        p = (ev["qty_scrap"] / ev["qty_in"].clip(lower=1)).to_numpy()
        defects = np.where(full, ev["qty_scrap"], rng.binomial(inspected, p))
        return pd.DataFrame(
            {
                "inspection_id": np.arange(1, len(ev) + 1),
                "event_id": ev["event_id"],
                "inspected_qty": inspected,
                "defect_qty": defects,
                "inspection_ts": ev["end_ts"],
            }
        )


__all__ = ["FlowGenerator", "build_plant_layout"]

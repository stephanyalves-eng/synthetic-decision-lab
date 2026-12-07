"""SimPy plant engine: one serial flow per line, parallel machines per station.

The same engine generates the synthetic fact tables (baseline parameters, anomalies on) and,
later, the scenario runs (parameter overrides, anomalies off). Time is in minutes since the
start of the window; the plant runs 24 h, 7 days a week.

Every minute of a machine's time is exactly one of: setup, run, or a downtime event
(equipment_failure, minor_stop, planned_maintenance, break, starved, blocked). That partition is
what lets OEE, MTBF and MTTR be computed as ratios of sums and is checked by the contracts.

Causal chain (applied before any noise, see docs/assumptions.md): run hours since the last
preventive maintenance -> wear -> longer cycle time, higher failure hazard and higher scrap.
Flow losses arise from queues: a machine that finds its queue empty is starved; a machine that
finishes while the next station's buffer is full is blocked.
"""

from __future__ import annotations

import math

import simpy

DAY = 1440.0
EPS = 1e-9


class Station:
    def __init__(self, env, line_id, station_type, cap):
        self.line_id, self.station_type, self.cap = line_id, station_type, cap
        self.store = simpy.Store(env)  # unbounded; the buffer limit is enforced by the pushers
        self.waiters: list = []
        self.ops = None  # simpy.Resource when fewer operators than machines (labour constraint)
        self.helper_ratio = 0.0  # operators beyond one per machine, per machine

    def has_space(self) -> bool:
        return len(self.store.items) < self.cap

    def notify(self) -> None:
        waiters, self.waiters = self.waiters, []
        for ev in waiters:
            if not ev.triggered:
                ev.succeed()


class Machine:
    def __init__(self, spec, rng):
        self.spec = spec
        self.id = spec["machine_id"]
        self.rng = rng
        self.run_since_pm = 0.0  # run minutes
        self.prev_family = None
        self.next_break = 0  # global index of the next planned break window
        self.open: dict | None = None
        self.job: dict | None = None


class Plant:
    def __init__(self, p, ideal_ct, machines, orders, anomalies, seeds, horizon, shifts_start=None):
        self.p, self.ideal_ct, self.horizon = p, ideal_ct, float(horizon)
        self.env = simpy.Environment()
        self.breaks = sorted(p["break_start_minute_of_day"])
        self.shift_hours = shifts_start or (6, 14, 22)
        self.stations: dict[tuple, Station] = {}
        self.machines: list[Machine] = []
        n_machines: dict[tuple, int] = {}
        for spec in machines:
            key = (spec["line_id"], spec["station_type"])
            if key not in self.stations:
                self.stations[key] = Station(self.env, *key, p["buffer_jobs"])
            n_machines[key] = n_machines.get(key, 0) + 1
            self.machines.append(Machine(spec, seeds.rng(f"flow:machine:{spec['machine_id']}")))
        # Operators default to one per machine (never binding, so the facts are unaffected). Fewer
        # operators than machines caps how many machines of the station run at once; more than one
        # per machine speeds the station up by helper_gain per extra operator per machine.
        for (line, stype), st in self.stations.items():
            n = n_machines[(line, stype)]
            ops = int(p.get("operators", {}).get(f"{line}:{stype}", n))
            if ops < 1:
                raise ValueError(f"station {line}:{stype} needs at least one operator")
            if ops < n:
                st.ops = simpy.Resource(self.env, capacity=ops)
            st.helper_ratio = max(0, ops - n) / n
        self.orders = sorted(orders, key=lambda o: (o["release_min"], o["order_id"]))
        self.anom = anomalies
        self.noise_rng = seeds.rng("flow:cycle_noise")
        self.production: list[dict] = []
        self.downtime: list[dict] = []
        self.maintenance: list[dict] = []
        self.order_done: dict[int, float] = {}
        for m in self.machines:
            self.env.process(self._machine(m))
        self.env.process(self._release())

    # ------------------------------------------------------------------ helpers
    def _shift_id(self, t: float) -> int:
        hour = (t % DAY) / 60.0
        for i, h in reversed(list(enumerate(self.shift_hours))):
            if hour >= h:
                return i + 1
        return len(self.shift_hours)  # before the first start hour: the overnight shift

    def _window_start(self, idx: int) -> float:
        day, j = divmod(idx, len(self.breaks))
        return day * DAY + self.breaks[j]

    def _first_window_after(self, t: float) -> int:
        n = len(self.breaks)
        idx = max(0, int(t // DAY) * n - n)
        while self._window_start(idx) <= t + EPS:
            idx += 1
        return idx

    def _anom_active(self, kind, m: Machine, t: float, shift_id: int | None = None):
        out = []
        for a in self.anom:
            if a["kind"] != kind or not (a["start_min"] <= t < a["end_min"]):
                continue
            if kind == "degraded_shift":
                if a["line_id"] == m.spec["line_id"] and a["shift_id"] == shift_id:
                    out.append(a)
            elif a["machine_id"] == m.id:
                out.append(a)
        return out

    def _wear(self, m: Machine) -> float:
        w = m.run_since_pm / 60.0 / self.p["pm_interval_run_hours"] * m.spec["wear_rate"]
        return min(w, self.p["wear"]["cap"])

    def _fail_rate_per_min(self, m: Machine, t: float) -> float:
        f = self.p["failure"]
        w = self._wear(m)
        rate = m.spec["base_fail"] * (1.0 + f["wear_gain"] * w * w)
        for a in self._anom_active("failure_burst", m, t):
            rate *= a["magnitude"]
        return rate / 60.0

    def _log_dt(self, m: Machine, category, start, end, planned, cause=None) -> int | None:
        end = min(end, self.horizon)
        if end - start <= EPS or start >= self.horizon:
            return None
        key = len(self.downtime)
        self.downtime.append(
            {
                "_key": key,
                "machine_id": m.id,
                "start_min": start,
                "end_min": end,
                "category": category,
                "is_planned": planned,
                "cause_code": cause,
            }
        )
        return key

    def _timed(self, m: Machine, kind: str, minutes: float, **meta):
        """Spend `minutes` in `kind`; the open interval lets the horizon flush close it."""
        start = self.env.now
        m.open = {"kind": kind, "start": start, **meta}
        yield self.env.timeout(minutes)
        m.open = None

    # ------------------------------------------------------------------ planned stops
    def _take_break(self, m: Machine):
        start = self.env.now
        yield from self._timed(m, "break", self.p["break_minutes"])
        self._log_dt(m, "break", start, self.env.now, True)
        m.next_break = self._first_window_after(start)

    def _until_break(self, m: Machine) -> float:
        return self._window_start(m.next_break) - self.env.now

    def _pm(self, m: Machine):
        pm = self.p
        minutes = float(m.rng.lognormal(math.log(pm["pm_minutes_median"]), pm["pm_sigma"]))
        start = self.env.now
        yield from self._timed(m, "planned_maintenance", minutes)
        key = self._log_dt(m, "planned_maintenance", start, self.env.now, True)
        self.maintenance.append(
            {
                "machine_id": m.id,
                "type": "preventive",
                "start_min": start,
                "end_min": min(self.env.now, self.horizon),
                "_dkey": key,
            }
        )
        m.run_since_pm = 0.0

    # ------------------------------------------------------------------ waiting (starved / blocked)
    def _wait(self, m: Machine, kind: str, make_event, done):
        """Wait until done(); log `kind` time, splitting around planned breaks."""
        seg = self.env.now
        ev = None
        while not done():
            until = self._until_break(m)
            if until <= EPS:
                self._log_dt(m, kind, seg, self.env.now, False)
                yield from self._take_break(m)
                seg = self.env.now
                continue
            if ev is None or ev.triggered:
                ev = make_event()
            m.open = {"kind": kind, "start": seg}
            yield ev | self.env.timeout(until)
            m.open = None
        self._log_dt(m, kind, seg, self.env.now, False)

    # ------------------------------------------------------------------ work on a job
    def _work(self, m: Machine, job: dict, kind: str, minutes: float):
        """Consume `minutes` of setup or run. Only run time can fail or stop; both honour breaks."""
        p = self.p
        remaining = minutes
        while remaining > EPS:
            until = self._until_break(m)
            if until <= EPS:
                t0 = self.env.now
                yield from self._take_break(m)
                job["interrupt"] += self.env.now - t0
                continue
            lam_f = self._fail_rate_per_min(m, self.env.now) if kind == "run" else 0.0
            lam_s = p["minor_stop"]["rate_per_hour"] / 60.0 if kind == "run" else 0.0
            ttf = m.rng.exponential(1.0 / lam_f) if lam_f > 0 else math.inf
            tts = m.rng.exponential(1.0 / lam_s) if lam_s > 0 else math.inf
            step = min(remaining, until, ttf, tts)
            start = self.env.now
            m.open = {"kind": kind, "start": start}
            yield self.env.timeout(step)
            m.open = None
            remaining -= step
            job[f"{kind}_minutes"] += step
            if kind == "run":
                m.run_since_pm += step
            if step == ttf:
                yield from self._failure(m, job)
            elif step == tts:
                yield from self._minor_stop(m, job)

    def _failure(self, m: Machine, job: dict):
        f = self.p["failure"]
        minutes = float(m.rng.lognormal(math.log(f["mttr_minutes_median"]), f["mttr_sigma"]))
        start = self.env.now
        cause = f"EF{int(m.rng.integers(1, 7)):02d}"
        yield from self._timed(m, "equipment_failure", minutes, cause=cause)
        key = self._log_dt(m, "equipment_failure", start, self.env.now, False, cause)
        self.maintenance.append(
            {
                "machine_id": m.id,
                "type": "corrective",
                "start_min": start,
                "end_min": min(self.env.now, self.horizon),
                "_dkey": key,
            }
        )
        job["interrupt"] += self.env.now - start

    def _minor_stop(self, m: Machine, job: dict):
        minutes = max(0.5, float(m.rng.exponential(self.p["minor_stop"]["mean_minutes"])))
        start = self.env.now
        cause = f"MS{int(m.rng.integers(1, 5)):02d}"
        yield from self._timed(m, "minor_stop", minutes, cause=cause)
        self._log_dt(m, "minor_stop", start, self.env.now, False, cause)
        job["interrupt"] += self.env.now - start

    def _scrap_prob(self, m: Machine, job: dict, shift_id: int, t: float) -> float:
        p = self.p
        s = m.spec
        prob = p["scrap_base"][s["station_type"]] * p["scrap_family_multiplier"][job["family"]]
        prob *= s["scrap_mult"] * (1.0 + p["wear"]["scrap_gain"] * self._wear(m))
        prob *= p["shift_scrap_factor"][shift_id - 1]
        for a in self._anom_active("scrap_drift", m, t):
            progress = (t - a["start_min"]) / (a["end_min"] - a["start_min"])
            prob *= 1.0 + (a["magnitude"] - 1.0) * progress
        for a in self._anom_active("degraded_shift", m, t, shift_id):
            prob *= a["scrap_multiplier"]
        return min(prob, 0.5)

    def _cycle_factor(self, m: Machine, shift_id: int, t: float) -> float:
        p = self.p
        factor = m.spec["cycle_factor"] * (1.0 + p["wear"]["cycle_gain"] * self._wear(m))
        factor *= p["shift_cycle_factor"][shift_id - 1]
        st = self.stations[(m.spec["line_id"], m.spec["station_type"])]
        factor *= 1.0 - p.get("helper_gain", 0.0) * st.helper_ratio
        for a in self._anom_active("degraded_shift", m, t, shift_id):
            factor *= a["magnitude"]
        factor *= float(self.noise_rng.lognormal(0.0, p["cycle_noise_sigma"]))
        return max(1.0, factor)  # a machine never beats its ideal cycle time

    def _setup_minutes(self, m: Machine, job: dict) -> float:
        s = self.p["setup"]
        fams = self.p["_family_order"]
        step = abs(fams.index(job["family"]) - fams.index(m.prev_family))
        base = s["base_minutes"] + s["per_family_step"] * step
        return float(base * m.rng.lognormal(0.0, s["sigma"]))

    # ------------------------------------------------------------------ processes
    def _machine(self, m: Machine):
        s = m.spec
        st = self.stations[(s["line_id"], s["station_type"])]
        pm_minutes = self.p["pm_interval_run_hours"] * 60.0
        m.next_break = self._first_window_after(-1.0)
        while True:
            if m.run_since_pm >= pm_minutes:
                yield from self._pm(m)
            req = st.store.get()
            yield from self._wait(m, "starved", lambda r=req: r, lambda r=req: r.triggered)
            job = req.value
            st.notify()
            # a break that fell due while idle has been taken inside _wait; take any other due now
            while self._until_break(m) <= EPS:
                yield from self._take_break(m)
            op_req = None
            if st.ops is not None:  # a machine without an operator is starved of labour
                op_req = st.ops.request()
                yield from self._wait(
                    m, "starved", lambda r=op_req: r, lambda r=op_req: r.triggered
                )
            job = dict(job)
            job.update(setup_minutes=0.0, run_minutes=0.0, interrupt=0.0, start=self.env.now)
            job["prev_family"] = m.prev_family
            m.job = job
            shift_id = self._shift_id(self.env.now)
            job["shift_id"] = shift_id
            if m.prev_family is not None and m.prev_family != job["family"]:
                yield from self._work(m, job, "setup", self._setup_minutes(m, job))
            ideal = self.ideal_ct[s["station_type"]] * job["ct_mult"]
            cyc = ideal * self._cycle_factor(m, shift_id, self.env.now)
            p_scrap = self._scrap_prob(m, job, shift_id, self.env.now)
            yield from self._work(m, job, "run", job["qty_in"] * cyc / 60.0)
            if op_req is not None:
                st.ops.release(op_req)
            scrap = int(m.rng.binomial(job["qty_in"], p_scrap))
            end = self.env.now
            m.prev_family = job["family"]
            m.job = None
            self._log_production(m, job, end, ideal, scrap, True)
            yield from self._push(m, job, scrap, end)

    def _log_production(self, m, job, end, ideal, scrap, complete):
        if job["start"] >= self.horizon:
            return
        self.production.append(
            {
                "order_id": job["order_id"],
                "step_seq": job["step"],
                "machine_id": m.id,
                "shift_id": job["shift_id"],
                "ready_min": job["ready"],
                "start_min": job["start"],
                "end_min": min(end, self.horizon),
                "setup_minutes": job["setup_minutes"],
                "run_minutes": job["run_minutes"],
                "interruption_minutes": job["interrupt"],
                "qty_in": job["qty_in"],
                "qty_good": job["qty_in"] - scrap if complete else 0,
                "qty_scrap": scrap if complete else 0,
                "ideal_cycle_seconds": ideal,
                "prev_family": job.get("prev_family"),
                "is_complete": complete,
            }
        )

    def _push(self, m: Machine, job: dict, scrap: int, end: float):
        order_id = job["order_id"]
        good = job["qty_in"] - scrap
        route = job["route"]
        if job["step"] >= len(route):
            self.order_done[order_id] = end
            return
        nxt = self.stations[(m.spec["line_id"], route[job["step"]])]
        yield from self._wait(m, "blocked", lambda: self._waiter(nxt), nxt.has_space)
        nxt.store.put(
            {
                **job,
                "step": job["step"] + 1,
                "qty_in": good,
                "ready": self.env.now,
                "prev_family": None,
            }
        )

    def _waiter(self, station: Station):
        ev = self.env.event()
        station.waiters.append(ev)
        return ev

    def _release(self):
        for o in self.orders:
            if o["release_min"] >= self.horizon:
                break
            delay = o["release_min"] - self.env.now
            if delay > 0:
                yield self.env.timeout(delay)
            first = self.stations[(o["line_id"], o["route"][0])]
            first.store.put(
                {
                    "order_id": o["order_id"],
                    "family": o["family"],
                    "ct_mult": o["ct_mult"],
                    "route": o["route"],
                    "step": 1,
                    "qty_in": o["qty"],
                    "ready": self.env.now,
                }
            )

    # ------------------------------------------------------------------ run
    def run(self) -> dict:
        self.env.run(until=self.horizon)
        for m in self.machines:  # close whatever was in progress at the horizon
            o = m.open
            if o is not None:
                kind, start = o["kind"], o["start"]
                if kind in ("starved", "blocked"):
                    self._log_dt(m, kind, start, self.horizon, False)
                elif kind in ("equipment_failure", "minor_stop"):
                    self._log_dt(m, kind, start, self.horizon, False, o.get("cause"))
                elif kind in ("break", "planned_maintenance"):
                    self._log_dt(m, kind, start, self.horizon, True)
                elif kind in ("run", "setup") and m.job is not None:
                    m.job[f"{kind}_minutes"] += self.horizon - start
            if m.job is not None:
                ideal = self.ideal_ct[m.spec["station_type"]] * m.job["ct_mult"]
                self._log_production(m, m.job, self.horizon, ideal, 0, False)
        return {
            "production": self.production,
            "downtime": self.downtime,
            "maintenance": self.maintenance,
            "order_done": self.order_done,
        }

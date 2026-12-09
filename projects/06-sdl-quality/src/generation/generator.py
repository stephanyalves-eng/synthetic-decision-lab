"""SDL Quality synthetic dataset generator (raw production-quality tables and ground truth).

The in-control process is generated first and agrees by construction (kpi_definitions.md section 3):

1. Machines (one gauge each) by process type; products by family, each routed to a primary machine
   of its process and, for some, a secondary one. Specifications per product and characteristic.
2. Every stream (product x characteristic x machine) gets an in-control truth: a within-batch sigma
   from a drawn Cp (older machines lower) and a mean offset from target. One-sided form errors
   (roughness, flatness, roundness) are log-normal with an upper limit only.
3. Batches run back to back on each machine (quantity / rate) with idle gaps; each batch records
   its process parameters (coolant temperature, spindle speed, tool wear, humidity).
4. The batch mean moves with tool wear and coolant temperature and a small batch-to-batch noise.
   Gauges drift between calibrations every 90 days. Measurements = part value + gauge bias + gauge
   noise, by the characteristic's sampling plan (subgroup size and subgroups per batch).
5. Defects follow from the process: dimensional nonconformities from the true batch distribution
   against the specification; burr, surface damage, crack and contamination from rates that depend
   on tool wear, shift, machine age and humidity. Final inspection finds most; the rest escape to
   the customer, who reports most of them weeks later.
6. Special causes are injected in Phase II only (mean shifts, drifts, variance increases, a missed
   calibration, attribute spikes, recording errors). Labels go to ground-truth tables only.

Keys are assigned at the end in time order with a random tie-break, so an identifier never reveals
whether a batch, measurement or defect was touched by a special cause.
"""

# ruff: noqa: E501  (long check messages and table rows read better unwrapped)
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from sdl.synthetic_core import DatasetGenerator, GenerationContext, GenerationResult

DAY = 86_400
HOUR = 3_600
ATTRIBUTE_MODES = ("burr", "surface_damage", "crack", "contamination")


# ------------------------------------------------------------------------------ helpers
def split_counts(shares, n: int, minimum: int = 0) -> list[int]:
    """Integer counts that sum to n, at least `minimum` each, largest remainder on the rest."""
    k = len(shares)
    if n < minimum * k:
        raise ValueError(f"{n} items cannot give {minimum} to each of {k} groups")
    rest = n - minimum * k
    raw = np.asarray(shares, dtype=float) / sum(shares) * rest
    base = np.floor(raw).astype(int)
    order = np.argsort(-(raw - base), kind="stable")
    base[order[: rest - base.sum()]] += 1
    return [int(b) + minimum for b in base]


def remap(df: pd.DataFrame, rng: np.random.Generator, by: list[str], key: str = "k") -> dict:
    """New 1-based ids in time order with a random tie-break: {old key: new id}."""
    order = df.assign(_r=rng.random(len(df))).sort_values([*by, "_r"], kind="stable")
    return dict(zip(order[key].to_numpy(), np.arange(1, len(df) + 1), strict=True))


def shift_of(seconds_of_day: np.ndarray) -> np.ndarray:
    """A 06-14, B 14-22, C 22-06."""
    h = seconds_of_day // HOUR
    return np.where((h >= 6) & (h < 14), "A", np.where((h >= 14) & (h < 22), "B", "C"))


def seasonal(day: np.ndarray, peak_doy: int = 196) -> np.ndarray:
    """cos wave over the year with its peak in mid July (day of year 196)."""
    doy = (np.asarray(day) % 365.25).astype(float)
    return np.cos(2 * np.pi * (doy - (peak_doy - 1)) / 365.25)


def out_of_spec_prob(dist, mu, sd, lsl, usl) -> np.ndarray:
    """Fraction of parts outside the specification for normal (mu, sd) or log-normal (log mean,
    log sd) batches. lsl is NaN for one-sided characteristics."""
    dist = np.asarray(dist)
    p = np.zeros(len(dist))
    nrm = dist == "normal"
    p[nrm] = stats.norm.cdf((lsl[nrm] - mu[nrm]) / sd[nrm]) + stats.norm.sf(
        (usl[nrm] - mu[nrm]) / sd[nrm]
    )
    lg = ~nrm
    p[lg] = stats.norm.sf((np.log(usl[lg]) - mu[lg]) / sd[lg])
    return np.clip(p, 0.0, 1.0)


# ------------------------------------------------------------------------------ world
class World:
    """Configuration, calendar and the frames built step by step."""

    def __init__(self, ctx: GenerationContext) -> None:
        self.ctx = ctx
        self.cfg = ctx.config
        self.raw = ctx.config.raw
        self.seeds = ctx.seeds
        self.start = pd.Timestamp(self.raw["generation"]["start_date"])
        self.end = pd.Timestamp(self.raw["generation"]["end_date"]) + pd.Timedelta(days=1)
        self.horizon = int((self.end - self.start).total_seconds())  # seconds in the window
        self.n_days = self.horizon // DAY
        self.procs = pd.DataFrame(self.raw["processes"])
        self.fams = pd.DataFrame(self.raw["families"])
        self.chars = pd.DataFrame(self.raw["characteristics"])
        self.modes = {m["mode"]: m for m in self.raw["defect_modes"]}

    def rng(self, name: str) -> np.random.Generator:
        return self.seeds.rng(name)

    def count(self, name: str) -> int:
        return self.cfg.count(self.raw["entities_demo"][name])

    def cause_count(self, cls: str) -> int:
        return self.cfg.count(self.raw["special_causes"][cls]["count"], minimum=2)

    def sec(self, ts: str) -> int:
        return int((pd.Timestamp(ts) - self.start).total_seconds())


# ------------------------------------------------------------------------------ dimensions
def build_dims(w: World) -> dict[str, pd.DataFrame]:
    months = pd.period_range(
        str(w.start.date()), str((w.end - pd.Timedelta(days=1)).date()), freq="M"
    )
    dim_period = pd.DataFrame(
        {
            "period_key": months.year * 100 + months.month,
            "year": months.year,
            "quarter": months.quarter,
            "month": months.month,
            "month_label": months.strftime("%Y-%m"),
            "period_start": months.start_time.normalize(),
            "period_end": months.end_time.normalize(),
        }
    )
    dim_process = w.procs.rename(columns={"name": "process_name"})[
        ["process_id", "process_name", "rate_per_hour"]
    ]
    dim_family = w.fams.rename(columns={"name": "family_name"})[
        ["family_id", "family_name", "process_id"]
    ]
    dim_characteristic = w.chars.rename(columns={"name": "characteristic_name"})[
        [
            "characteristic_id",
            "family_id",
            "characteristic_name",
            "unit",
            "subgroup_size",
            "subgroups_per_batch",
            "one_sided",
            "decimals",
        ]
    ].assign(data_type="variable")
    pp = pd.DataFrame(w.raw["process_parameters"])
    dim_process_parameter = pd.DataFrame(
        {
            "parameter_id": pp["parameter_id"],
            "parameter_name": pp["name"],
            "unit": pp["unit"],
            "setpoint": pp["setpoint"].astype(float),
            "window_low": [x[0] for x in pp["window"]],
            "window_high": [x[1] for x in pp["window"]],
        }
    )

    # machines
    rng = w.rng("machines")
    min_m = int(w.raw["min_machines_per_process"])
    n_m = max(w.count("machines"), min_m * len(w.procs))
    per_proc = split_counts(w.procs["machine_share"], n_m, minimum=min_m)
    proc_of = np.repeat(w.procs["process_id"].to_numpy(), per_proc)
    lo, hi = w.raw["machines"]["install_year"]
    dim_machine = pd.DataFrame(
        {
            "machine_id": np.arange(1, n_m + 1),
            "machine_code": [f"M-{i:02d}" for i in range(1, n_m + 1)],
            "process_id": proc_of,
            "install_year": rng.integers(lo, hi + 1, size=n_m),
        }
    )
    lines = {p: f"Line {chr(64 + p)}" for p in w.procs["process_id"]}
    dim_machine.insert(3, "line", dim_machine["process_id"].map(lines))

    # products
    rng = w.rng("products")
    min_p = int(w.raw["min_products_per_family"])
    n_p = max(w.count("products"), min_p * len(w.fams))
    per_fam = split_counts(w.fams["product_share"], n_p, minimum=min_p)
    fam_of = np.repeat(w.fams["family_id"].to_numpy(), per_fam)
    cost_rng = {f["family_id"]: f["unit_cost"] for f in w.raw["families"]}
    unit_cost = np.array([rng.uniform(*cost_rng[f]) for f in fam_of]).round(2)
    fam_name = dict(zip(w.fams["family_id"], w.fams["name"], strict=True))
    dim_product = pd.DataFrame(
        {
            "product_id": np.arange(1, n_p + 1),
            "product_code": [f"P-{i:03d}" for i in range(1, n_p + 1)],
            "family_id": fam_of,
            "product_name": [f"{fam_name[f][:-1]} {i:03d}" for i, f in enumerate(fam_of, 1)],
            "unit_cost": unit_cost,
        }
    )

    # specifications (engineering facts: target and limits per product and characteristic)
    rng = w.rng("specifications")
    rows = []
    for p, f in zip(dim_product["product_id"], dim_product["family_id"], strict=True):
        for c in w.raw["characteristics"]:
            if c["family_id"] != f:
                continue
            nominal = rng.uniform(*c["target"])
            tol = rng.uniform(*c["tolerance"])
            d = int(c["decimals"])
            if c["one_sided"]:
                usl = round(nominal + tol, max(d - 1, 0))
                rows.append((p, c["characteristic_id"], np.nan, np.nan, usl))
            else:
                target = round(nominal, max(d - 2, 0))
                tol = round(tol, d)
                rows.append(
                    (
                        p,
                        c["characteristic_id"],
                        target,
                        round(target - tol, d),
                        round(target + tol, d),
                    )
                )
    specification = pd.DataFrame(
        rows, columns=["product_id", "characteristic_id", "target", "lsl", "usl"]
    )
    specification.insert(0, "spec_id", np.arange(1, len(specification) + 1))
    specification["revision"] = "A"
    specification["effective_from"] = w.start
    return {
        "dim_period": dim_period,
        "dim_process": dim_process,
        "dim_family": dim_family,
        "dim_characteristic": dim_characteristic,
        "dim_process_parameter": dim_process_parameter,
        "dim_machine": dim_machine,
        "dim_product": dim_product,
        "specification": specification,
    }


def build_routes(w: World, dims) -> pd.DataFrame:
    """(product, machine, weight): primary machine round robin, some products on a second one."""
    rng = w.rng("routes")
    m, p = dims["dim_machine"], dims["dim_product"]
    fam_proc = dict(zip(w.fams["family_id"], w.fams["process_id"], strict=True))
    sec_share = float(w.raw["machines"]["secondary_route_share"])
    sec_batch = float(w.raw["machines"]["secondary_batch_share"])
    rows = []
    for f in w.fams["family_id"]:
        machines = m.loc[m["process_id"] == fam_proc[f], "machine_id"].to_numpy()
        prods = p.loc[p["family_id"] == f, "product_id"].to_numpy()
        demand = rng.uniform(0.5, 1.5, size=len(prods))
        for i, (prod, dem) in enumerate(zip(prods, demand, strict=True)):
            primary = machines[i % len(machines)]
            if len(machines) > 1 and rng.random() < sec_share:
                second = rng.choice(machines[machines != primary])
                rows += [(prod, primary, dem * (1 - sec_batch)), (prod, second, dem * sec_batch)]
            else:
                rows.append((prod, primary, dem))
    return pd.DataFrame(rows, columns=["product_id", "machine_id", "weight"])


def build_streams(w: World, dims, routes: pd.DataFrame) -> pd.DataFrame:
    """In-control truth per product x characteristic x machine (gt_stream_truth)."""
    rng = w.rng("streams")
    pr = w.raw["process"]
    spec = dims["specification"].merge(dims["dim_product"][["product_id", "family_id"]])
    st = routes[["product_id", "machine_id"]].merge(spec, on="product_id")
    st = st.merge(w.chars[["characteristic_id", "distribution", "wear_sign"]])
    st = st.merge(dims["dim_machine"][["machine_id", "install_year"]])
    st = st.sort_values(["product_id", "machine_id", "characteristic_id"], ignore_index=True)
    n = len(st)
    mix = np.asarray(pr["cp_mixture"], dtype=float)
    comp = rng.choice(len(mix), size=n, p=mix[:, 0] / mix[:, 0].sum())
    cp = rng.uniform(mix[comp, 1], mix[comp, 2])
    age = st["install_year"].max() - st["install_year"]
    cp = np.maximum(0.6, cp - float(pr["machine_age_cp_penalty"]) * age.to_numpy())
    offset = rng.normal(0.0, float(pr["offset_sigma"]), size=n)
    shape = rng.uniform(*pr["lognormal_shape"], size=n)
    two = st["distribution"].to_numpy() == "normal"
    lsl, usl, tgt = st["lsl"].to_numpy(), st["usl"].to_numpy(), st["target"].to_numpy()
    sigma = np.where(two, (usl - lsl) / (6 * cp), shape)  # log sd for one-sided
    mean = np.where(two, tgt + offset * sigma, np.log(usl) - 3 * cp * shape)  # log mean
    cpk = np.where(two, cp - np.abs(offset) / 3, cp)  # one-sided: Cpu equivalent
    st["sigma"], st["mean"] = sigma, mean
    st["cp"], st["cpk"] = np.where(two, cp, np.nan), cpk
    # natural-unit sd (for gauge noise and recording errors) and tolerance width
    med = np.exp(np.where(two, 0.0, mean))
    sd_nat = np.where(two, sigma, med * np.exp(shape**2 / 2) * np.sqrt(np.exp(shape**2) - 1))
    st["sd_nat"] = sd_nat
    st["tol_width"] = np.where(two, usl - lsl, usl)
    st.insert(0, "stream", np.arange(n))
    return st


# ------------------------------------------------------------------------------ batches
def build_batches(w: World, dims, routes: pd.DataFrame) -> pd.DataFrame:
    rng = w.rng("batches")
    n_b = w.count("inspections")
    m = dims["dim_machine"]
    active = m[m["machine_id"].isin(routes["machine_id"])]
    per_m = split_counts(np.ones(len(active)), n_b, minimum=1)
    rate = dict(zip(w.procs["process_id"], w.procs["rate_per_hour"], strict=True))
    qlo, qhi = w.raw["batches"]["quantity"]
    out = []
    for (mid, pid), nb in zip(active[["machine_id", "process_id"]].to_numpy(), per_m, strict=True):
        r = routes[routes["machine_id"] == mid]
        prod = rng.choice(r["product_id"].to_numpy(), size=nb, p=r["weight"] / r["weight"].sum())
        qty = rng.integers(qlo, qhi + 1, size=nb)
        dur = np.round(qty / rate[pid] * HOUR).astype(np.int64)
        idle = w.horizon - 6 * HOUR - dur.sum()
        if idle <= 0:
            raise ValueError(f"machine {mid}: {nb} batches do not fit in the window")
        gaps = np.floor(rng.dirichlet(np.ones(nb + 1)) * idle).astype(np.int64)[:nb]
        start = np.cumsum(gaps) + np.r_[0, np.cumsum(dur)[:-1]]
        out.append(
            pd.DataFrame(
                {"machine_id": mid, "product_id": prod, "qty": qty, "start": start, "dur": dur}
            )
        )
    b = pd.concat(out, ignore_index=True)
    b["end"] = b["start"] + b["dur"]
    b["shift"] = shift_of(b["start"].to_numpy() % DAY)
    b = b.sort_values(["machine_id", "start"], ignore_index=True)
    b.insert(0, "k", np.arange(len(b)))
    return b


def process_parameters(w: World, b: pd.DataFrame, m: pd.DataFrame) -> pd.DataFrame:
    """Tool wear, coolant temperature, spindle speed and humidity at each batch."""
    rng = w.rng("parameters")
    env = w.raw["environment"]
    lo, hi = w.raw["process"]["tool_life_parts"]
    life = dict(zip(m["machine_id"], rng.integers(lo, hi + 1, size=len(m)), strict=True))
    wear = np.empty(len(b))
    for mid, idx in b.groupby("machine_id").indices.items():
        L = life[mid]
        cum = rng.integers(0, L) + np.r_[0, np.cumsum(b["qty"].to_numpy()[idx])[:-1]]
        wear[idx] = (cum % L) / L
    mid_t = (b["start"] + b["dur"] // 2).to_numpy()
    day = mid_t / DAY
    hour = (mid_t % DAY) / HOUR
    ct = env["coolant_temp"]
    machine_off = dict(zip(m["machine_id"], rng.normal(0, 0.5, size=len(m)), strict=True))
    temp = (
        ct["mean"]
        + ct["seasonal"] * seasonal(day)
        + ct["daily"] * np.sin(2 * np.pi * (hour - 9) / 24)
        + b["machine_id"].map(machine_off).to_numpy()
        + rng.normal(0, ct["noise"], size=len(b))
    )
    hm = env["humidity"]
    hum = hm["mean"] + hm["seasonal"] * seasonal(day) + rng.normal(0, hm["noise"], size=len(b))
    speed = 100 + rng.normal(0, env["spindle_speed_noise"], size=len(b))
    b = b.copy()
    b["wear"] = wear
    b["temp"] = np.clip(temp, 16.0, 26.0).round(1)
    b["hum"] = np.clip(hum, 20.0, 80.0).round(1)
    b["speed"] = np.clip(speed, 94.0, 106.0).round(1)
    b["wear_pct"] = (100 * wear).round(1)
    return b


# ------------------------------------------------------------------------------ calibration
def calibrations(w: World, m: pd.DataFrame, missed: dict[int, int]):
    """Scheduled gauge calibrations and the gauge bias per machine and day.

    missed: {machine_id: index of the scheduled calibration that is skipped}. The skipped one is
    done `overdue_days` late and the bias grows by `rate_per_day` (share of the tolerance width) a
    day from its due date. Returns (calibration rows, bias array [machine row, day], overdue spans).
    """
    rng = w.rng("calibration")
    cal = w.raw["calibration"]
    gb = w.raw["special_causes"]["gauge_bias"]
    iv, nd = int(cal["interval_days"]), w.n_days
    bias = np.zeros((len(m), nd + 1))
    rows, spans = [], []
    for i, mid in enumerate(m["machine_id"]):
        steps = rng.normal(0, cal["drift_per_day"], size=nd + 1)
        prev = -int(rng.integers(1, iv))  # last calibration before the window
        due, j = prev + iv, 0
        sign = rng.choice([-1.0, 1.0])
        level = 0.0
        events = []
        while due <= nd - 1:
            late = int(rng.integers(1, 6)) if rng.random() < 0.10 else -int(rng.integers(0, 8))
            done = due + late
            if missed.get(int(mid)) == j:
                done = due + int(gb["overdue_days"])
                spans.append((int(mid), due, min(done, nd)))
            events.append((due, done))
            due, j = done + iv, j + 1
        cal_days = {d for _, d in events if 0 <= d <= nd}
        span = [s for s in spans if s[0] == int(mid)]
        for d in range(nd + 1):
            level += steps[d]
            for _, s0, s1 in span:
                if s0 < d <= s1:
                    level += sign * gb["rate_per_day"]
            bias[i, d] = level
            if d in cal_days:
                level = 0.0
        for due_d, done in events:
            if done > nd - 1 or done < 0:
                continue
            found = bias[i, done]
            rows.append((int(mid), due_d, done, found))
    calib = pd.DataFrame(rows, columns=["machine_id", "due_day", "done_day", "as_found"])
    thr = float(cal["adjust_threshold"])
    calib["result"] = np.where(calib["as_found"].abs() > thr, "adjusted", "pass")
    return calib, bias, spans


# ------------------------------------------------------------------------------ generator
class QualityGenerator(DatasetGenerator):
    project = "06-sdl-quality"

    def generate(self, ctx: GenerationContext) -> GenerationResult:
        w = World(ctx)
        dims = build_dims(w)
        routes = build_routes(w, dims)
        streams = build_streams(w, dims, routes)
        b = build_batches(w, dims, routes)
        b = process_parameters(w, b, dims["dim_machine"])
        bs = batch_streams(b, streams)
        causes: list[dict] = []
        labels: list[pd.DataFrame] = []
        inject_stream_causes(w, b, bs, streams, causes, labels)
        missed = pick_missed_calibrations(w, dims["dim_machine"])
        calib, bias, spans = calibrations(w, dims["dim_machine"], missed)
        label_gauge_bias(w, b, spans, causes, labels)
        spike = inject_attribute_spikes(w, b, dims["dim_machine"], causes, labels)
        meas = measure(w, b, bs, streams, dims, bias)
        inject_recording_errors(w, b, meas, streams, causes, labels)
        defects, truth = make_defects(w, b, bs, streams, dims, spike)
        return finalize(w, dims, b, meas, defects, truth, calib, streams, causes, labels)


def batch_streams(b: pd.DataFrame, streams: pd.DataFrame) -> pd.DataFrame:
    """One row per batch and characteristic of its product, with the ordinal of the batch in its
    stream (its product x machine run order)."""
    bs = b[["k", "product_id", "machine_id", "start"]].merge(
        streams[["stream", "product_id", "machine_id", "characteristic_id"]],
        on=["product_id", "machine_id"],
    )
    bs = bs.sort_values(["stream", "start"], ignore_index=True)
    bs["ordinal"] = bs.groupby("stream").cumcount()
    bs["shift_sig"] = 0.0
    bs["var_factor"] = 1.0
    return bs


# ------------------------------------------------------------------------------ special causes
def _label(labels, batch_k, cause_id, cls, characteristic=None, subgroup=None) -> None:
    batch_k = np.atleast_1d(np.asarray(batch_k))
    labels.append(
        pd.DataFrame(
            {
                "batch_k": batch_k,
                "characteristic_id": characteristic if characteristic is not None else -1,
                "subgroup_no": subgroup if subgroup is not None else -1,
                "cause_k": cause_id,
                "cause_class": cls,
            }
        )
    )


def inject_stream_causes(w: World, b, bs, streams, causes, labels) -> None:
    """Mean shifts, drifts and variance increases on single streams, in Phase II."""
    sc = w.raw["special_causes"]
    t0 = w.sec(sc["start_after"])
    groups = {s: g.index.to_numpy() for s, g in bs.groupby("stream")}
    for cls, rng_name in (
        ("mean_shift", "causes_shift"),
        ("drift", "causes_drift"),
        ("variance_increase", "causes_variance"),
    ):
        rng = w.rng(rng_name)
        p = sc[cls]
        lo, hi = p["batches"]
        n = w.cause_count(cls)
        # eligible streams: enough Phase II batches for the longest duration
        elig = []
        for s, idx in groups.items():
            ph2 = idx[bs.loc[idx, "start"].to_numpy() >= t0]
            if len(ph2) >= lo + 2:
                elig.append((s, ph2))
        if not elig:
            continue
        for _ in range(n):
            s, ph2 = elig[int(rng.integers(len(elig)))]
            d = int(rng.integers(lo, min(hi, len(ph2) - 1) + 1))
            first = int(rng.integers(0, len(ph2) - d + 1))
            rows = ph2[first : first + d]
            sign = rng.choice([-1.0, 1.0])
            if cls == "mean_shift":
                size = rng.uniform(*p["size"])
                bs.loc[rows, "shift_sig"] += sign * size
                mag = sign * size
            elif cls == "drift":
                total = rng.uniform(*p["total"])
                bs.loc[rows, "shift_sig"] += sign * total * np.arange(1, d + 1) / d
                mag = sign * total
            else:
                f = rng.uniform(*p["factor"])
                bs.loc[rows, "var_factor"] *= f
                mag = f
            cid = len(causes)
            st = streams.loc[s]
            causes.append(
                {
                    "cause_k": cid,
                    "cause_class": cls,
                    "machine_id": int(st["machine_id"]),
                    "product_id": int(st["product_id"]),
                    "characteristic_id": int(st["characteristic_id"]),
                    "start": int(bs.loc[rows[0], "start"]),
                    "end": int(b.loc[bs.loc[rows[-1], "k"], "end"]),
                    "magnitude": float(mag),
                    "affects": "process",
                }
            )
            _label(labels, bs.loc[rows, "k"].to_numpy(), cid, cls, int(st["characteristic_id"]))


def pick_missed_calibrations(w: World, m: pd.DataFrame) -> dict[int, int]:
    """Machines whose first scheduled calibration after start_after (index 2 or later) is missed."""
    rng = w.rng("causes_gauge")
    n = min(w.cause_count("gauge_bias"), len(m))
    chosen = rng.choice(m["machine_id"].to_numpy(), size=n, replace=False)
    iv = int(w.raw["calibration"]["interval_days"])
    first = int(np.ceil(w.sec(w.raw["special_causes"]["start_after"]) / DAY / iv)) + 1
    last = max(first, int(w.n_days / iv) - 3)
    return {int(c): int(rng.integers(first, last + 1)) for c in chosen}


def label_gauge_bias(w: World, b, spans, causes, labels) -> None:
    rate = float(w.raw["special_causes"]["gauge_bias"]["rate_per_day"])
    for mid, d0, d1 in spans:
        cid = len(causes)
        causes.append(
            {
                "cause_k": cid,
                "cause_class": "gauge_bias",
                "machine_id": mid,
                "product_id": -1,
                "characteristic_id": -1,
                "start": d0 * DAY,
                "end": d1 * DAY,
                "magnitude": rate * (d1 - d0),
                "affects": "measurement",
            }
        )
        sel = (b["machine_id"] == mid) & (b["start"] >= d0 * DAY) & (b["start"] < d1 * DAY)
        _label(labels, b.loc[sel, "k"].to_numpy(), cid, "gauge_bias")


def inject_attribute_spikes(w: World, b, m, causes, labels) -> np.ndarray:
    """Machine-level spikes of one attribute defect mode. Returns a rate factor [batch, mode]."""
    rng = w.rng("causes_attribute")
    p = w.raw["special_causes"]["attribute_spike"]
    t0 = w.sec(w.raw["special_causes"]["start_after"])
    factor = np.ones((len(b), len(ATTRIBUTE_MODES)))
    machines = b["machine_id"].unique()
    for _ in range(w.cause_count("attribute_spike")):
        mid = int(rng.choice(machines))
        days = int(rng.integers(p["days"][0], p["days"][1] + 1))
        start = int(rng.integers(t0, w.horizon - days * DAY))
        mode = int(rng.integers(len(ATTRIBUTE_MODES)))
        f = float(rng.uniform(*p["factor"]))
        sel = (
            (b["machine_id"] == mid) & (b["start"] >= start) & (b["start"] < start + days * DAY)
        ).to_numpy()
        factor[sel, mode] *= f
        cid = len(causes)
        causes.append(
            {
                "cause_k": cid,
                "cause_class": "attribute_spike",
                "machine_id": mid,
                "product_id": -1,
                "characteristic_id": -1,
                "start": start,
                "end": start + days * DAY,
                "magnitude": f,
                "affects": f"attribute:{ATTRIBUTE_MODES[mode]}",
            }
        )
        _label(labels, b.loc[sel, "k"].to_numpy(), cid, "attribute_spike")
    return factor


# ------------------------------------------------------------------------------ measurements
def true_batch_params(w: World, b, bs, streams) -> tuple[np.ndarray, np.ndarray]:
    """True batch mean and sd per batch-stream row (log scale for one-sided characteristics)."""
    pr = w.raw["process"]
    rng = w.rng("batch_noise")
    st = streams.loc[bs["stream"].to_numpy()]
    bb = b.loc[bs["k"].to_numpy()]
    two = st["distribution"].to_numpy() == "normal"
    sig = st["sigma"].to_numpy()
    eff = (
        rng.normal(0.0, pr["batch_offset_sigma"], size=len(bs))
        + bs["shift_sig"].to_numpy()
        + np.where(
            two,
            st["wear_sign"].to_numpy() * pr["wear_effect_sigma"] * bb["wear"].to_numpy()
            + pr["thermal_effect_sigma"] * (bb["temp"].to_numpy() - 20.0),
            0.0,
        )
    )
    mu = st["mean"].to_numpy() + eff * sig
    sd = sig * bs["var_factor"].to_numpy()
    return mu, sd


def measure(w: World, b, bs, streams, dims, bias) -> pd.DataFrame:
    """Measurements by each characteristic's sampling plan."""
    rng = w.rng("measurements")
    mu, sd = true_batch_params(w, b, bs, streams)
    bs["mu"], bs["sd"] = mu, sd
    ch = w.chars.set_index("characteristic_id")
    n = ch.loc[bs["characteristic_id"], "subgroup_size"].to_numpy()
    k = ch.loc[bs["characteristic_id"], "subgroups_per_batch"].to_numpy()
    # subgroups
    sg_row = np.repeat(np.arange(len(bs)), k)
    sg_no = np.concatenate([np.arange(1, x + 1) for x in k]) if len(k) else np.array([], int)
    bb = b.set_index("k")
    start = bb.loc[bs["k"].to_numpy()[sg_row], "start"].to_numpy()
    dur = bb.loc[bs["k"].to_numpy()[sg_row], "dur"].to_numpy()
    sg_ts = start + ((sg_no - 0.5) / k[sg_row] * dur).astype(np.int64)
    # parts
    part_sg = np.repeat(np.arange(len(sg_row)), n[sg_row])
    sample_no = np.concatenate([np.arange(1, x + 1) for x in n[sg_row]])
    row = sg_row[part_sg]
    z = rng.standard_normal(len(row))
    st = streams.loc[bs["stream"].to_numpy()[row]]
    two = st["distribution"].to_numpy() == "normal"
    val = mu[row] + sd[row] * z
    part = np.where(two, val, np.exp(val))
    mrow = (
        dims["dim_machine"]
        .reset_index()
        .set_index("machine_id")
        .loc[bs["machine_id"].to_numpy()[row], "index"]
        .to_numpy()
    )
    ts = sg_ts[part_sg] + 30 * (sample_no - 1)
    day = np.clip(ts // DAY, 0, bias.shape[1] - 1)
    tolw = st["tol_width"].to_numpy()
    g = w.raw["process"]["gauge_repeatability"]
    measured = part + bias[mrow, day] * tolw + rng.normal(0.0, 1.0, len(row)) * g * tolw
    measured = np.where(two, measured, np.maximum(measured, 0.0))
    dec = ch.loc[bs["characteristic_id"].to_numpy()[row], "decimals"].to_numpy()
    measured = np.round(measured * 10.0**dec) / 10.0**dec
    return pd.DataFrame(
        {
            "batch_k": bs["k"].to_numpy()[row],
            "characteristic_id": bs["characteristic_id"].to_numpy()[row],
            "subgroup_no": sg_no[part_sg],
            "sample_no": sample_no,
            "ts": ts,
            "value": measured,
            "stream": bs["stream"].to_numpy()[row],
            "decimals": dec,
        }
    )


def inject_recording_errors(w: World, b, meas, streams, causes, labels) -> None:
    """One value of a subgroup typed wrongly (a slip of several sigma), in Phase II."""
    rng = w.rng("causes_recording")
    p = w.raw["special_causes"]["recording_error"]
    t0 = w.sec(w.raw["special_causes"]["start_after"])
    cand = np.flatnonzero(meas["ts"].to_numpy() >= t0)
    if not len(cand):
        return
    n = w.cause_count("recording_error")
    picks = rng.choice(cand, size=min(n, len(cand)), replace=False)
    for i in picks:
        r = meas.loc[i]
        st = streams.loc[int(r["stream"])]
        size = rng.uniform(*p["size"])
        sign = 1.0 if st["distribution"] != "normal" else rng.choice([-1.0, 1.0])
        d = int(r["decimals"])
        meas.loc[i, "value"] = round(float(r["value"]) + sign * size * st["sd_nat"], d)
        cid = len(causes)
        causes.append(
            {
                "cause_k": cid,
                "cause_class": "recording_error",
                "machine_id": int(st["machine_id"]),
                "product_id": int(st["product_id"]),
                "characteristic_id": int(st["characteristic_id"]),
                "start": int(r["ts"]),
                "end": int(r["ts"]),
                "magnitude": float(sign * size),
                "affects": "measurement",
            }
        )
        _label(
            labels,
            int(r["batch_k"]),
            cid,
            "recording_error",
            int(r["characteristic_id"]),
            int(r["subgroup_no"]),
        )


# ------------------------------------------------------------------------------ defects
def make_defects(w: World, b, bs, streams, dims, spike):
    """Defect events at final inspection and customer returns, and the true defective units."""
    rng = w.rng("defects")
    raw = w.raw
    qty = b["qty"].to_numpy()
    n_b = len(b)
    true_def = np.zeros(n_b, dtype=np.int64)
    escaped = np.zeros(n_b, dtype=np.int64)
    ev = []  # (batch_k, mode, characteristic_id, detected, escaped)
    # dimensional, per batch x characteristic, from the true batch distribution
    st = streams.loc[bs["stream"].to_numpy()]
    p = out_of_spec_prob(
        st["distribution"].to_numpy(),
        bs["mu"].to_numpy(),
        bs["sd"].to_numpy(),
        st["lsl"].to_numpy(),
        st["usl"].to_numpy(),
    )
    bk = bs["k"].to_numpy()
    d = rng.binomial(qty[bk], p)
    det = rng.binomial(d, w.modes["dimensional"]["detection"])
    np.add.at(true_def, bk, d)
    np.add.at(escaped, bk, d - det)
    hit = d > 0
    ev.append(
        pd.DataFrame(
            {
                "batch_k": bk[hit],
                "mode": "dimensional",
                "characteristic_id": bs["characteristic_id"].to_numpy()[hit],
                "detected": det[hit],
                "escaped": (d - det)[hit],
            }
        )
    )
    # attribute modes
    age = (
        dims["dim_machine"]["install_year"].max() - dims["dim_machine"]["install_year"]
    ).to_numpy()
    age_of = dict(zip(dims["dim_machine"]["machine_id"], age, strict=True))
    night = np.where(b["shift"].to_numpy() == "C", raw["night_shift_factor"], 1.0)
    for j, mode in enumerate(ATTRIBUTE_MODES):
        mp = w.modes[mode]
        rate = mp["base_rate"] * night * spike[:, j]
        if "wear_factor" in mp:
            rate = rate * mp["wear_factor"] ** (2 * b["wear"].to_numpy() - 1)
        if "age_factor" in mp:
            rate = rate * (1 + mp["age_factor"] * b["machine_id"].map(age_of).to_numpy())
        if "humidity_factor" in mp:
            rate = rate * np.exp(mp["humidity_factor"] * (b["hum"].to_numpy() - 48.0))
        occ = rng.random(n_b) < np.minimum(rate, 0.95)
        a = mp["units_mean"] * mp["units_k"]
        share = rng.beta(a, mp["units_k"] - a, size=n_b)
        dd = np.where(occ, np.maximum(1, np.round(share * qty)), 0).astype(np.int64)
        det = rng.binomial(dd, mp["detection"])
        true_def += dd
        escaped += dd - det
        hit = dd > 0
        ev.append(
            pd.DataFrame(
                {
                    "batch_k": b["k"].to_numpy()[hit],
                    "mode": mode,
                    "characteristic_id": -1,
                    "detected": det[hit],
                    "escaped": (dd - det)[hit],
                }
            )
        )
    ev = pd.concat(ev, ignore_index=True)
    # final inspection events
    bb = b.set_index("k")
    rng_c = w.rng("customer")
    insp_lag = rng_c.integers(HOUR // 2, 4 * HOUR, size=n_b)
    b["insp"] = b["end"].to_numpy() + insp_lag
    fin = ev[ev["detected"] > 0].copy()
    rw_share = fin["mode"].map({m: v["rework_share"] for m, v in w.modes.items()}).to_numpy()
    fin["units"] = fin["detected"]
    fin["reworked"] = rng.binomial(fin["units"].to_numpy(), rw_share)
    fin["scrapped"] = fin["units"] - fin["reworked"]
    fin["returned"] = 0
    fin["stage"] = "final_inspection"
    fin["ts"] = b.set_index("k").loc[fin["batch_k"], "insp"].to_numpy()
    # customer returns: reported share of the escaped units, weeks after the batch
    cus = ev[ev["escaped"] > 0].copy()
    cus["units"] = rng_c.binomial(cus["escaped"].to_numpy(), raw["customer_reported_share"])
    lo, hi = raw["customer_lag_days"]
    cus["ts"] = bb.loc[cus["batch_k"], "end"].to_numpy() + rng_c.integers(
        lo * DAY, hi * DAY, size=len(cus)
    )
    reported = (cus["units"] > 0) & (cus["ts"] < w.horizon)
    unreported = escaped.copy()
    np.add.at(unreported, cus.loc[reported, "batch_k"].to_numpy(), -cus.loc[reported, "units"])
    cus = cus[reported].copy()
    cus["reworked"], cus["scrapped"] = 0, 0
    cus["returned"] = cus["units"]
    cus["stage"] = "customer"
    defects = pd.concat([fin, cus], ignore_index=True)
    # root cause recorded by the quality engineer
    rng_r = w.rng("root_cause")
    causes = np.asarray(raw["root_causes"])
    probs = raw["root_cause_probabilities"]
    rc = np.empty(len(defects), dtype=object)
    for mode, idx in defects.groupby("mode").indices.items():
        rc[idx] = rng_r.choice(causes, size=len(idx), p=probs[mode])
    defects["root_cause"] = rc
    truth = pd.DataFrame(
        {
            "batch_k": b["k"].to_numpy(),
            "true_defective_units": true_def,
            "escaped_units": escaped,
            "unreported_escapes": unreported,
        }
    )
    return defects, truth


# ------------------------------------------------------------------------------ finalize
def finalize(w: World, dims, b, meas, defects, truth, calib, streams, causes, labels):
    rng = w.rng("ids")
    t0 = np.datetime64(w.start.to_datetime64(), "s")

    def ts(sec) -> pd.Series:
        return pd.Series(t0 + np.asarray(sec, dtype=np.int64).astype("timedelta64[s]"))

    batch_id = remap(b, rng, ["start"])
    bmap = b["k"].map(batch_id)
    production_batch = pd.DataFrame(
        {
            "batch_id": bmap,
            "product_id": b["product_id"].astype(int),
            "machine_id": b["machine_id"].astype(int),
            "shift": b["shift"],
            "start_ts": ts(b["start"]),
            "end_ts": ts(b["end"]),
            "quantity_produced": b["qty"].astype(int),
        }
    ).sort_values("batch_id", ignore_index=True)

    pp = []
    for pid, col in ((1, "temp"), (2, "speed"), (3, "wear_pct"), (4, "hum")):
        pp.append(pd.DataFrame({"batch_id": bmap, "parameter_id": pid, "value": b[col]}))
    parameter_reading = (
        pd.concat(pp, ignore_index=True)
        .sort_values(["batch_id", "parameter_id"], ignore_index=True)
        .astype({"batch_id": int, "parameter_id": int})
    )

    # inspections: one final inspection per batch
    det = defects[defects["stage"] == "final_inspection"].groupby("batch_k")["units"].sum()
    insp = pd.DataFrame({"k": b["k"], "insp": b["insp"], "batch_k": b["k"], "qty": b["qty"]})
    insp_id = remap(insp, rng, ["insp"])
    units_def = b["k"].map(det).fillna(0).astype(int)
    inspection = pd.DataFrame(
        {
            "inspection_id": b["k"].map(insp_id),
            "batch_id": bmap,
            "inspection_type": "final",
            "inspection_ts": ts(b["insp"]),
            "units_inspected": b["qty"].astype(int),
            "units_defective": units_def,
            "units_passed": (b["qty"] - units_def).astype(int),
        }
    ).sort_values("inspection_id", ignore_index=True)

    meas = meas.reset_index(drop=True)
    meas["k"] = np.arange(len(meas))
    meas_id = remap(meas[["k", "ts"]], rng, ["ts"])
    measurement = pd.DataFrame(
        {
            "measurement_id": meas["k"].map(meas_id),
            "batch_id": meas["batch_k"].map(batch_id),
            "characteristic_id": meas["characteristic_id"].astype(int),
            "subgroup_no": meas["subgroup_no"].astype(int),
            "sample_no": meas["sample_no"].astype(int),
            "measured_ts": ts(meas["ts"]),
            "value": meas["value"].astype(float),
        }
    ).sort_values("measurement_id", ignore_index=True)

    defects = defects.reset_index(drop=True)
    defects["k"] = np.arange(len(defects))
    def_id = remap(defects[["k", "ts"]], rng, ["ts"])
    defect_event = pd.DataFrame(
        {
            "defect_id": defects["k"].map(def_id),
            "batch_id": defects["batch_k"].map(batch_id),
            "inspection_id": np.where(
                defects["stage"] == "final_inspection", defects["batch_k"].map(insp_id), np.nan
            ),
            "characteristic_id": defects["characteristic_id"].replace(-1, np.nan),
            "defect_type": defects["mode"],
            "root_cause": defects["root_cause"],
            "detected_stage": defects["stage"],
            "detected_ts": ts(defects["ts"]),
            "units_affected": defects["units"].astype(int),
            "units_scrapped": defects["scrapped"].astype(int),
            "units_reworked": defects["reworked"].astype(int),
            "units_returned": defects["returned"].astype(int),
        }
    )
    defect_event = defect_event.astype({"inspection_id": "Int64", "characteristic_id": "Int64"})
    defect_event = defect_event.sort_values("defect_id", ignore_index=True)

    calib = calib.sort_values(["done_day", "machine_id"], ignore_index=True)
    calib["k"] = np.arange(len(calib))
    cal_id = remap(calib, rng, ["done_day"])
    calibration_event = pd.DataFrame(
        {
            "calibration_id": calib["k"].map(cal_id),
            "machine_id": calib["machine_id"].astype(int),
            "due_date": pd.to_datetime(w.start + pd.to_timedelta(calib["due_day"], unit="D")),
            "calibration_date": pd.to_datetime(
                w.start + pd.to_timedelta(calib["done_day"], unit="D")
            ),
            "as_found_error_pct": (100 * calib["as_found"]).round(2),
            "result": calib["result"],
        }
    ).sort_values("calibration_id", ignore_index=True)

    # ground truth
    cz = pd.DataFrame(causes)
    cause_id = remap(cz.assign(start=cz["start"]), rng, ["start", "cause_class"], key="cause_k")
    gt_special_cause = pd.DataFrame(
        {
            "cause_id": cz["cause_k"].map(cause_id),
            "cause_class": cz["cause_class"],
            "machine_id": cz["machine_id"].astype(int),
            "product_id": cz["product_id"].replace(-1, np.nan).astype("Int64"),
            "characteristic_id": cz["characteristic_id"].replace(-1, np.nan).astype("Int64"),
            "start_ts": ts(cz["start"]),
            "end_ts": ts(cz["end"]),
            "magnitude": cz["magnitude"].round(4),
            "affects": cz["affects"],
        }
    ).sort_values("cause_id", ignore_index=True)
    lab = pd.concat(labels, ignore_index=True)
    gt_batch_label = (
        pd.DataFrame(
            {
                "batch_id": lab["batch_k"].map(batch_id).astype(int),
                "characteristic_id": lab["characteristic_id"].replace(-1, np.nan).astype("Int64"),
                "subgroup_no": lab["subgroup_no"].replace(-1, np.nan).astype("Int64"),
                "cause_id": lab["cause_k"].map(cause_id).astype(int),
                "cause_class": lab["cause_class"],
            }
        )
        .drop_duplicates()
        .sort_values(["batch_id", "cause_id"], ignore_index=True)
    )
    gt_stream_truth = pd.DataFrame(
        {
            "product_id": streams["product_id"].astype(int),
            "characteristic_id": streams["characteristic_id"].astype(int),
            "machine_id": streams["machine_id"].astype(int),
            "distribution": streams["distribution"],
            "true_mean": np.where(
                streams["distribution"] == "normal", streams["mean"], np.exp(streams["mean"])
            ),
            "true_sigma": streams["sigma"],
            "true_cp": streams["cp"],
            "true_cpk": streams["cpk"],
        }
    )
    gt_batch_truth = pd.DataFrame(
        {
            "batch_id": truth["batch_k"].map(batch_id).astype(int),
            "true_defective_units": truth["true_defective_units"].astype(int),
            "escaped_units": truth["escaped_units"].astype(int),
            "unreported_escapes": truth["unreported_escapes"].astype(int),
        }
    ).sort_values("batch_id", ignore_index=True)
    pr = w.raw["process"]
    mp = w.modes
    gt_parameter_effect = pd.DataFrame(
        [
            (1, "mean of two-sided characteristics", "sigma per degC", pr["thermal_effect_sigma"]),
            (2, "none", "", 0.0),
            (
                3,
                "mean of wear-sensitive characteristics",
                "sigma at 100% wear",
                pr["wear_effect_sigma"],
            ),
            (3, "burr rate", "rate factor from 0% to 100% wear", mp["burr"]["wear_factor"] ** 2),
            (
                4,
                "contamination rate",
                "log rate per humidity pct",
                mp["contamination"]["humidity_factor"],
            ),
        ],
        columns=["parameter_id", "outcome", "unit", "effect"],
    )
    tables = {
        **dims,
        "production_batch": production_batch,
        "parameter_reading": parameter_reading,
        "measurement": measurement,
        "inspection": inspection,
        "defect_event": defect_event,
        "calibration_event": calibration_event,
    }
    return GenerationResult(
        tables=tables,
        ground_truth={
            "gt_special_cause": gt_special_cause,
            "gt_batch_label": gt_batch_label,
            "gt_stream_truth": gt_stream_truth,
            "gt_batch_truth": gt_batch_truth,
            "gt_parameter_effect": gt_parameter_effect,
        },
    )

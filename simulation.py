
import os
import numpy as np
import pandas as pd
import simpy
from baseline import SERVICES, ARRIVALS_3H

TARGET = 10          # minutes
DAYS = 200           # days measured in each run
WARMUP = 7           # first days are ignored (the ER starts empty)
RUNS = 20            # number of repeated runs
SHIFTS = [(0, 360), (360, 720), (720, 1440)]   # minutes after 08:00: morning, afternoon, night

PLANS = {            # (morning, afternoon, night)
    "Baseline / IP (1-1-1)": (1, 1, 1),
    "10-30% margin (2-1-1)": (2, 1, 1),
    "Minimum 2 nurses (2-2-2)": (2, 2, 2),
    "Poisson 95th (3-2-2)": (3, 2, 2),
}


def care_time(rng):
    """Nursing minutes for one patient: each task is needed with the paper's percentage."""
    return sum(t for _, t, p in SERVICES if rng.random() < p / 100)


def make_patients(rng):
    """List of (arrival minute, care minutes) for all days."""
    patients = []
    for day in range(WARMUP + DAYS):
        for period, average in enumerate(ARRIVALS_3H):
            start = day * 1440 + period * 180
            for _ in range(rng.poisson(average)):
                patients.append((start + rng.random() * 180, care_time(rng)))
    return sorted(patients)


def off_periods(plan, nurse):
    """Time intervals when nurse number `nurse` (0, 1, 2) is not on duty."""
    periods = []
    for day in range(WARMUP + DAYS):
        for (start, end), on_duty in zip(SHIFTS, plan):
            if nurse >= on_duty:
                s, e = day * 1440 + start, day * 1440 + end
                if periods and periods[-1][1] == s:
                    periods[-1][1] = e            # join two off shifts in a row
                else:
                    periods.append([s, e])
    return periods


def off_duty(env, nurses, start, end):
    """Remove one nurse from start to end. A busy nurse finishes the patient first."""
    yield env.timeout(start)
    with nurses.request(priority=0) as request:   # priority 0 goes before patients
        yield request
        if env.now < end:
            yield env.timeout(end - env.now)


def patient(env, nurses, arrival, care, records):
    yield env.timeout(arrival)
    with nurses.request(priority=1) as request:
        yield request                             # wait for a free nurse
        records.append((arrival, env.now - arrival))
        yield env.timeout(care)


def run_once(plan, seed):
    rng = np.random.default_rng(seed)             # same seed = same patients for every plan
    patients = make_patients(rng)
    env = simpy.Environment()
    nurses = simpy.PriorityResource(env, capacity=max(plan))
    for nurse in range(max(plan)):
        for start, end in off_periods(plan, nurse):
            env.process(off_duty(env, nurses, start, end))
    records = []
    for arrival, care in patients:
        env.process(patient(env, nurses, arrival, care, records))
    env.run()

    first, last = WARMUP * 1440, (WARMUP + DAYS) * 1440
    arrival, wait = np.array([r for r in records if first <= r[0] < last]).T
    busy = sum(c for a, c in patients if first <= a < last)
    nurse_minutes = sum(n * (e - s) for n, (s, e) in zip(plan, SHIFTS)) * DAYS
    result = {"Mean wait (min)": wait.mean(),
              "Within 10 min (%)": 100 * (wait <= TARGET).mean(),
              "Utilization (%)": 100 * busy / nurse_minutes}
    for name, (s, e) in zip(["Morning", "Afternoon", "Night"], SHIFTS):
        in_shift = (arrival % 1440 >= s) & (arrival % 1440 < e)
        result[f"{name} within 10 (%)"] = 100 * (wait[in_shift] <= TARGET).mean()
    return result


if __name__ == "__main__":
    os.makedirs("results", exist_ok=True)
    rows = []
    for name, plan in PLANS.items():
        runs = pd.DataFrame([run_once(plan, seed) for seed in range(RUNS)])
        hours = sum(n * (e - s) for n, (s, e) in zip(plan, SHIFTS)) / 60
        rows.append({"Plan": name, "Nurses/day": sum(plan), "Nurse-hours/day": int(hours),
                     **runs.mean().round(1).to_dict()})
    table = pd.DataFrame(rows)
    print(table.T.to_string(header=False))
    table.to_csv("results/simulation.csv", index=False)

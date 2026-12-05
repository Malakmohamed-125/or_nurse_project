
 
import os
import numpy as np
import pandas as pd
import simpy
from simulation import (TARGET, DAYS, WARMUP, RUNS, SHIFTS, PLANS,
                        make_patients, off_periods, off_duty)
 
URGENT_SHARE = 0.30      # ASSUMED share of urgent patients
PRIORITY = {"urgent": 1, "non-urgent": 2}
 
 
def patient(env, nurses, arrival, care, kind, triage, records):
    yield env.timeout(arrival)
    priority = PRIORITY[kind] if triage else 1   # FIFO: everybody equal
    with nurses.request(priority=priority) as request:
        yield request                            # wait for a free nurse
        records.append((arrival, kind, env.now - arrival))
        yield env.timeout(care)
 
 
def run_once(plan, seed, triage):
    rng = np.random.default_rng(seed)            # same patients as simulation.py
    patients = make_patients(rng)
    labels = np.random.default_rng([seed, 99])   # separate stream for urgent / non-urgent
    kinds = np.where(labels.random(len(patients)) < URGENT_SHARE, "urgent", "non-urgent")
 
    env = simpy.Environment()
    nurses = simpy.PriorityResource(env, capacity=max(plan))
    for nurse in range(max(plan)):
        for start, end in off_periods(plan, nurse):
            env.process(off_duty(env, nurses, start, end))
    records = []
    for (arrival, care), kind in zip(patients, kinds):
        env.process(patient(env, nurses, arrival, care, kind, triage, records))
    env.run()
 
    first, last = WARMUP * 1440, (WARMUP + DAYS) * 1440
    data = pd.DataFrame(records, columns=["arrival", "kind", "wait"])
    data = data[(data.arrival >= first) & (data.arrival < last)]
    result = {}
    for name, group in [("All", data)] + [(k, data[data.kind == k]) for k in PRIORITY]:
        result[(name, "Mean wait (min)")] = group.wait.mean()
        result[(name, "95th pct wait (min)")] = group.wait.quantile(0.95)
        result[(name, "Within 10 min (%)")] = 100 * (group.wait <= TARGET).mean()
    return result
 
 
if __name__ == "__main__":
    os.makedirs("results", exist_ok=True)
    rows = []
    for plan_name, plan in PLANS.items():
        for rule, triage in [("FIFO", False), ("Triage", True)]:
            runs = pd.DataFrame([run_once(plan, seed, triage) for seed in range(RUNS)])
            for (group, measure), value in runs.mean().items():
                rows.append({"Plan": plan_name, "Rule": rule, "Patients": group,
                             "Measure": measure, "Value": round(value, 1)})
    long = pd.DataFrame(rows)
    table = long.pivot_table(index=["Plan", "Patients", "Measure"], columns="Rule",
                             values="Value", sort=False).reset_index()
    table["Change"] = (table["Triage"] - table["FIFO"]).round(1)
    print(f"Assumed urgent share: {URGENT_SHARE:.0%}  |  {RUNS} runs x {DAYS} days\n")
    print(table.to_string(index=False))
    table.to_csv("results/triage.csv", index=False)
 
# baseline.py  -  Reproduction of Bayati et al. (2014), J Health Man & Info 1(2):41-45
import math
import os
import pandas as pd
import pulp

# ---------- Data from the paper ----------
# Table 3: (service, avg time in min, % of ER patients receiving it)
SERVICES = [
    ("Taking ECG", 7, 70), ("Injecting drug, IV", 8, 100), ("Oral drug", 6.5, 64),
    ("Blood samples + follow-up", 8.5, 82), ("Vital signs", 4, 100), ("Putting oxygen", 2, 47),
    ("Prep for chest X-ray", 3.5, 42), ("Chest lead for cardiac monitor", 3, 23),
    ("IM injection", 5, 3), ("Work for patient transfer", 24, 90),
    ("Inform doctor for visit", 3, 100), ("Patient history", 9, 100),
    ("Complete patient records", 11, 100), ("Write profile in statistics notebook", 2, 100),
    ("Nursing note", 7.5, 100), ("Replace bed sheets", 4, 100),
    ("Separate device and serum", 6, 100), ("Check devices/narcotics/laryngoscope", 7, 100),
    ("Oral training + pamphlet", 7, 100),
]
PERIODS = ["8-11", "11-14", "14-17", "17-20", "20-23", "23-2", "2-5", "5-8"]
ARRIVALS_3H = [1.32, 1.56, 0.96, 1.16, 0.88, 1.16, 0.52, 0.48]   # Table 4, avg patients per period
PAPER_NEED = [0.81, 0.96, 0.59, 0.73, 0.55, 0.73, 0.33, 0.30]    # Table 4, nurses needed per hour
PAPER_X = {"x1": 0.96, "x3": 0.73, "x5": 0.73}                   # Table 5
PAPER_Z = 2.42

# ---------- Step 1: workload and demand ----------
def workload_per_patient():
    """Nursing minutes per ER patient = sum(time * share)."""
    return sum(t * p / 100 for _, t, p in SERVICES)

def recompute_need(arrivals_3h, minutes_per_patient):
    """Nurses needed per hour in each period."""
    return [(a / 3) * minutes_per_patient / 60 for a in arrivals_3h]

# ---------- Step 2: the paper's LP ----------
def solve_staffing(need):
    """
    Original model from Bayati et al. (2014): continuous LP.
    x[0..7] = nurses whose shift starts at 8, 11, 14, 17, 20, 23, 2, 5.
    The hospital's fixed shifts mean only x1, x3, x5 can be non-zero.
    """
    if len(need) != 8:
        raise ValueError("need must contain exactly 8 values.")

    m = pulp.LpProblem("ER_staffing_baseline", pulp.LpMinimize)
    x = [pulp.LpVariable(f"x{i+1}", lowBound=0) for i in range(8)]

    m += pulp.lpSum(x)

    cover = [x[0], x[0] + x[1], x[2], x[2] + x[3],
             x[4], x[4] + x[5], x[4] + x[5] + x[6], x[4] + x[5] + x[6] + x[7]]
    for t in range(8):
        m += cover[t] >= need[t]

    for i in (1, 3, 5, 6, 7):          # x2, x4, x6, x7, x8 = 0 in the paper
        m += x[i] == 0

    m.solve(pulp.PULP_CBC_CMD(msg=0))
    if pulp.LpStatus[m.status] != "Optimal":
        raise RuntimeError(f"Optimization failed: {pulp.LpStatus[m.status]}")

    return {v.name: v.varValue for v in x}, pulp.value(m.objective)

if __name__ == "__main__":
    os.makedirs("results", exist_ok=True)

    # 1) Check the demand calculation against Table 4
    wl = workload_per_patient()
    mine = recompute_need(ARRIVALS_3H, wl)
    check = pd.DataFrame({"Period": PERIODS, "Arrivals/3h": ARRIVALS_3H,
                          "Need (paper)": PAPER_NEED,
                          "Need (recomputed)": [round(v, 2) for v in mine]})
    check["Diff"] = (check["Need (recomputed)"] - check["Need (paper)"]).round(2)
    print(f"Workload per patient: {wl:.2f} min\n")
    print(check.to_string(index=False))
    check.to_csv("results/table4_check.csv", index=False)

    # 2) Solve the baseline LP with the paper's Table 4 values
    sol, z = solve_staffing(PAPER_NEED)
    print(f"\nBaseline LP (paper's Table 4): Z = {z:.2f} (paper: {PAPER_Z})")
    print({k: round(v, 2) for k, v in sol.items() if v > 0}, "paper:", PAPER_X)

    # 3) Same LP with your recomputed demand
    sol2, z2 = solve_staffing(mine)
    print(f"Baseline LP (recomputed demand): Z = {z2:.2f}")

    # 4) Rounding as the paper does: per shift = ceil, per day = sum
    per_shift = {k: math.ceil(v - 1e-9) for k, v in sol.items() if v > 0}
    print("Rounded per shift:", per_shift, "-> per day:", sum(per_shift.values()))

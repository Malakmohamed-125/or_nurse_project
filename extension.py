# extension.py - integer staffing, demand safety margin, sensitivity analysis
import math, os
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.stats import poisson
from baseline import PERIODS, ARRIVALS_3H, PAPER_NEED, PAPER_Z, solve_staffing
import pulp

os.makedirs("results", exist_ok=True)
os.makedirs("figures", exist_ok=True)

def solve_staffing_extended(need, integer=False, fixed_zero=(1, 3, 5, 6, 7)):
    """
    Extended model: same structure as the baseline, plus
    - integer staffing (integer=True)
    With integer=False, min_on_duty=0 it reproduces the baseline exactly.
    """
    if len(need) != 8:
        raise ValueError("need must contain exactly 8 values.")
    if any(n < 0 for n in need):
        raise ValueError("Demand values cannot be negative.")
    if any(i not in range(8) for i in fixed_zero):
        raise ValueError("fixed_zero must contain indices from 0 to 7.")

    cat = "Integer" if integer else "Continuous"
    m = pulp.LpProblem("ER_staffing_extended", pulp.LpMinimize)
    x = [pulp.LpVariable(f"x{i+1}", lowBound=0, cat=cat) for i in range(8)]

    m += pulp.lpSum(x)

    cover = [x[0], x[0] + x[1], x[2], x[2] + x[3],
             x[4], x[4] + x[5], x[4] + x[5] + x[6], x[4] + x[5] + x[6] + x[7]]
    for t in range(8):
        m += cover[t] >= need[t]

    for i in fixed_zero:
        m += x[i] == 0

    m.solve(pulp.PULP_CBC_CMD(msg=0))
    if pulp.LpStatus[m.status] != "Optimal":
        raise RuntimeError(f"Optimization failed: {pulp.LpStatus[m.status]}")

    solution = {
        v.name: int(round(v.varValue)) if integer else v.varValue
        for v in x
    }
    objective = sum(solution.values())
    return solution, objective

# ---------- Validate extended model against baseline ----------
base_sol, z_base = solve_staffing(PAPER_NEED)

ext_sol, z_ext = solve_staffing_extended(
    PAPER_NEED,
    integer=False
)

assert round(z_base, 2) == PAPER_Z, \
    "Baseline does not reproduce the paper's Z"

assert abs(z_ext - z_base) < 1e-9, \
    "Extended model objective differs from baseline"

for key in base_sol:
    assert abs(base_sol[key] - ext_sol[key]) < 1e-9, \
        f"{key} differs between models"

print("Validation passed: extended model reproduces baseline.")

def cover_from(x):
    g = lambda i: x[f"x{i}"]
    return [g(1), g(1)+g(2), g(3), g(3)+g(4), g(5), g(5)+g(6), g(5)+g(6)+g(7), g(5)+g(6)+g(7)+g(8)]

def summarize(label, need, integer, ceil_after=False,  actual_need=None):
    x, z = solve_staffing_extended(need, integer=integer)
    if ceil_after:
        x = {k: math.ceil(v - 1e-9) for k, v in x.items()}
        z = sum(x.values())
    cov = cover_from(x)
    workload = actual_need if actual_need is not None else need   # real workload, not the planning target
    util = sum(n / c for n, c in zip(workload, cov)) / 8       # average utilization over 8 periods
    return {"Scenario": label, "Morning": round(x["x1"], 2), "Afternoon": round(x["x3"], 2),
            "Night": round(x["x5"], 2), "Total/day": round(z, 2), "Avg utilization": round(util, 2)}

def scaled(k):          return [n * k for n in PAPER_NEED]
def with_margin(m):     return [n * (1 + m) for n in PAPER_NEED]
def with_poisson(q):    # scale the paper's need by (q-quantile arrivals / mean arrivals); Poisson assumption
    return [n * poisson.ppf(q, a) / a for n, a in zip(PAPER_NEED, ARRIVALS_3H)]

# ---- Experiment 1: LP vs LP+round vs IP vs IP + safety rule (mean demand)
exp1 = pd.DataFrame([
    summarize("Baseline LP (fractional)", PAPER_NEED, False),
    summarize("Baseline LP, rounded up", PAPER_NEED, False, ceil_after=True),
    summarize("Integer program (IP)", PAPER_NEED, True),
])
print(exp1.to_string(index=False)); exp1.to_csv("results/exp1_methods.csv", index=False)

# ---- Experiment 2: demand safety margin
rows = [summarize("IP, mean demand", PAPER_NEED, True)]
for m in (0.10, 0.20, 0.30, 0.50):
    rows.append(summarize(f"IP, +{int(m*100)}% margin", with_margin(m), True, actual_need=PAPER_NEED))
for q in (0.80, 0.90, 0.95):
    rows.append(summarize(f"IP, Poisson {int(q*100)}th pct", with_poisson(q), True, actual_need=PAPER_NEED))
exp2 = pd.DataFrame(rows)
print("\n", exp2.to_string(index=False)); exp2.to_csv("results/exp2_margin.csv", index=False)

# ---- Experiment 3: sensitivity to demand multiplier
# (also covers service-time changes, since need = arrivals x workload per patient)
ks = [round(0.5 + 0.1 * i, 1) for i in range(26)]            # 0.5 ... 3.0
sens = pd.DataFrame({
    "k": ks,
    "Baseline LP (fractional)": [solve_staffing_extended(scaled(k))[1] for k in ks],
    "IP": [solve_staffing_extended(scaled(k), integer=True)[1] for k in ks],
    "IP + 20% margin": [solve_staffing_extended([n * 1.2 for n in scaled(k)], integer=True)[1] for k in ks],
})
sens.to_csv("results/exp3_sensitivity.csv", index=False)
print("\n", sens.to_string(index=False))

plt.figure(figsize=(8, 5))
plt.plot(sens["k"], sens["Baseline LP (fractional)"], label="Baseline LP (fractional)", linestyle="--")
for c in ("IP", "IP + 20% margin"):
    plt.step(sens["k"], sens[c], where="post", label=c)
plt.xlabel("Demand multiplier (1.0 = paper's average demand)")
plt.ylabel("Nurses needed per day")
plt.title("Sensitivity of staffing to demand")
plt.grid(alpha=.3); plt.legend(); plt.tight_layout()
plt.savefig("figures/sensitivity.png", dpi=200)

# ---- Breakpoints: demand multiplier at which each shift needs a 2nd nurse
shift_peak = {"Morning (8-14)": max(PAPER_NEED[0:2]), "Afternoon (14-20)": max(PAPER_NEED[2:4]),
              "Night (20-8)": max(PAPER_NEED[4:8])}
bp = pd.DataFrame({"Shift": list(shift_peak), "Peak need": list(shift_peak.values()),
                   "Demand x at which 1 nurse stops being enough": [round(1 / v, 2) for v in shift_peak.values()]})
print("\n", bp.to_string(index=False)); bp.to_csv("results/breakpoints.csv", index=False)

# ---- Figure: demand vs staffing per period (mean vs 90th percentile demand)
x_ip, _ = solve_staffing_extended(PAPER_NEED, integer=True)
x_p90, _ = solve_staffing_extended(with_poisson(0.90), integer=True)
plt.figure(figsize=(8, 5))
plt.plot(PERIODS, PAPER_NEED, marker="o", label="Mean demand (nurses needed)")
plt.plot(PERIODS, with_poisson(0.90), marker="o", label="90th percentile demand")
plt.step(PERIODS, cover_from(x_ip), where="mid", label="IP staffing (mean demand)")
plt.step(PERIODS, cover_from(x_p90), where="mid", label="IP staffing (90th pct demand)")
plt.xlabel("Period"); plt.ylabel("Nurses"); plt.title("Demand vs. nurses on duty")
plt.grid(alpha=.3); plt.legend(); plt.tight_layout()
plt.savefig("figures/demand_vs_staffing.png", dpi=200)
print("\nSaved tables to results/ and figures to figures/")
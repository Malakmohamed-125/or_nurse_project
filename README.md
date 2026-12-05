# Running and Testing

## Results folder

### 1. breakpoints.csv

![breakpoints](images/breakpoints.png)

### 2. exp1_methods.csv

![exp1_methods](images/exp1_methods.png)

### 3. exp2_margin.csv

![exp2_margin](images/exp2_margin.png)

### 4. exp3_sensitivity.csv

![exp3_sensitivity_1](images/exp3_sensitivity_1.png)

![exp3_sensitivity_2](images/exp3_sensitivity_2.png)

### 5. table4_check.csv

![table4_check](images/table4_check.png)

### 6. simulation.csv

![simulation_1](images/simulation_1.png)

![simulation_2](images/simulation_2.png)

## Figures

### 1. demand_vs_staffing.png

![demand_vs_staffing](images/demand_vs_staffing.png)

### 2. sensitivity.png

![sensitivity](images/sensitivity.png)

## Running

### 1. baseline.py

```text
> python baseline.py
Workload per patient: 109.38 min
Period  Arrivals/3h  Need (paper)  Need (recomputed)  Diff
  8-11         1.32          0.81               0.80 -0.01
 11-14         1.56          0.96               0.95 -0.01
 14-17         0.96          0.59               0.58 -0.01
 17-20         1.16          0.73               0.70 -0.03
 20-23         0.88          0.55               0.53 -0.02
  23-2         1.16          0.73               0.70 -0.03
   2-5         0.52          0.33               0.32 -0.01
   5-8         0.48          0.30               0.29 -0.01
Baseline LP (paper's Table 4): Z = 2.42 (paper: 2.42)
{'x1': 0.96, 'x3': 0.73, 'x5': 0.73} paper: {'x1': 0.96, 'x3': 0.73, 'x5': 0.73}
Baseline LP (recomputed demand): Z = 2.36
Rounded per shift: {'x1': 1, 'x3': 1, 'x5': 1} -> per day: 3
Process finished with exit code 0
```

### 2. extension.py

```text
> python extension.py
Validation passed: extended model reproduces baseline.
                Scenario  Morning  Afternoon  Night  Total/day  Avg utilization
Baseline LP (fractional)     0.96       0.73   0.73       2.42             0.78
 Baseline LP, rounded up     1.00       1.00   1.00       3.00             0.62
    Integer program (IP)     1.00       1.00   1.00       3.00             0.62
             Scenario  Morning  Afternoon  Night  Total/day  Avg utilization
     IP, mean demand        1          1      1          3             0.62
     IP, +10% margin        2          1      1          4             0.51
     IP, +20% margin        2          1      1          4             0.51
     IP, +30% margin        2          1      1          4             0.51
     IP, +50% margin        2          2      2          6             0.31
IP, Poisson 80th pct        2          2      2          6             0.31
IP, Poisson 90th pct        2          2      2          6             0.31
IP, Poisson 95th pct        3          2      2          7             0.28
   k  Baseline LP (fractional)  IP  IP + 20% margin
0.5                     1.210   3                3
0.6                     1.452   3                3
0.7                     1.694   3                3
0.8                     1.936   3                3
0.9                     2.178   3                4
1.0                     2.420   3                4
1.1                     2.662   4                4
1.2                     2.904   4                6
1.3                     3.146   4                6
1.4                     3.388   6                6
1.5                     3.630   6                6
1.6                     3.872   6                6
1.7                     4.114   6                6
1.8                     4.356   6                7
1.9                     4.598   6                7
2.0                     4.840   6                7
2.1                     5.082   7                7
2.2                     5.324   7                7
2.3                     5.566   7                9
2.4                     5.808   7                9
2.5                     6.050   7                9
2.6                     6.292   7                9
2.7                     6.534   7               10
2.8                     6.776   9               10
2.9                     7.018   9               10
3.0                     7.260   9               10
             Shift  Peak need  Demand x at which 1 nurse stops being enough
   Morning (8-14)       0.96                                          1.04
Afternoon (14-20)       0.73                                          1.37
     Night (20-8)       0.73                                          1.37
Saved tables to results/ and figures to figures/
Process finished with exit code 0
```

### 3. simulation.py

```text
> python simulation.py
Plan                     Baseline / IP (1-1-1)  10-30% margin (2-1-1)  Minimum 2 nurses (2-2-2)  Poisson 95th (3-2-2)
Nurses/day                                   3                      4                         6                     7
Nurse-hours/day                             24                     30                        48                    54
Mean wait (min)                           94.1                   47.2                       8.2                   4.7
Within 10 min (%)                         39.2                   58.9                      85.7                  91.0
Utilization (%)                           61.2                   48.9                      30.6                  27.2
Morning within 10 (%)                     39.1                   80.3                      82.2                  95.9
Afternoon within 10 (%)                   33.3                   45.4                      84.5                  86.0
Night within 10 (%)                       43.6                   47.9                      89.9                  89.9
Process finished with exit code 0
```

import os, re
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

WARMUP_S = 5   # secondes ignorées au début de chaque run
PARAMS = {"base": (1000, 20, 20), "u100": (100, 20, 20), "u10k": (10000, 20, 20),
          "p10": (100, 10, 20), "p100": (100, 100, 20), "p1000": (100, 1000, 20)}
PARAMS.update({f"f{f:02d}": (120, 20, f) for f in range(5, 101, 5)})

rows = []
for path in snakemake.input:
    prefix, run = re.match(r"p1_(.+)_r(\d+)\.csv", os.path.basename(path)).groups()
    d = pd.read_csv(path)
    d = d[d["T_START"] >= d["T_START"].min() + WARMUP_S]
    ok = d[(d["STATUS"] == 200) & d["ERROR"].isna()]
    rows.append(dict(dataset=prefix, run=int(run), n_requests=len(d),
                     n_failures=len(d) - len(ok),
                     n_instances=ok["INSTANCE"].nunique(),
                     server_time_median_ms=ok["SERVER_MS"].median(),
                     client_latency_median_ms=ok["LATENCY_MS"].median()))
runs = pd.DataFrame(rows)
runs.to_csv(snakemake.output.runs, index=False)

g = runs.groupby("dataset").agg(
    n_runs=("run", "count"), n_requests=("n_requests", "sum"),
    n_failures=("n_failures", "sum"), n_instances=("n_instances", "max"),
    server_time_median_ms=("server_time_median_ms", "mean"),
    server_time_run_min_ms=("server_time_median_ms", "min"),
    server_time_run_max_ms=("server_time_median_ms", "max"),
    client_latency_median_ms=("client_latency_median_ms", "mean")).reset_index()
g["network_time_median_ms"] = g["client_latency_median_ms"] - g["server_time_median_ms"]
for i, name in enumerate(("U_users", "P_posts_per_user", "F_followees")):
    g[name] = g["dataset"].map(lambda d: PARAMS[d][i])
print(g.round(1).to_string())
if (g["n_instances"] != 1).any():
    print("ATTENTION : plus d'une instance a répondu pour certains jeux")

def sub(datasets, factor, col):
    t = g[g["dataset"].isin(datasets)].copy()
    t.insert(0, "factor_value", t[col])
    t.insert(0, "factor", factor)
    return t.sort_values("factor_value")

U = sub(["u100", "base", "u10k"], "U", "U_users")
P = sub(["p10", "u100", "p100", "p1000"], "P", "P_posts_per_user")
cols_a = ["factor", "factor_value", "dataset", "U_users", "P_posts_per_user", "F_followees",
          "server_time_median_ms", "server_time_run_min_ms", "server_time_run_max_ms",
          "n_runs", "n_requests", "n_failures", "n_instances"]
pd.concat([U, P])[cols_a].to_csv(snakemake.output.csv1a, index=False)

ymax = 1.3 * max(U["server_time_run_max_ms"].max(), P["server_time_run_max_ms"].max())
fig, ax = plt.subplots(1, 2, figsize=(10, 4.8), sharey=True)
for a, t, xl, st in ((ax[0], U, "U : nombre d'utilisateurs", "P=20, F=20"),
                     (ax[1], P, "P : posts par utilisateur", "U=100, F=20")):
    lo = t["server_time_median_ms"] - t["server_time_run_min_ms"]
    hi = t["server_time_run_max_ms"] - t["server_time_median_ms"]
    a.errorbar(t["factor_value"], t["server_time_median_ms"], yerr=[lo, hi], marker="o", capsize=3)
    for x, y in zip(t["factor_value"], t["server_time_median_ms"]):
        a.annotate(f"{y:.1f}", (x, y), textcoords="offset points", xytext=(0, 8), ha="center", fontsize=8)
    a.set_xscale("log"); a.set_ylim(0, ymax); a.grid(alpha=.3)
    a.set_xlabel(xl); a.set_title(st, fontsize=10)
ax[0].set_ylabel("temps serveur médian (ms)")
fig.suptitle("Fig. 1a — Temps serveur médian en fonction de U et de P\n"
             "(version fixed1 : 1 instance fixe, 1 requête à la fois, 1 run par point)")
fig.tight_layout(rect=[0, 0, 1, 0.92]); fig.savefig(snakemake.output.png1a, dpi=150)

F = g[g["dataset"].str.match(r"^f\d+$")].sort_values("F_followees")
cols_b = ["F_followees", "server_time_median_ms", "client_latency_median_ms",
          "network_time_median_ms", "U_users", "P_posts_per_user",
          "n_requests", "n_failures", "n_instances"]
F[cols_b].to_csv(snakemake.output.csv1b, index=False)

fig, a = plt.subplots(figsize=(7.5, 4.8))
a.plot(F["F_followees"], F["server_time_median_ms"], marker="o", label="temps serveur médian")
a.plot(F["F_followees"], F["client_latency_median_ms"], marker="s", label="latence client médiane")
a.set_xlabel("F : comptes suivis par utilisateur (followees)"); a.set_ylabel("ms")
a.set_ylim(bottom=0); a.grid(alpha=.3); a.legend()
a.set_title("Fig. 1b — Temps serveur et latence client médians en fonction de F\n"
            "(fixed1, 1 requête à la fois ; U=120, P=20)", fontsize=11)
fig.tight_layout(); fig.savefig(snakemake.output.png1b, dpi=150)

import os, re
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

WARMUP_S = 15   # secondes ignorées au début de chaque run
rows = []
for path in snakemake.input:
    m = re.match(r"p2_n(\d+)_c(\d+)_r(\d+)\.csv", os.path.basename(path))
    N, C, R = (int(x) for x in m.groups())
    full = pd.read_csv(path)
    d = full[full["T_START"] >= full["T_START"].min() + WARMUP_S]
    ok = d[(d["STATUS"] == 200) & d["ERROR"].isna()]
    bad = full[(full["STATUS"] != 200) | full["ERROR"].notna()]
    kinds = {}
    for e, s in zip(bad["ERROR"], bad["STATUS"]):
        k = e if isinstance(e, str) else f"HTTP{s}"
        kinds[k] = kinds.get(k, 0) + 1
    dur = d["T_START"].max() - d["T_START"].min()
    rows.append(dict(
        N_instances_deployed=N, C_concurrent_users=C, run=R, duration_s=dur,
        n_requests_after_warmup=len(d), n_failures_after_warmup=len(d) - len(ok),
        n_failures_full_run=len(bad), failure_kinds=str(kinds),
        throughput_req_per_s=len(ok) / dur,
        latency_median_ms=ok["LATENCY_MS"].median(),
        latency_mean_ms=ok["LATENCY_MS"].mean(),
        latency_little_prediction_ms=C / (len(d) / dur) * 1000,
        server_time_median_ms=ok["SERVER_MS"].median(),
        n_instances_observed=ok["INSTANCE"].nunique(),
        top_instance_share_pct=ok["INSTANCE"].value_counts(normalize=True).max() * 100))
t = pd.DataFrame(rows).sort_values(["N_instances_deployed", "C_concurrent_users"]).reset_index(drop=True)
t["U_users"], t["P_posts_per_user"], t["F_followees"] = 1000, 20, 20   # jeu base
t.to_csv(snakemake.output.runs, index=False)

NC, CC = "N_instances_deployed", "C_concurrent_users"
peak = t.groupby(NC)["throughput_req_per_s"].max()
sat = {int(n): int(g.loc[g["throughput_req_per_s"] >= 0.9 * peak[n], CC].min())
       for n, g in t.groupby(NC)}
print(t.drop(columns="failure_kinds").round(1).to_string())
print("débit max (req/s) :", {int(n): round(float(v), 1) for n, v in peak.items()})
print("C de saturation (premier C à 90 % du max) :", sat)
if 1 in peak.index:
    print("rapport au débit max de N=1 :", {int(n): round(float(peak[n] / peak[1]), 2) for n in peak.index})
    print("efficacité (rapport / N)     :", {int(n): round(float(peak[n] / peak[1] / n), 2) for n in peak.index})
bad_n = t[t["n_instances_observed"] != t[NC]][[NC, CC, "n_instances_observed"]]
print("runs où n_instances_observed != N :", bad_n.values.tolist())
cols_a = [NC, CC, "throughput_req_per_s", "n_instances_observed", "n_failures_after_warmup",
          "n_failures_full_run", "U_users", "P_posts_per_user", "F_followees"]
t[cols_a].to_csv(snakemake.output.csv2a, index=False)
cols_b = [NC, CC, "latency_median_ms", "latency_mean_ms", "latency_little_prediction_ms",
          "U_users", "P_posts_per_user", "F_followees"]
t[cols_b].to_csv(snakemake.output.csv2b, index=False)

colors = {1: "tab:blue", 2: "tab:orange", 4: "tab:green"}
fig, a = plt.subplots(figsize=(7.5, 4.8))
for n, g in t.groupby(NC):
    a.plot(g[CC], g["throughput_req_per_s"], marker="o", color=colors[n], label=f"N={n}")
    a.axhline(n * peak[1], ls=":", color=colors[n], alpha=.6)
a.plot([], [], ls=":", color="gray", label="idéal : N × débit max de N=1")
a.set_xscale("log", base=2)
a.set_xlabel("C : utilisateurs Locust simultanés"); a.set_ylabel("débit (requêtes/s)")
a.set_ylim(bottom=0); a.grid(alpha=.3); a.legend()
a.set_title("Fig. 2a — Débit en fonction de C, une courbe par N\n"
            "(jeu base : U=1000, P=20, F=20 ; fixedN ; 75 s par run, 15 s ignorées)", fontsize=11)
fig.tight_layout(); fig.savefig(snakemake.output.png2a, dpi=150)

fig, a = plt.subplots(figsize=(7.5, 4.8))
for n, g in t.groupby(NC):
    a.plot(g[CC], g["latency_median_ms"], marker="o", color=colors[n], label=f"N={n} médiane mesurée")
    a.plot(g[CC], g["latency_little_prediction_ms"], ls="--", color=colors[n],
           label=f"N={n} Little (C / débit)")
a.set_xscale("log", base=2); a.set_yscale("log")
a.set_xlabel("C : utilisateurs Locust simultanés"); a.set_ylabel("latence (ms, échelle log)")
a.grid(alpha=.3, which="both"); a.legend(fontsize=7)
a.set_title("Fig. 2b — Latence médiane en fonction de C et prédiction de Little\n"
            "(jeu base : U=1000, P=20, F=20 ; fixedN)", fontsize=11)
fig.tight_layout(); fig.savefig(snakemake.output.png2b, dpi=150)

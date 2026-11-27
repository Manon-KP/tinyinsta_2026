import os, re
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

WARMUP_S = 5   # identique à la partie 1
rows = []
for path in list(snakemake.input.before) + list(snakemake.input.after):
    phase, f = re.match(r"p([13])_f(\d+)_r\d+\.csv", os.path.basename(path)).groups()
    d = pd.read_csv(path)
    d = d[d["T_START"] >= d["T_START"].min() + WARMUP_S]
    ok = d[(d["STATUS"] == 200) & d["ERROR"].isna()]
    rows.append(dict(F_followees=int(f), version="before" if phase == "1" else "after",
                     server=ok["SERVER_MS"].median(), client=ok["LATENCY_MS"].median(),
                     n_requests=len(d), n_failures=len(d) - len(ok),
                     n_instances=ok["INSTANCE"].nunique()))
t = pd.DataFrame(rows)
B = t[t["version"] == "before"].set_index("F_followees")
A = t[t["version"] == "after"].set_index("F_followees")
out = pd.DataFrame(index=sorted(t["F_followees"].unique()))
out.index.name = "F_followees"
out["server_time_median_before_ms"] = B["server"]
out["server_time_median_after_ms"] = A["server"]
out["speedup_x"] = out["server_time_median_before_ms"] / out["server_time_median_after_ms"]
out["client_latency_median_before_ms"] = B["client"]
out["client_latency_median_after_ms"] = A["client"]
for k in ("n_requests", "n_failures", "n_instances"):
    out[k + "_before"] = B[k]
    out[k + "_after"] = A[k]
out["in_queries_after"] = np.ceil((out.index + 1) / 30).astype(int)
out["entities_read_model_before"] = np.where(out.index + 1 <= 30, 21, 1 + 20 * (out.index + 1))
out["entities_read_model_after"] = 1 + 20 * out["in_queries_after"]
out = out.reset_index()
out.to_csv(snakemake.output.csv, index=False)
print(out.round(1).to_string())

fig, a = plt.subplots(figsize=(8, 5))
a.plot(out["F_followees"], out["server_time_median_before_ms"], marker="o",
       label="avant : code d'origine (fixed1)")
a.plot(out["F_followees"], out["server_time_median_after_ms"], marker="s",
       label="après : IN par paquets de 30 (opt1)")
a.set_yscale("log")
a.set_xlabel("F : comptes suivis par utilisateur (followees)")
a.set_ylabel("temps serveur médian (ms, échelle log)")
a.grid(alpha=.3, which="both"); a.legend()
a.set_title("Fig. 3 — Temps serveur médian en fonction de F, avant et après correction\n"
            "(1 instance fixe, 1 requête à la fois ; U=120, P=20)",
            fontsize=10)
fig.tight_layout(); fig.savefig(snakemake.output.png, dpi=150)

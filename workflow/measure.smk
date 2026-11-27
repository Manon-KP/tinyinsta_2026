import os, random

if not config.get("confirm_measure"):
    raise ValueError("Mesures desactivees : ajouter --config confirm_measure=1")

CS = [1, 2, 4, 8, 16, 32, 64]
NS = ["1", "2", "4"]
PREV = {"2": "1", "4": "2"}
DEPLOY_DIR = os.path.expanduser("~/deploy_clean")
LOCUST = "python -m locust -f bench/locustfile.py --headless --only-summary"
P1_USERS = {"u100": 100, "base": 1000, "u10k": 10000,
            "p10": 100, "p100": 100, "p1000": 100}
P1_USERS.update({f"f{f:02d}": 120 for f in range(5, 101, 5)})

def _t0(path):
    with open(path) as fh:
        next(fh)
        return min(float(l.split(",")[0]) for l in fh if l.strip())

def c_order(n):
    # Rejoue l'ordre reel des runs (T_START) si raw/ existe, sinon ordre aleatoire fixe.
    files = {c: f"raw/p2_n{n}_c{c}_r1.csv" for c in CS}
    if all(os.path.exists(f) for f in files.values()):
        return sorted(CS, key=lambda c: _t0(files[c]))
    order = list(CS)
    random.Random(2026).shuffle(order)
    return order

CHAIN, LAST = {}, {}
for n in NS:
    seq = [f"state/fixed{n}.url"]
    if n == "1":
        seq += ["state/p1_warm.flag"] + [f"raw/p1_{d}_r1.csv" for d in P1_USERS]
    seq += [f"state/p2_warm_n{n}.flag"] + [f"raw/p2_n{n}_c{c}_r1.csv" for c in c_order(n)]
    CHAIN.update(zip(seq[1:], seq[:-1]))
    LAST[n] = seq[-1]

rule stop_all:
    input: expand("state/fixed{n}_stopped.flag", n=NS)

rule deploy:
    input: lambda w: [f"state/fixed{PREV[w.n]}_stopped.flag"] if w.n in PREV else []
    output: "state/fixed{n}.url"
    wildcard_constraints: n="1|2|4"
    shell:
        """
        rm -rf {DEPLOY_DIR} && mkdir -p {DEPLOY_DIR} state logs
        cp main.py requirements.txt deploy_fixed.sh {DEPLOY_DIR}/
        (cd {DEPLOY_DIR} && ./deploy_fixed.sh {wildcards.n}) > logs/deploy_fixed{wildcards.n}.log 2>&1
        URL=$(gcloud app versions describe fixed{wildcards.n} --service default --format='value(versionUrl)')
        ok=0
        for i in 1 2 3 4 5 6 7 8; do
          curl -sI "$URL/api/timeline?user=base_u00001" > state/probe{wildcards.n}.txt || true
          if grep -qi x-instance state/probe{wildcards.n}.txt; then ok=1; break; fi
          sleep 15
        done
        test $ok = 1
        echo $URL > {output}
        """

rule warmup_p1:
    input: "state/fixed1.url"
    output: "state/p1_warm.flag"
    shell: "TINY_PREFIX=base TINY_USERS=1000 TINY_LOG=/tmp/warmup1.csv {LOCUST} -u 1 -r 1 -t 15s --host $(cat state/fixed1.url) || true; touch {output}"

rule warmup_p2:
    input: lambda w: CHAIN[f"state/p2_warm_n{w.n}.flag"]
    output: "state/p2_warm_n{n}.flag"
    wildcard_constraints: n="1|2|4"
    shell: "TINY_PREFIX=base TINY_USERS=1000 TINY_LOG=/tmp/warmup2.csv {LOCUST} -u 8 -r 8 -t 20s --host $(cat state/fixed{wildcards.n}.url) || true; touch {output}"

rule run_p1:
    input: lambda w: CHAIN[f"raw/p1_{w.d}_r1.csv"]
    output: "raw/p1_{d}_r1.csv"
    wildcard_constraints: d="|".join(P1_USERS)
    params: users=lambda w: P1_USERS[w.d]
    shell: "TINY_PREFIX={wildcards.d} TINY_USERS={params.users} TINY_LOG={output} {LOCUST} -u 1 -r 1 -t 45s --host $(cat state/fixed1.url) || true"

rule run_p2:
    input: lambda w: CHAIN[f"raw/p2_n{w.n}_c{w.c}_r1.csv"]
    output: "raw/p2_n{n}_c{c}_r1.csv"
    wildcard_constraints: n="1|2|4", c="1|2|4|8|16|32|64"
    shell: "TINY_PREFIX=base TINY_USERS=1000 TINY_LOG={output} {LOCUST} -u {wildcards.c} -r {wildcards.c} -t 75s --host $(cat state/fixed{wildcards.n}.url) || true; sleep 10"

rule stop:
    input: lambda w: LAST[w.n]
    output: "state/fixed{n}_stopped.flag"
    wildcard_constraints: n="1|2|4"
    shell: "gcloud app versions stop fixed{wildcards.n} --quiet && touch {output}"

onerror:
    shell("for n in 1 2 4; do gcloud app versions stop fixed$n --quiet || true; done")

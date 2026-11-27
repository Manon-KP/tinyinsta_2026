# Partie 3 : variante paquets30 -> verification -> deploiement opt1 (--no-promote) -> mesures -> arret.
# Meme protocole que la Partie 1 pour le facteur F : -u 1 -r 1, 45 s par jeu, echauffement 15 s.
# snakemake -s workflow/part3.smk --cores 1 stop_p3 --config confirm_measure=1
import os

if not config.get("confirm_measure"):
    raise ValueError("Mesures desactivees : ajouter --config confirm_measure=1")

F_SETS = [f"f{f:02d}" for f in range(5, 101, 5)]
DEPLOY_DIR = os.path.expanduser("~/deploy_opt")
LOCUST = "python -m locust -f bench/locustfile.py --headless --only-summary"

SEQ = ["state/opt1.url", "state/p3_warm.flag"] + [f"raw/p3_{d}_r1.csv" for d in F_SETS]
CHAIN = dict(zip(SEQ[1:], SEQ[:-1]))

rule stop_p3:
    input: "state/opt1_stopped.flag"

rule stop_opt1:
    input: SEQ[-1]
    output: "state/opt1_stopped.flag"
    shell: "gcloud app versions stop opt1 --quiet && touch {output}"

rule make_variant:
    input: "main.py"
    output: "variants/paquets30/main.py"
    script: "../scripts/make_variant.py"

rule check_variant:
    input: "main.py", "variants/paquets30/main.py", "scripts/check_variant.py"
    output: "raw/check_variant.txt"
    shell: "GOOGLE_CLOUD_PROJECT=$(gcloud config get-value project 2>/dev/null) python -W ignore scripts/check_variant.py | tee {output}"

rule deploy_p3:
    input: "variants/paquets30/main.py", "raw/check_variant.txt", "requirements.txt", "deploy_fixed.sh"
    output: "state/opt1.url"
    shell:
        """
        rm -rf {DEPLOY_DIR} && mkdir -p {DEPLOY_DIR} state logs
        cp variants/paquets30/main.py {DEPLOY_DIR}/main.py
        cp requirements.txt {DEPLOY_DIR}/
        sed 's/--version "fixed/--version "opt/' deploy_fixed.sh > {DEPLOY_DIR}/deploy_opt.sh
        chmod +x {DEPLOY_DIR}/deploy_opt.sh
        grep -q -- '--version "opt' {DEPLOY_DIR}/deploy_opt.sh
        (cd {DEPLOY_DIR} && ./deploy_opt.sh 1) > logs/deploy_opt1.log 2>&1
        URL=$(gcloud app versions describe opt1 --service default --format='value(versionUrl)')
        ok=0
        for i in 1 2 3 4 5 6 7 8; do
          curl -sI "$URL/api/timeline?user=base_u00001" > state/probe_opt1.txt || true
          if grep -qi x-instance state/probe_opt1.txt; then ok=1; break; fi
          sleep 15
        done
        test $ok = 1
        curl -s "$URL/api/timeline?user=f100_u00001" | grep -q '"count":20'
        echo $URL > {output}
        """

rule warmup_p3:
    input: "state/opt1.url"
    output: "state/p3_warm.flag"
    shell: "TINY_PREFIX=base TINY_USERS=1000 TINY_LOG=/tmp/warmup3.csv {LOCUST} -u 1 -r 1 -t 15s --host $(cat state/opt1.url) || true; touch {output}"

rule run_p3:
    input: lambda w: CHAIN[f"raw/p3_{w.d}_r1.csv"]
    output: "raw/p3_{d}_r1.csv"
    wildcard_constraints: d="f[0-9]+"
    shell: "TINY_PREFIX={wildcards.d} TINY_USERS=120 TINY_LOG={output} {LOCUST} -u 1 -r 1 -t 45s --host $(cat state/opt1.url) || true"

onerror:
    shell("gcloud app versions stop opt1 --quiet || true")

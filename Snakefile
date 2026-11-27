P1_SETS = ["u100", "base", "u10k", "p10", "p100", "p1000"]
P1_SETS += [f"f{f:02d}" for f in range(5, 101, 5)]
F_SETS = [f"f{f:02d}" for f in range(5, 101, 5)]
NS = [1, 2, 4]
CS = [1, 2, 4, 8, 16, 32, 64]

rule all:
    input: "figures/fig1a.png", "figures/fig1b.png", "figures/fig2a.png", "figures/fig2b.png", "figures/fig3.png"

rule part1_figures:
    input: expand("raw/p1_{d}_r1.csv", d=P1_SETS)
    output:
        runs="figures/part1_runs.csv",
        csv1a="figures/fig1a.csv", png1a="figures/fig1a.png",
        csv1b="figures/fig1b.csv", png1b="figures/fig1b.png"
    script: "scripts/analyze_part1.py"

rule part2_figures:
    input: expand("raw/p2_n{n}_c{c}_r1.csv", n=NS, c=CS)
    output:
        runs="figures/part2_runs.csv",
        csv2a="figures/fig2a.csv", png2a="figures/fig2a.png",
        csv2b="figures/fig2b.csv", png2b="figures/fig2b.png"
    script: "scripts/analyze_part2.py"

rule part3_figures:
    input:
        before=expand("raw/p1_{d}_r1.csv", d=F_SETS),
        after=expand("raw/p3_{d}_r1.csv", d=F_SETS)
    output: csv="figures/fig3.csv", png="figures/fig3.png"
    script: "scripts/analyze_part3.py"

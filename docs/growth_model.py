"""
Assay (working name) - illustrative 5-year growth model.

All inputs are assumptions to be tested in the Phase 0 pilot. Edit the
SCENARIOS dict and re-run:  python3 docs/growth_model.py

Revenue lines
  Lab, one-off   : per-task licences sold outside retainers
                   = tasks x price per licence x labs licensing each task
  Lab, recurring : multi-quarter lab retainers (incl. exclusive builds)
                   = number of retainers x average annual value
  Evals          : private evaluation subscriptions + benchmark (recurring)
  Copilots       : subscription software for manufacturers (recurring)
                   = paying sites x ARR per site + OEM / Tier-1 enterprise deals

Recurring revenue = lab retainers + evals + copilots. Retainers are contracted
for several quarters and renewable, but not guaranteed.
"""

YEARS = 5

SCENARIOS = {
    "Conservative": dict(
        oneoff_tasks=[500, 1500, 3000, 4500, 6000],
        price=[500, 600, 700, 700, 700],
        reuse=[1.0, 1.3, 1.5, 1.7, 1.8],
        retainers=[0, 1, 2, 3, 4],
        retainer_value_m=[0, 1.0, 1.5, 2.5, 3.5],
        evals_m=[0, 0.1, 0.4, 1.0, 2.0],
        sites=[0, 10, 50, 150, 400],
        site_arr_k=[12, 12, 12, 12, 12],
        enterprise_deals=[0, 0, 0, 1, 3],
        enterprise_value_m=0.4,
        lab_gm=[0.45, 0.55, 0.60, 0.62, 0.65],
        opex_m=[0.8, 2.5, 5.0, 8.0, 12.0],
    ),
    "Base": dict(
        oneoff_tasks=[1000, 2000, 4000, 6000, 8000],
        price=[800, 900, 1000, 1000, 1000],
        reuse=[1.2, 1.5, 1.8, 2.0, 2.0],
        retainers=[0, 2, 4, 5, 6],
        retainer_value_m=[0, 1.2, 2.5, 4.0, 6.0],
        evals_m=[0, 0.2, 1.0, 2.0, 4.0],
        sites=[0, 20, 120, 400, 1000],
        site_arr_k=[15, 15, 15, 15, 15],
        enterprise_deals=[0, 0, 1, 3, 6],
        enterprise_value_m=0.5,
        lab_gm=[0.55, 0.60, 0.65, 0.68, 0.70],
        opex_m=[1.2, 4.0, 10.0, 18.0, 28.0],
    ),
    "Aggressive": dict(
        oneoff_tasks=[2000, 4000, 8000, 12000, 16000],
        price=[1000, 1100, 1200, 1200, 1200],
        reuse=[1.5, 2.0, 2.5, 2.8, 3.0],
        retainers=[1, 3, 5, 6, 6],
        retainer_value_m=[1.0, 2.0, 4.0, 6.0, 8.0],
        evals_m=[0, 0.5, 2.0, 4.0, 8.0],
        sites=[0, 50, 300, 1000, 2500],
        site_arr_k=[18, 18, 18, 18, 18],
        enterprise_deals=[0, 1, 3, 8, 15],
        enterprise_value_m=0.6,
        lab_gm=[0.60, 0.65, 0.70, 0.72, 0.75],
        opex_m=[2.0, 7.0, 16.0, 30.0, 50.0],
    ),
}
COPILOT_GM = 0.75


def run(a):
    rows = []
    for y in range(YEARS):
        oneoff = a["oneoff_tasks"][y] * a["price"][y] * a["reuse"][y] / 1e6
        retainer = a["retainers"][y] * a["retainer_value_m"][y]
        evals = a["evals_m"][y]
        copilot = a["sites"][y] * a["site_arr_k"][y] / 1e3 + a["enterprise_deals"][y] * a["enterprise_value_m"]
        lab = oneoff + retainer + evals
        total = lab + copilot
        recurring = retainer + evals + copilot
        gm = lab * a["lab_gm"][y] + copilot * COPILOT_GM
        ebitda = gm - a["opex_m"][y]
        rows.append(dict(year=y + 1, oneoff=oneoff, retainer=retainer, evals=evals, copilot=copilot,
                         total=total, recurring=recurring, sw_share=copilot / total if total else 0,
                         gm_pct=gm / total if total else 0, ebitda=ebitda))
    return rows


if __name__ == "__main__":
    for name, a in SCENARIOS.items():
        rows = run(a)
        print(name)
        for r in rows:
            print("  Y{year}: total ${total:.1f}M | recurring ${recurring:.1f}M | one-off ${oneoff:.1f}M "
                  "retainers ${retainer:.1f}M evals ${evals:.1f}M copilots ${copilot:.1f}M | "
                  "software {sw_share:.0%} | GM {gm_pct:.0%} | EBITDA ${ebitda:.1f}M".format(**r))
        neg = [r["ebitda"] for r in rows if r["ebitda"] < 0]
        cum = 0
        worst = 0
        for r in rows:
            cum += r["ebitda"]
            worst = min(worst, cum)
        print(f"  Peak cumulative burn: ${-worst:.1f}M")

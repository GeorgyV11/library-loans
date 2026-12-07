"""Сводка ступеней: таблица и график p95 от частоты.

    python load/summarize.py mixed      -> load/results/mixed.csv, mixed_p95.png
"""
import csv
import json
import re
import sys
from pathlib import Path

RESULTS = Path(__file__).parent / "results"
LIMIT_MS = 500


def step_rows(scenario):
    rows = []
    for d in RESULTS.glob(f"{scenario}_*"):
        m = re.fullmatch(rf"{re.escape(scenario)}_(\d+)", d.name)
        if not m or not (d / "summary.json").exists():
            continue
        s = json.loads((d / "summary.json").read_text(encoding="utf-8"))["metrics"]
        dur = s["http_req_duration{phase:load}"]
        failed = s["http_req_failed{phase:load}"]
        iters = s["iterations"]
        dropped = s.get("dropped_iterations", {}).get("count", 0)
        rate = int(m.group(1))
        ok = dur["p(95)"] < LIMIT_MS and failed["value"] < 0.01
        rows.append({
            "rate": rate,
            "med": round(dur["med"], 1),
            "p95": round(dur["p(95)"], 1),
            "max": round(dur["max"], 1),
            "errors_pct": round(failed["value"] * 100, 2),
            "dropped": int(dropped),
            "actual_rate": round(iters["rate"], 1),
            "ok": "да" if ok else "нет",
        })
    return sorted(rows, key=lambda r: r["rate"])


def main(scenario):
    rows = step_rows(scenario)
    with open(RESULTS / f"{scenario}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(r)

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(7, 4))
    ax.plot([r["rate"] for r in rows], [r["p95"] for r in rows], marker="o", label="p95")
    ax.axhline(LIMIT_MS, color="red", linestyle="--", label="порог 500 мс")
    ax.set_xscale("log", base=2)
    ax.set_xticks([r["rate"] for r in rows], [str(r["rate"]) for r in rows])
    ax.set_yscale("log")
    ax.set_xlabel("частота, запросов в секунду")
    ax.set_ylabel("p95, мс")
    ax.grid(True, which="both", alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(RESULTS / f"{scenario}_p95.png", dpi=150)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "mixed")

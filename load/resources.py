"""Ряд потребления ресурсов по ступеням.

    python load/resources.py mixed          -> таблица по ступеням (среднее и максимум за ступень)
    python load/resources.py mixed 32       -> ещё и график ряда для ступени 32 запр/с
"""
import sys
from datetime import datetime
from pathlib import Path

RESULTS = Path(__file__).parent / "results"


def t(s):
    return datetime.strptime(s.strip(), "%H:%M:%S.%f")


def mib(s):
    v = s.split("/")[0].strip()
    if v.endswith("GiB"):
        return float(v[:-3]) * 1024
    if v.endswith("MiB"):
        return float(v[:-3])
    if v.endswith("KiB"):
        return float(v[:-3]) / 1024
    return float(v.rstrip("B")) / 1024 / 1024


def load_step(d):
    start, end = t((d / "start.txt").read_text()), t((d / "end.txt").read_text())
    series = {"api": [], "db": [], "storage": []}
    for line in (d / "stats.csv").read_text(encoding="utf-8").splitlines():
        parts = line.split(";")
        if len(parts) != 4:
            continue
        ts, name, cpu, mem = parts
        # с ДЗ 3 в проекте есть хранилище файлов, его строки в базу не складываем
        key = next((k for k in series if f"-{k}-" in name), None)
        if key is None:
            continue
        series[key].append(((t(ts) - start).total_seconds(), float(cpu.rstrip("%")), mib(mem)))
    pg = []
    for line in (d / "pg.csv").read_text(encoding="utf-8").splitlines():
        parts = line.split(";")
        if len(parts) == 3 and parts[1]:
            pg.append(((t(parts[0]) - start).total_seconds(), int(parts[1]), int(parts[2])))
    return (end - start).total_seconds(), series, pg


def inside(rows, dur):
    return [r for r in rows if 0 <= r[0] <= dur]


def main(scenario, plot_rate=None):
    dirs = sorted((d for d in RESULTS.glob(f"{scenario}_*") if d.name.split("_")[-1].isdigit()),
                  key=lambda d: int(d.name.split("_")[-1]))
    print("частота; api cpu ср/макс %; db cpu ср/макс %; api mem макс MiB; db mem макс MiB; соед. всего макс; активных ср/макс")
    for d in dirs:
        dur, s, pg = load_step(d)
        api, db, pgi = inside(s["api"], dur), inside(s["db"], dur), inside(pg, dur)
        avg = lambda xs: sum(xs) / len(xs) if xs else 0
        print(f"{d.name.split('_')[-1]}; "
              f"{avg([r[1] for r in api]):.0f}/{max(r[1] for r in api):.0f}; "
              f"{avg([r[1] for r in db]):.0f}/{max(r[1] for r in db):.0f}; "
              f"{max(r[2] for r in api):.0f}; {max(r[2] for r in db):.0f}; "
              f"{max(r[1] for r in pgi)}; {avg([r[2] for r in pgi]):.1f}/{max(r[2] for r in pgi)}")

    if plot_rate:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        d = RESULTS / f"{scenario}_{plot_rate}"
        dur, s, pg = load_step(d)
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(8, 5.5), sharex=True)
        ax1.plot([r[0] for r in s["api"]], [r[1] for r in s["api"]], marker=".", label="приложение (api)")
        ax1.plot([r[0] for r in s["db"]], [r[1] for r in s["db"]], marker=".", label="база (db)")
        ax1.axhline(100, color="grey", linestyle=":", linewidth=1)
        ax1.set_ylabel("процессор, % одного ядра")
        ax1.legend(loc="upper left")
        ax1.grid(alpha=0.3)
        ax2.plot([r[0] for r in pg], [r[1] for r in pg], marker=".", label="соединений всего")
        ax2.plot([r[0] for r in pg], [r[2] for r in pg], marker=".", label="выполняют запрос")
        ax2.set_ylabel("соединения с базой")
        ax2.set_xlabel("время от начала ступени, с")
        ax2.legend(loc="upper left")
        ax2.grid(alpha=0.3)
        for ax in (ax1, ax2):
            ax.axvspan(0, dur, color="orange", alpha=0.08)
        fig.tight_layout()
        fig.savefig(RESULTS / f"{scenario}_{plot_rate}_resources.png", dpi=150)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)

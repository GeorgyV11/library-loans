"""Таблица функций по профилю py-spy (формат raw, свёрнутые стеки).

    python load/profile_top.py load/results/profile_heavy.txt

Для каждой функции - доля снимков, в которых она есть в стеке (включительно),
и доля снимков, где она на вершине стека (собственное время).
"""
import re
import sys
from collections import Counter

FRAME = re.compile(r"^(?P<func>.+?) \((?P<file>[^:()]+)(?::(?P<line>\d+))?\)$")


def main(path, top=20):
    incl, self_, total = Counter(), Counter(), 0
    for line in open(path, encoding="utf-8"):
        line = line.rstrip("\n")
        if not line:
            continue
        stack, n = line.rsplit(" ", 1)
        n = int(n)
        total += n
        frames = stack.split(";")
        names = []
        for f in frames:
            m = FRAME.match(f)
            names.append(f"{m['func']} ({m['file'].split('/')[-1]})" if m else f)
        for name in set(names):
            incl[name] += n
        self_[names[-1]] += n
    print(f"всего снимков: {total}")
    print("\nвключительно (функция есть в стеке):")
    for name, n in incl.most_common(top):
        print(f"  {n / total * 100:5.1f} %  {name}")
    print("\nсобственное время (вершина стека):")
    for name, n in self_.most_common(top):
        print(f"  {n / total * 100:5.1f} %  {name}")


if __name__ == "__main__":
    main(sys.argv[1])

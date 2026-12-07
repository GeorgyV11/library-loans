#!/usr/bin/env bash
# Профиль под нагрузкой: тяжёлая операция на частоте её предела, py-spy в контейнере api.
#   load/profile.sh 64
# Снимается три раза подряд по 20 с во время одной ступени:
#   profile_wall.txt - со временем ожидания (--idle), видно, где запрос ждёт базу;
#   profile_cpu.txt  - только работа процессора приложения;
#   flame_cpu.svg    - флеймграф того же.
set -u
cd "$(dirname "$0")/.."
RATE=${1:-64}
OUT=load/results/profile_$RATE
mkdir -p "$OUT"

docker compose exec -T api python -m app.seed work > /dev/null
sleep 15

k6 run --quiet -e SCENARIO=heavy -e RATE="$RATE" -e DURATION=80s \
  --summary-export "$OUT/summary.json" load/loadtest.js > "$OUT/k6.txt" 2>&1 &
K6=$!

sleep 10
docker compose exec -T api py-spy record --pid 1 --duration 20 --idle --format raw -o "$OUT/profile_wall.txt" > /dev/null 2>&1
docker compose exec -T api py-spy record --pid 1 --duration 20 --format raw -o "$OUT/profile_cpu.txt" > /dev/null 2>&1
docker compose exec -T api py-spy record --pid 1 --duration 20 --format flamegraph -o "$OUT/flame_cpu.svg" > /dev/null 2>&1
wait $K6
tail -n 25 "$OUT/k6.txt"

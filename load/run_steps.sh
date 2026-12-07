#!/usr/bin/env bash
# Ступенчатое испытание: для каждой частоты база наполняется заново,
# затем идёт ступень k6, а рядом раз в секунду снимаются ресурсы.
#
#   load/run_steps.sh mixed "2 4 8 16 32"
#   load/run_steps.sh heavy "1 2 4 8"
#   FILES=1 load/run_steps.sh mixed "2 4"   # с файлами книг в хранилище (ДЗ 3)
#
# Результаты: load/results/<сценарий>_<частота>/ (summary.json, stats.csv, pg.csv, api.log)
set -u
cd "$(dirname "$0")/.."

SCENARIO=${1:-mixed}
RATES=${2:-"2 4 8 16 32"}
DURATION=${DURATION:-30s}
TAG=${TAG:-}
OUT=load/results

PSQL="docker compose exec -T db psql -U library -d georgii_valiaikin -At -F ;"

for RATE in $RATES; do
  DIR="$OUT/${SCENARIO}${TAG}_${RATE}"
  mkdir -p "$DIR"
  echo "=== $SCENARIO, $RATE запр/с -> $DIR"

  docker compose exec -T api python -m app.seed work > "$DIR/seed.txt"
  if [ "${FILES:-0}" = 1 ]; then   # ДЗ 3: тот же набор файлов книг, перенесённый в хранилище
    docker compose exec -T api python -m app.seed files >> "$DIR/seed.txt"
    docker compose exec -T api python -m app.move_files >> "$DIR/seed.txt"
  fi
  sleep 15   # процессор возвращается к простою после наполнения

  STOP="$DIR/.stop"
  rm -f "$STOP"

  # ресурсы контейнеров: docker stats --no-stream занимает около секунды,
  # так что строка получается раз в 1-2 секунды
  ( while [ ! -f "$STOP" ]; do
      T=$(date +%H:%M:%S.%3N)
      docker stats --no-stream --format '{{.Name}};{{.CPUPerc}};{{.MemUsage}}' 2>/dev/null \
        | while IFS= read -r line; do echo "$T;$line"; done
    done > "$DIR/stats.csv" ) &

  # соединения с базой: все клиентские и выполняющие запрос (без самого замера)
  ( while [ ! -f "$STOP" ]; do
      echo "$(date +%H:%M:%S.%3N);$($PSQL -c "SELECT count(*), count(*) FILTER (WHERE state = 'active')
            FROM pg_stat_activity WHERE datname = 'georgii_valiaikin'
            AND backend_type = 'client backend' AND pid <> pg_backend_pid()")"
      sleep 1
    done > "$DIR/pg.csv" ) &

  SINCE=$(date -u +%Y-%m-%dT%H:%M:%SZ)
  sleep 2
  date +%H:%M:%S.%3N > "$DIR/start.txt"
  k6 run --quiet -e SCENARIO="$SCENARIO" -e RATE="$RATE" -e DURATION="$DURATION" \
    --summary-export "$DIR/summary.json" load/loadtest.js > "$DIR/k6.txt" 2>&1
  date +%H:%M:%S.%3N > "$DIR/end.txt"
  sleep 3

  touch "$STOP"
  wait
  rm -f "$STOP"

  docker compose logs api --since "$SINCE" --no-log-prefix > "$DIR/api.log" 2>&1

  # согласованность: один экземпляр не может быть на руках дважды
  $PSQL -c "SELECT count(*) FROM (SELECT copy_id FROM georgii_valiaikin.loan WHERE returned_on IS NULL
            GROUP BY copy_id HAVING count(*) > 1) t" > "$DIR/double_issue.txt"

  tail -n 30 "$DIR/k6.txt"
  sleep 10
done

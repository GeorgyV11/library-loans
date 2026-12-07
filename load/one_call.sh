#!/usr/bin/env bash
# Один вызов выбранной операции (ДЗ 3): список выдач, первая страница.
# Выводит число запросов к базе, время в базе, время ответа и контрольную сумму ответа.
#   load/one_call.sh            # 11 вызовов, первый - прогрев
#   load/one_call.sh "status=active&reader=Попов"
set -u
BASE=${BASE_URL:-http://localhost:8080}
Q=${1:-"page=1&size=20"}
JAR=$(mktemp)
curl -s -c "$JAR" -H 'Content-Type: application/json' \
  -d '{"login":"librarian","password":"library"}' "$BASE/api/login" > /dev/null
for i in $(seq 0 10); do
  HDR=$(mktemp); BODY=$(mktemp)
  T=$(curl -s -b "$JAR" -D "$HDR" -o "$BODY" -w '%{time_total}' "$BASE/api/loans?$Q")
  QN=$(grep -i '^x-db-queries' "$HDR" | tr -d '\r' | awk '{print $2}')
  DBT=$(grep -i '^x-db-time-ms' "$HDR" | tr -d '\r' | awk '{print $2}')
  TOTAL=$(python -c "import json,sys; d=json.load(open(sys.argv[1],encoding='utf-8')); print(d['total'], len(d['items']))" "$BODY" 2>/dev/null)
  SUM=$(sha256sum "$BODY" | cut -c1-16)
  [ "$i" -eq 0 ] && echo "прогрев: ${T} с" && continue
  echo "вызов $i: запросов $QN, в базе $DBT мс, ответ $(awk "BEGIN{printf \"%.1f\", $T*1000}") мс, total/строк $TOTAL, sha256 $SUM"
  rm -f "$HDR" "$BODY"
done
rm -f "$JAR"

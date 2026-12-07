#!/usr/bin/env bash
# Время скачивания одного файла книги до последнего байта (ДЗ 3).
#
#   bash load/file_timing.sh 101 20     # номер файла и число повторов
#
# Вход под librarian, один прогревочный запрос, потом N замеров. curl идёт по
# перенаправлению, так что после переноса в хранилище время считается вместе с ним.
set -eu
ID=${1:-101}
N=${2:-20}
URL=${URL:-http://localhost:8080}
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

curl -s -c "$TMP/jar" -H "Content-Type: application/json" \
  -d '{"login":"librarian","password":"library"}' "$URL/api/login" > /dev/null

get() { curl -s -L -b "$TMP/jar" -o "$TMP/body" -w "%{http_code} %{num_redirects} %{time_total}" "$URL/api/files/$ID"; }

get > /dev/null
for i in $(seq "$N"); do
  set -- $(get)
  echo "$3" >> "$TMP/times"
done
echo "файл $ID: код $1, перенаправлений $2"
echo "размер $(wc -c < "$TMP/body") байт, sha256 $(sha256sum "$TMP/body" | cut -c1-64)"
sort -n "$TMP/times" | awk '{ t[NR] = $1 * 1000 } END {
  printf "повторов %d, мин %.1f мс, медиана %.1f мс, макс %.1f мс\n", NR, t[1], (NR % 2 ? t[(NR + 1) / 2] : (t[NR / 2] + t[NR / 2 + 1]) / 2), t[NR] }'

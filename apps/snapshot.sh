#!/usr/bin/env bash
# Save / restore the clean state of an app (all of its Docker volumes) so every run starts from
# the identical state (PROJECT_BRIEF 5.4).
#   sudo bash apps/snapshot.sh save    <shop|lms|book>
#   sudo bash apps/snapshot.sh restore <shop|lms|book>
# restore = stop stack -> rsync each volume back from the snapshot (--delete) -> drop page cache
#           -> start stack -> wait until the front-end answers.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SNAP=/var/lib/tb_snapshots
op=$1; app=$2
compose=(docker compose -f "$ROOT/apps/$app/docker-compose.yml")
declare -A URL=( [shop]=http://172.30.0.10/ [lms]=http://172.30.0.20/login/index.php [book]=http://172.30.0.30/index.php/booking )
vols=$(docker volume ls -q --filter label=com.docker.compose.project=tb-$app)
[ -n "$vols" ] || { echo "no volumes for tb-$app" >&2; exit 1; }

"${compose[@]}" stop >/dev/null 2>&1
for v in $vols; do
  src=$(docker volume inspect -f '{{.Mountpoint}}' "$v")
  mkdir -p "$SNAP/$v"
  if [ "$op" = save ]; then rsync -a --delete "$src/" "$SNAP/$v/"
  else rsync -a --delete "$SNAP/$v/" "$src/"; fi
done
sync; echo 3 > /proc/sys/vm/drop_caches          # same (cold) cache state before every run
"${compose[@]}" start >/dev/null 2>&1
for i in $(seq 1 90); do
  docker run --rm --network tb_edge alpine:3.20 wget -q -T5 -O /dev/null "${URL[$app]}" 2>/dev/null && { echo "$op $app ok"; exit 0; }
  sleep 2
done
echo "$app did not come back after $op" >&2; exit 1

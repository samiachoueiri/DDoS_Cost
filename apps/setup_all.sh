#!/usr/bin/env bash
# Build all three workload apps from scratch, seed them, and take the clean snapshot that every
# experiment run is restored from.   Usage: sudo bash apps/setup_all.sh [shop|lms|book ...]
# Requires: testbed/create_networks.sh already run, image tb-loadgen:1 built.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
APPS=("${@:-shop lms book}"); APPS=(${APPS[@]})

wait_http() {  # wait_http URL  (probe from inside the isolated network)
  for i in $(seq 1 120); do
    if docker run --rm --network tb_edge alpine:3.20 wget -q -T5 -O /dev/null "$1" 2>/dev/null; then return 0; fi
    sleep 5
  done
  echo "timeout waiting for $1" >&2; return 1
}

for app in "${APPS[@]}"; do
  echo "=== $app: rebuild from scratch"
  docker compose -f "$ROOT/apps/$app/docker-compose.yml" down -v --remove-orphans
  docker compose -f "$ROOT/apps/$app/docker-compose.yml" up -d
  case $app in
    shop)
      wait_http http://172.30.0.10/
      until docker logs tb-shop-app-1 2>&1 | grep -q "Installation successful"; do sleep 5; done
      bash "$ROOT/apps/shop/seed.sh" ;;
    lms)
      until docker logs tb-lms-app-1 2>&1 | grep -q "Moodle setup finished"; do sleep 5; done
      wait_http http://172.30.0.20/login/index.php
      docker cp "$ROOT/apps/lms/seed.php" tb-lms-app-1:/tmp/seed.php
      docker cp "$ROOT/apps/lms/seed_quiz.php" tb-lms-app-1:/tmp/seed_quiz.php
      docker exec tb-lms-app-1 /opt/bitnami/php/bin/php /tmp/seed.php
      docker exec tb-lms-app-1 /opt/bitnami/php/bin/php /tmp/seed_quiz.php ;;
    book)
      wait_http http://172.30.0.30/index.php/installation
      bash "$ROOT/apps/book/seed.sh" ;;
  esac
  bash "$ROOT/apps/snapshot.sh" save "$app"
done
echo "all done"

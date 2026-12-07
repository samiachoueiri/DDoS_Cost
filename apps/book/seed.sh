#!/usr/bin/env bash
# Post-install seeding for the booking workload (run on the host after `docker compose up`).
# 1) run the web installer non-interactively; 2) disable e-mail notifications (testbed has no
#    mail server; failed sends add log I/O that is unrelated to the attack).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
docker run --rm --network tb_edge -v "$HERE":/w tb-loadgen:1 python /w/install.py
docker exec tb-book-db-1 mysql -uea -peapass easyappointments -e "
  UPDATE ea_settings SET value='0' WHERE name='customer_notifications';
  UPDATE ea_user_settings SET notifications=0;" 2>/dev/null
# add extra providers so the booking calendar cannot be exhausted within a single run (see SQL header)
docker exec -i tb-book-db-1 mysql -uea -peapass easyappointments < "$HERE/seed_providers.sql"
echo "booking seeded ($(docker exec tb-book-db-1 mysql -uea -peapass easyappointments -N -e 'SELECT COUNT(*) FROM ea_users WHERE id_roles=2;' 2>/dev/null) providers)"

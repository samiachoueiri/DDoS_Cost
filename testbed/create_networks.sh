#!/usr/bin/env bash
# Creates the isolated testbed networks. All are Docker "internal" bridges:
# Docker installs no NAT/MASQUERADE and no default route for them, so containers
# attached ONLY to these networks cannot reach the host's uplink or the internet.
#   tb_edge : clients (legit generator + attack generators) <-> app front-ends
#   tb_shop / tb_lms / tb_book : each app's back-end (app <-> its database)
set -euo pipefail
declare -A SUBNETS=( [tb_edge]=172.30.0.0/24 [tb_shop]=172.30.1.0/24 [tb_lms]=172.30.2.0/24 [tb_book]=172.30.3.0/24 )
for n in "${!SUBNETS[@]}"; do
  if ! docker network inspect "$n" >/dev/null 2>&1; then
    docker network create --driver bridge --internal --subnet "${SUBNETS[$n]}" \
      --opt com.docker.network.bridge.name="br-$n" "$n"
  fi
done
docker network ls --filter name=tb_ --format '{{.Name}}\t{{.Driver}}\tinternal={{.Internal}}'

#!/usr/bin/env bash
# Put / remove a bandwidth cap on an app's host-side veth, so a volumetric (UDP) flood has a real
# link to saturate (a virtual bridge otherwise has no bandwidth limit). Documented in the paper:
# the cap stands in for a site's uplink; it is identical in baseline and attack runs for an app.
#   sudo bash linkcap.sh set   <app> <rate_mbit>
#   sudo bash linkcap.sh clear <app>
#   sudo bash linkcap.sh show  <app>
set -euo pipefail
op=$1; app=$2
declare -A C=( [shop]=tb-shop-app-1 [lms]=tb-lms-app-1 [book]=tb-book-app-1 )
cont=${C[$app]}
pid=$(docker inspect -f '{{.State.Pid}}' "$cont")
mac=$(docker inspect -f '{{(index .NetworkSettings.Networks "tb_edge").MacAddress}}' "$cont")
peeridx=$(nsenter -t "$pid" -n ip -o link | grep -i "$mac" | grep -oP '@if\K\d+')
veth=$(ip -o link | awk -F': ' -v i="$peeridx" '$1==i{print $2}' | cut -d@ -f1)
[ -n "$veth" ] || { echo "veth for $app not found" >&2; exit 1; }

case $op in
  set)
    rate=$3
    # htb cap on egress TO the app (host->app = veth's egress) with a short queue so excess is
    # dropped rather than endlessly buffered; also mirror a cap on the app's own veth ingress.
    tc qdisc del dev "$veth" root 2>/dev/null || true
    tc qdisc add dev "$veth" root handle 1: htb default 10
    tc class add dev "$veth" parent 1: classid 1:10 htb rate "${rate}mbit" ceil "${rate}mbit" burst 15k
    tc qdisc add dev "$veth" parent 1:10 handle 10: bfifo limit 300k
    echo "cap $app ($veth) = ${rate} mbit"; ;;
  clear)
    tc qdisc del dev "$veth" root 2>/dev/null || true
    echo "cleared $app ($veth)"; ;;
  show)
    echo "$app -> $veth"; tc -s qdisc show dev "$veth"; ;;
  *) echo "usage: linkcap.sh set|clear|show <app> [rate]" >&2; exit 1;;
esac

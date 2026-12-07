#!/usr/bin/env bash
# Isolation evidence for the testbed (required before any attack run, PROJECT_BRIEF Sec. 4).
# For every testbed network, start a probe container attached ONLY to that network and try to
# leave it (IPv4 ICMP/TCP/HTTP, IPv6, the VM's own uplink address, the upstream gateway).
# Every probe must FAIL. A positive control on Docker's default (non-internal) bridge must SUCCEED,
# which proves the probes themselves work.
set -uo pipefail
IMG=alpine:3.20
docker pull -q $IMG >/dev/null
UPLINK_IP=$(ip -4 -o addr show enp3s0 | awk '{print $4}' | cut -d/ -f1)
GW_IP=$(ip -4 route | awk '/dev enp3s0 proto dhcp scope link/ {print $1; exit}')
PROBE='
echo "routes:"; ip route; ip -6 route 2>/dev/null | grep -v "^fe80" ;
t(){ if timeout 4 sh -c "$2" >/dev/null 2>&1; then echo "  REACHABLE   $1"; else echo "  blocked     $1"; fi; }
t "ICMP 1.1.1.1"                     "ping -c1 -W2 1.1.1.1"
t "TCP 1.1.1.1:443"                  "nc -z -w2 1.1.1.1 443"
t "HTTP archive.ubuntu.com"          "wget -q -T3 -O- http://archive.ubuntu.com"
t "DNS lookup example.com"           "nslookup example.com"
t "IPv6 ICMP 2606:4700:4700::1111"   "ping -6 -c1 -W2 2606:4700:4700::1111"
t "VM uplink '"$UPLINK_IP"' TCP 22"  "nc -z -w2 '"$UPLINK_IP"' 22"
t "upstream gw '"$GW_IP"'"           "ping -c1 -W2 '"$GW_IP"'"
'
echo "# Isolation check  $(date -u +%FT%TZ)  host=$(hostname)  kernel=$(uname -r)"
echo "uplink=$UPLINK_IP gateway=$GW_IP"
for n in tb_edge tb_shop tb_lms tb_book; do
  echo; echo "== network $n  internal=$(docker network inspect -f '{{.Internal}}' $n)  subnet=$(docker network inspect -f '{{(index .IPAM.Config 0).Subnet}}' $n)"
  docker run --rm --network "$n" $IMG sh -c "$PROBE"
done
echo; echo "== POSITIVE CONTROL: Docker default bridge (NOT internal), same probes"
echo "   This VM has no IPv4 default route, so internet probes fail even here. The decisive control"
echo "   rows are the VM uplink and upstream gateway: REACHABLE here, blocked on every tb_* network."
docker run --rm --network bridge $IMG sh -c "$PROBE" | grep -E "REACHABLE|blocked"
echo; echo "== host iptables: NAT/MASQUERADE rules mentioning testbed subnets (expect none)"
iptables -t nat -S | grep -E "172\.30\." || echo "  none"
echo "== host iptables: DOCKER isolation rules for testbed bridges"
iptables -S | grep -E "br-tb_" || echo "  (none found)"
ip6tables -S 2>/dev/null | grep -E "br-tb_" | head -8
echo "== IPv4 forwarding on host: $(sysctl -n net.ipv4.ip_forward)  (Docker needs it; isolation comes from DROP rules above)"

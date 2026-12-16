#!/usr/bin/env bash
# Blocks all outbound traffic except DNS and what /etc/allowed-domains.txt allows:
#   host or host:port   one host (default port 443)
#   10.1.2.0/24[:port]  an internal subnet (all ports and protocols, or one TCP port)
#   @public-internet    every public address; private ranges stay closed
# Runs as root on every container start. Fails closed: DROP is set first.
# Host names are looked up again every minute, because CDN addresses change.
set -euo pipefail
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
pidfile=/run/firewall-refresh.pid

# Stop the refresher of an earlier run before the set is rebuilt
if [[ -f $pidfile ]]; then
  old=$(cat "$pidfile")
  if grep -qa init-firewall "/proc/$old/cmdline" 2>/dev/null; then kill "$old" || true; fi
  rm -f "$pidfile"
fi

# The file may have Windows line endings after editing it there
entries() { tr -d '\r' < /etc/allowed-domains.txt | grep -vE '^[[:space:]]*(#|$)'; }

# Adds the current addresses of every host entry to the set
allow_hosts() {
  local entry host port ips ip
  while read -r entry; do
    [[ $entry == @public-internet || $entry == */* ]] && continue
    host=${entry%%:*}
    port=443
    [[ $entry == *:* ]] && port=${entry##*:}
    if [[ $host =~ ^[0-9.]+$ ]]; then
      ips=$host
    else
      ips=$(dig +short +time=3 +tries=2 A "$host" | grep -E '^[0-9.]+$' || true)
    fi
    [[ -n $ips ]] || echo "firewall: could not resolve $host" >&2
    for ip in $ips; do
      ipset add -exist allowed "$ip,tcp:$port"
    done
  done < <(entries)
}

for ipt in iptables ip6tables; do
  $ipt -P INPUT DROP
  $ipt -P FORWARD DROP
  $ipt -P OUTPUT DROP
  $ipt -F
  $ipt -A INPUT -i lo -j ACCEPT
  $ipt -A OUTPUT -o lo -j ACCEPT
  $ipt -A INPUT -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT
  $ipt -A OUTPUT -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT
done

while read -r ns; do
  iptables -A OUTPUT -d "$ns" -p udp --dport 53 -j ACCEPT
  iptables -A OUTPUT -d "$ns" -p tcp --dport 53 -j ACCEPT
done < <(awk '/^nameserver/ && $2 !~ /:/ {print $2}' /etc/resolv.conf)

ipset destroy allowed 2>/dev/null || true
ipset create allowed hash:ip,port
public=no
while read -r entry; do
  if [[ $entry == @public-internet ]]; then
    public=yes
  elif [[ $entry == */*:* ]]; then
    iptables -A OUTPUT -d "${entry%:*}" -p tcp --dport "${entry##*:}" -j ACCEPT
  elif [[ $entry == */* ]]; then
    iptables -A OUTPUT -d "$entry" -j ACCEPT
  fi
done < <(entries)
allow_hosts

iptables -A OUTPUT -m set --match-set allowed dst,dst -j ACCEPT
if [[ $public == yes ]]; then
  # Private, link-local, shared and multicast ranges are not "public"
  for net in 0.0.0.0/8 10.0.0.0/8 100.64.0.0/10 169.254.0.0/16 172.16.0.0/12 192.168.0.0/16 224.0.0.0/3; do
    iptables -A OUTPUT -d "$net" -j REJECT
  done
  iptables -A OUTPUT -j ACCEPT
fi
iptables -A OUTPUT -j REJECT
ip6tables -A OUTPUT -j REJECT

# Keeps running after this script and its terminal are gone
(
  trap '' HUP
  set +e
  while sleep "${REFRESH_SECONDS:-60}"; do allow_hosts; done
) </dev/null >/dev/null 2>&1 &
echo $! > "$pidfile"
echo "firewall: active"

#!/bin/sh
# Reparto de red del H500-s; lo llama /etc/init.d/packet_steering con el valor de
# network.globals.packet_steering. Las IRQ de eth0 van siempre en la CPU0, así que la
# CPU0 recibe y la CPU1 procesa (NAT). El script genérico no lo ve: solo cuenta hilos NAPI.
mask=2
[ "$1" = "0" ] && mask=0
for q in /sys/class/net/eth0/queues/rx-*/rps_cpus /sys/class/net/phy*-ap*/queues/rx-*/rps_cpus; do
	[ -w "$q" ] && echo $mask > "$q"
done
exit 0

---
description: Quick packet capture in the terminal
group: Network
---

## Capture traffic of one host
```bash
sudo tcpdump -i eth0 -nn host 10.10.10.5
```
`-i` is the network card, `-nn` shows numbers instead of names.

## Capture one port to a file
```bash
sudo tcpdump -i eth0 -w web.pcap port 80
```
`-w` saves packets, so you can open them in Wireshark.

## Read a saved file
```bash
tcpdump -nn -r web.pcap
```
`-r` reads a file instead of the network.

## Show the content as text
```bash
sudo tcpdump -i eth0 -A port 80
```
`-A` prints the packet content as text. It only helps with unencrypted traffic.

## See if ping reaches you
```bash
sudo tcpdump -i tun0 icmp
```
Useful in labs to check that a target can reach your machine.

## Detect and defend
Capturing leaves almost no trace. Use encrypted protocols, so captured traffic cannot be read.

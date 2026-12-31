---
description: Wireshark in the terminal
group: Network
---

## List the network cards
```bash
tshark -D
```
Prints the names to use with `-i`.

## Capture to a file
```bash
sudo tshark -i eth0 -c 500 -w capture.pcap
```
`-i` is the network card, `-c` stops after 500 packets, `-w` saves them.

## Read a file with a filter
```bash
tshark -r capture.pcap -Y "http.request"
```
`-r` reads a file, `-Y` uses the same display filters as Wireshark.

## Print only some fields
```bash
tshark -r capture.pcap -Y "dns.qry.name" -T fields -e ip.src -e dns.qry.name
```
`-T fields` with `-e` prints one column per field. This lists who asked for which name.

## Show who talks to whom
```bash
tshark -r capture.pcap -q -z conv,ip
```
`-z` prints statistics and `-q` hides the packets.

## Detect and defend
Capturing leaves almost no trace. Use encrypted protocols, so captured traffic cannot be read.

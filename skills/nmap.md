---
description: Find hosts, open ports and services
group: Network
---

## Find live hosts in a network
```bash
nmap -sn 10.10.10.0/24
```
`-sn` only checks which hosts answer. No ports are scanned.

## Scan all TCP ports
```bash
sudo nmap -p- -T4 --min-rate 1000 10.10.10.5 -oN ports.txt
```
`-p-` scans all 65535 ports, `-T4` is faster timing, `-oN` saves the result to a file.

## Detect services and versions on open ports
```bash
sudo nmap -sC -sV -p 22,80,445 10.10.10.5
```
`-sV` finds versions, `-sC` runs the default scripts. Use the open ports from the first scan.

## Scan the most common UDP ports
```bash
sudo nmap -sU --top-ports 50 10.10.10.5
```
`-sU` is a UDP scan. It is slow, so scan only a few ports.

## Guess the operating system
```bash
sudo nmap -O 10.10.10.5
```
`-O` needs root, and at least one open and one closed port for a good guess.

## Look for known vulnerabilities with scripts
```bash
sudo nmap --script vuln -p 80,445 10.10.10.5
```
Runs the scripts in the `vuln` category. Some can disturb a service: use it only in a lab.

## Scan a host that does not answer ping
```bash
sudo nmap -Pn 10.10.10.5
```
`-Pn` skips the ping check and scans anyway. Useful when a firewall blocks ping.

## Detect and defend
Port scans show up as many connections from one address in firewall and IDS logs. Close unused ports and filter the rest with a firewall.

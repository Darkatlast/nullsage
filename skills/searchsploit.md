---
description: Search the offline copy of Exploit-DB
group: Exploits
aliases: exploitdb
---

## Search for a product
```bash
searchsploit apache 2.4.49
```
All words must match. Use fewer words if nothing is found.

## Search only in titles
```bash
searchsploit -t vsftpd 2.3.4
```
`-t` searches titles, not file paths, so there are fewer wrong results.

## Read an entry
```bash
searchsploit -x 50383
```
`-x` opens the file. Always read an exploit before you use it.

## Copy an entry to this folder
```bash
searchsploit -m 50383
```
`-m` makes a copy that you can edit.

## Search from an nmap scan
```bash
nmap -sV -oX scan.xml 10.10.10.5
searchsploit --nmap scan.xml
```
Checks all services found by nmap.

## Detect and defend
Search for the software you run yourself. If there is an entry, update that software first.

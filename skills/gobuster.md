---
description: Find hidden folders, files and subdomains
group: Web
---

## Find folders on a website
```bash
gobuster dir -u http://10.10.10.5 -w /usr/share/wordlists/dirb/common.txt
```
`dir` searches for folders and files, `-u` is the address, `-w` the word list.

## Find files with certain endings
```bash
gobuster dir -u http://10.10.10.5 -w /usr/share/wordlists/dirb/common.txt -x php,txt,bak
```
`-x` also tries each word with these endings.

## Scan an HTTPS site with its own certificate
```bash
gobuster dir -u https://10.10.10.5 -w /usr/share/wordlists/dirb/common.txt -k
```
`-k` skips the certificate check.

## Find virtual hosts
```bash
gobuster vhost -u http://example.lab -w subdomains.txt --append-domain
```
Tries names in the `Host` header. `--append-domain` adds the domain to every word.

## Find subdomains with DNS
```bash
gobuster dns --domain example.lab -w subdomains.txt
```
Asks the DNS server for every name in the list. Older versions used `-d` for the domain.

## Go faster and save the result
```bash
gobuster dir -u http://10.10.10.5 -w /usr/share/wordlists/dirb/common.txt -t 30 -o found.txt
```
`-t` is the number of threads (default 10), `-o` the output file.

## Detect and defend
Thousands of 404 answers to one address in the web log are the sign. Remove backup files, require a login for admin pages and use rate limits.

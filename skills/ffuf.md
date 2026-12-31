---
description: Fast web fuzzing for pages, parameters and hosts
group: Web
---

## Find folders and files
```bash
ffuf -u http://10.10.10.5/FUZZ -w /usr/share/wordlists/dirb/common.txt
```
Every word from the list replaces `FUZZ`.

## Try file endings
```bash
ffuf -u http://10.10.10.5/FUZZ -w /usr/share/wordlists/dirb/common.txt -e .php,.txt,.bak
```
`-e` also tries each word with these endings.

## Hide useless results
```bash
ffuf -u http://10.10.10.5/FUZZ -w /usr/share/wordlists/dirb/common.txt -fc 403 -fs 1234
```
`-fc` hides a status code, `-fs` hides answers of this size in bytes.

## Find virtual hosts
```bash
ffuf -u http://10.10.10.5 -H "Host: FUZZ.example.lab" -w subdomains.txt -fs 1234
```
Set `-fs` to the size of the normal answer, so only different ones are shown.

## Test a login form
```bash
ffuf -u http://10.10.10.5/login -X POST -d "user=admin&pass=FUZZ" -H "Content-Type: application/x-www-form-urlencoded" -w passwords.txt -fc 401
```
`-X` is the method and `-d` the form data.

## Search inside found folders
```bash
ffuf -u http://10.10.10.5/FUZZ -w /usr/share/wordlists/dirb/common.txt -recursion -recursion-depth 2
```
`-recursion` also scans the folders it finds.

## Detect and defend
Many requests per second with random names are the sign. Use rate limits, and remove files that should not be public.

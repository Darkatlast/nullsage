---
description: Crack password hashes on the graphics card
group: Passwords
---

## Find the hash type
```bash
hashid -m hash.txt
```
`-m` also prints the matching hashcat mode number.

## Crack with a word list
```bash
hashcat -m 0 -a 0 hash.txt /usr/share/wordlists/rockyou.txt
```
`-m 0` is MD5, `-a 0` is a word list attack. Unpack rockyou first.

## Common modes for -m
`0` MD5, `100` SHA1, `1000` NTLM, `1400` SHA256, `1800` Linux sha512crypt, `3200` bcrypt, `5600` NetNTLMv2, `13100` Kerberoast, `22000` WPA.

## Show the cracked passwords
```bash
hashcat -m 0 hash.txt --show
```
Cracked hashes are remembered, so `--show` prints them again.

## Add rules for variations
```bash
hashcat -m 0 -a 0 hash.txt /usr/share/wordlists/rockyou.txt -r /usr/share/hashcat/rules/best66.rule
```
`-r` changes every word in many ways, for example adding numbers.

## Try all combinations of a pattern
```bash
hashcat -m 0 -a 3 hash.txt ?u?l?l?l?l?d?d
```
`-a 3` is a mask attack. `?u` is a capital letter, `?l` a small letter, `?d` a digit.

## Run in a virtual machine
A VM has no graphics card, so hashcat is slow or finds no device. John is often the easier choice there.

## Detect and defend
Cracking happens offline, so nothing is logged. Use long passwords, and slow, salted hashes such as bcrypt or Argon2.

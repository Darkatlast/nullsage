---
description: Crack password hashes on the processor
group: Passwords
---

## Crack a hash file with a word list
```bash
john --wordlist=/usr/share/wordlists/rockyou.txt hashes.txt
```
Unpack the list first: `sudo gunzip -k /usr/share/wordlists/rockyou.txt.gz`.

## Show the cracked passwords
```bash
john --show hashes.txt
```
John does not print a password twice, so use `--show` to see it again.

## Set the hash type
```bash
john --format=raw-md5 --wordlist=/usr/share/wordlists/rockyou.txt hashes.txt
```
`--format` is needed when John guesses the wrong type.

## List the supported hash types
```bash
john --list=formats
```
Prints all names that `--format` accepts.

## Crack Linux passwords from a lab machine
```bash
unshadow passwd.txt shadow.txt > hashes.txt
```
Joins copies of `/etc/passwd` and `/etc/shadow` into a file that John can read.

## Crack a ZIP file or SSH key
```bash
zip2john secret.zip > zip.hash
ssh2john id_rsa > ssh.hash
```
These helpers turn a protected file into a hash. Then run John on the new file.

## Try variations of every word
```bash
john --wordlist=/usr/share/wordlists/rockyou.txt --rules hashes.txt
```
`--rules` adds numbers, capital letters and similar changes.

## Detect and defend
Cracking happens offline, so nothing is logged. Use long passwords and slow hashes such as bcrypt or Argon2, and protect the files that hold the hashes.

---
description: Test logins for weak passwords
group: Passwords
---

## Test one user on SSH
```bash
hydra -l admin -P passwords.txt -t 4 ssh://10.10.10.5
```
`-l` is one user, `-P` a password list, `-t 4` four tries at once, as SSH often blocks more.

## Test many users with one password
```bash
hydra -L users.txt -p Summer2024 ssh://10.10.10.5
```
`-L` is a user list, `-p` one password. This is called password spraying.

## Test a web login form
```bash
hydra -l admin -P passwords.txt 10.10.10.5 http-post-form "/login.php:user=^USER^&pass=^PASS^:F=Login failed"
```
Three parts separated by `:`, the page, the form fields, and `F=` with a text that appears only when the login fails.

## Stop at the first valid login
```bash
hydra -l admin -P passwords.txt -f ftp://10.10.10.5
```
`-f` stops after the first valid login and password pair.

## Use another port
```bash
hydra -l admin -P passwords.txt -s 2222 ssh://10.10.10.5
```
`-s` sets the port when the service does not use its normal one.

## Get the rockyou password list ready
```bash
gunzip -k /usr/share/wordlists/rockyou.txt.gz
```
Kali stores the list compressed. `-k` keeps the original. It may need `sudo`.

## Detect and defend
Many failed logins from one address are the sign. Use account lockout or fail2ban, long passwords, two-factor login, and SSH keys instead of passwords.

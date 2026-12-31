---
description: Check WordPress sites
group: Web
---

## Basic scan
```bash
wpscan --url http://10.10.10.5
```
Shows the WordPress version, theme and other findings.

## Find users
```bash
wpscan --url http://10.10.10.5 --enumerate u
```
`u` lists user names.

## Find vulnerable plugins and themes
```bash
wpscan --url http://10.10.10.5 --enumerate vp,vt --api-token YOUR_TOKEN
```
`vp` is vulnerable plugins and `vt` vulnerable themes. Vulnerability details need a free API token and internet.

## Scan without updating
```bash
wpscan --url http://10.10.10.5 --no-update
```
Use it when your machine has no internet.

## Test a user's password
```bash
wpscan --url http://10.10.10.5 --usernames admin --passwords passwords.txt
```
Tries every password in the list for this user.

## Detect and defend
Update WordPress, its plugins and themes, and delete those you do not use. Limit login attempts and use two-factor login.

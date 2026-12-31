---
description: Collect information from Windows and Samba
group: Network
aliases: enum4linux-ng
---

## Collect everything
```bash
enum4linux -a 10.10.10.5
```
`-a` runs all simple checks: users, shares, groups and password rules.

## List users
```bash
enum4linux -U 10.10.10.5
```
Works when the server allows anonymous access.

## List shares
```bash
enum4linux -S 10.10.10.5
```
Then open a share with `smbclient`.

## Show the password rules
```bash
enum4linux -P 10.10.10.5
```
Check the lockout limit here before you test any passwords.

## Find users by their number
```bash
enum4linux -r 10.10.10.5
```
`-r` tries user IDs one by one. It can work when `-U` finds nothing.

## Use a known login
```bash
enum4linux -u student -p Password1 -a 10.10.10.5
```
`-u` is the user and `-p` the password.

## Detect and defend
Block anonymous (null session) access, turn off SMBv1 and allow port 445 only from networks that need it.

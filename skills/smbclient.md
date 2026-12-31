---
description: Open Windows and Samba shares
group: Network
aliases: smb
---

## List the shares
```bash
smbclient -L //10.10.10.5 -N
```
`-L` lists shares, `-N` uses no password.

## Open a share without a login
```bash
smbclient //10.10.10.5/public -N
```
Then use `ls`, `cd`, `get file.txt` and `exit`.

## Open a share with a login
```bash
smbclient //10.10.10.5/public -U student
```
`-U` is the user. It asks for the password.

## Download everything in a share
```bash
smbclient //10.10.10.5/public -N -c "recurse ON; prompt OFF; mget *"
```
`-c` runs commands: include folders, do not ask for each file, get all files.

## Detect and defend
Do not allow guest access, give each user only the shares they need, and log file access.

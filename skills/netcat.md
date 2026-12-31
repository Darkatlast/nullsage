---
description: Test connections and move data
group: Network
aliases: nc
---

## Check if a port is open
```bash
nc -nvz 10.10.10.5 80
```
`-z` only tests the port, `-v` shows the result, `-n` skips DNS.

## Read a service banner
```bash
nc -nv 10.10.10.5 22
```
Many services print their name and version when you connect.

## Listen on a port
```bash
nc -lvnp 4444
```
`-l` listens and `-p` sets the port. Useful to receive a connection in a lab.

## Send a file
```bash
nc -lvnp 9000 > received.txt
nc -nv -w 3 10.10.10.5 9000 < file.txt
```
Run the first command on the receiving machine and the second on the sender. `-w 3` ends it after 3 idle seconds.

## Send a web request by hand
```bash
printf 'HEAD / HTTP/1.0\r\n\r\n' | nc -nv 10.10.10.5 80
```
Shows the headers of the web server.

## Detect and defend
Netcat traffic is not encrypted, so it is easy to read in a capture. Block outgoing connections that are not needed, and watch for unknown listening ports with `ss -tlnp`.

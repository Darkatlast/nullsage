---
description: Capture and read network traffic
group: Network
---

## Start a capture
```bash
sudo wireshark
```
Double-click a network card to start. The red square stops the capture.

## Open a saved capture
```bash
wireshark -r capture.pcap
```
`-r` opens a file.

## Filter by address or port
Type `ip.addr == 10.10.10.5` or `tcp.port == 80` in the display filter bar. Join filters with `&&` and `||`.

## Find web requests and logins
`http.request` shows web requests, and `http.request.method == "POST"` shows sent forms. HTTPS content stays encrypted.

## Read a whole conversation
Right-click a packet and choose **Follow > TCP Stream** to see both sides as text.

## Find port scans
`tcp.flags.syn == 1 && tcp.flags.ack == 0` shows new connections. Many to different ports from one address look like a scan.

## Save files from traffic
**File > Export Objects > HTTP** lists the files that were sent over HTTP.

## Detect and defend
Capturing leaves almost no trace. Use encrypted protocols: HTTPS and SSH, not HTTP, FTP or Telnet.

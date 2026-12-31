---
description: Check a web server for known problems
group: Web
---

## Scan a web server
```bash
nikto -h http://10.10.10.5
```
`-h` is the address. It reports old software, dangerous files and missing headers.

## Scan another port
```bash
nikto -h 10.10.10.5 -p 8080
```
`-p` sets the port.

## Scan with HTTPS
```bash
nikto -h 10.10.10.5 -p 443 -ssl
```
`-ssl` forces HTTPS.

## Save a report
```bash
nikto -h http://10.10.10.5 -o report.html -Format htm
```
`-o` is the file and `-Format` its type.

## Limit the time
```bash
nikto -h http://10.10.10.5 -maxtime 10m
```
Stops after this time, because full scans can be long.

## Read the results
Treat each line as a hint and check it by hand. Nikto often reports things that are not a real problem.

## Detect and defend
Nikto is loud and easy to see in the logs. Update the web server, remove default files and add the missing security headers.

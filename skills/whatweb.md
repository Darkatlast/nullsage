---
description: Find out what a website is built with
group: Web
---

## Identify a website
```bash
whatweb http://10.10.10.5
```
Shows the web server, framework, CMS and versions.

## Show more details
```bash
whatweb -v http://10.10.10.5
```
`-v` explains every plugin that matched.

## Look harder
```bash
whatweb -a 3 http://10.10.10.5
```
`-a 3` sends more requests when it recognises something. The default `1` is the quietest.

## Scan a whole network
```bash
whatweb --no-errors 10.10.10.0/24
```
`--no-errors` hides hosts that do not answer.

## Detect and defend
Hide version numbers in server headers and pages. More important: keep the software up to date.

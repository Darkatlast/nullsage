---
description: Intercept, change and test web requests
group: Web
aliases: burp, burpsuit
---

## Start and set up the browser
```bash
burpsuite
```
Open **Proxy > Intercept** and click **Open browser**. That browser already sends its traffic through Burp and trusts its certificate.

## Use your own browser with Burp
Set the browser's HTTP and HTTPS proxy to `127.0.0.1` port `8080`. Open `http://burpsuite` in it, download the CA certificate and import it as an authority, so HTTPS pages work.

## Intercept and change a request
In **Proxy > Intercept** turn intercept on and load the page. Edit the request, then click **Forward** to send it or **Drop** to discard it.

## Repeat a request with changes (Repeater)
Right-click a request in **Proxy > HTTP history**, choose **Send to Repeater** (Ctrl+R), change a value and click **Send**. Best tool for testing one parameter by hand.

## Try many values automatically (Intruder)
Send a request to **Intruder** (Ctrl+I), mark the value with **Add §**, load a list under payloads and start the attack. Compare status and length to find the odd one. The Community edition is slowed down.

## Limit the scope
Under **Target > Scope** add only the site you may test, then filter the HTTP history to in-scope items. It keeps you from touching other sites.

## Decode and compare
**Decoder** converts Base64, URL and hex text. **Comparer** shows the differences between two responses.

## Detect and defend
Never trust what the browser sends: check every value on the server. Rate limits and a web application firewall slow down automated attacks.

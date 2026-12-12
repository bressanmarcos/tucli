# Security Policy

## Reporting a vulnerability

Please report security issues privately through GitHub's private
vulnerability reporting for this repository (Security tab → "Report a
vulnerability"), rather than opening a public issue.

## Never share credentials

`tucli` deals with app keys/secrets, local keys, and session tokens.
**Never** paste any of these, or real device IDs or IPs, into issues,
pull requests, logs, or screenshots, including in security reports.
Redact them first; a report is just as useful with placeholders
(`YOUR_DEV_ID`, `192.168.XX.YY`, `YOUR_LOCAL_KEY`).

If you accidentally exposed a credential, treat it as compromised:
rotate it (for a local key, re-pairing the device generates a new one)
and then let us know privately so the history can be cleaned up.

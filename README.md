A saved WKS line is an address, a protocol, and decimal ports; a service name is not a port.

[![Checks](https://github.com/bde-labs/wks-rr-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/wks-rr-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero dependencies](https://img.shields.io/badge/dependencies-zero-green) ![MIT](https://img.shields.io/badge/license-MIT-blue)

## Quickstart

```sh
uvx --from git+https://github.com/bde-labs/wks-rr-check wks-rr-check samples/clean.txt
pipx install git+https://github.com/bde-labs/wks-rr-check
python3 -B -m wks_rr_check samples/clean.txt
```

The clean sample prints:

```text
wks 10.0.0.51 6 25
```

## What it checks

The file contains one RDATA line: four decimal IPv4 address groups, a decimal protocol or TCP or UDP, and optional decimal ports. Numeric values range from 0 to 255 and have no leading zeros. Ports retain their input order.

## Scope and non-goals

The checker is offline. It does not query DNS, open sockets, build bitmaps, or check assigned port meanings. It does not accept service names, other protocol names, owner names, TTL, class, quotes, or escapes.

## Contributing

Issues, fixtures, and pull requests are welcome.

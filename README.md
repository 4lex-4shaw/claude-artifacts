# Research artifacts

Hosted copies of interactive pages originally built in Claude Cowork, plus the latest local build of the S&P 500 Factor Dashboard.

Live site: https://4lex-4shaw.github.io/claude-artifacts/

## Pages

| Page | Data as of | URL |
|---|---|---|
| S&P 500 Factor Dashboard | prices through 4 Dec 2026 close | https://4lex-4shaw.github.io/claude-artifacts/artifacts/sp500-factor-dashboard/ |
| ZORI Rent Explorer | Zillow rents through August 2026 (release 16 Sep 2026) | https://4lex-4shaw.github.io/claude-artifacts/artifacts/zori-rent-explorer/ |
| Earnings Dashboard | 2 Aug 2026, 8:30 PM ET (no longer refreshed) | https://4lex-4shaw.github.io/claude-artifacts/artifacts/earnings-dashboard/ |
| S&P 500 realized vs implied vol | Aug 2021 – Aug 2026, snapshot 13 Aug 2026 | https://4lex-4shaw.github.io/claude-artifacts/artifacts/spx-realized-vs-implied-vol/ |
| S&P 500 Chart Cycler | closes through 31 Jul 2026 | https://4lex-4shaw.github.io/claude-artifacts/artifacts/sp500-chart-cycler/ |
| CPI methodology study | data through June 2026, built 19 Jul 2026 | https://4lex-4shaw.github.io/claude-artifacts/artifacts/cpi-methodology-study/ |
| Blind activity tracker | 12 Aug 2026 snapshot (no longer refreshed) | https://4lex-4shaw.github.io/claude-artifacts/artifacts/blind-activity-tracker/ |

Each page is a self-contained HTML file with its data embedded. No large raw datasets, secrets, or `.env` files are in this repo.

## Daily refresh (still on Claude)

The S&P 500 Factor Dashboard is still refreshed by a Claude cloud routine. That job has not been moved. When it is, the rebuild scripts in [`tools/sp500-factor-dashboard/`](tools/sp500-factor-dashboard/) (`refresh.py`, `make_snippets.py`, and the runbook) are the starting point. New dated builds should be committed here and copied to `artifacts/sp500-factor-dashboard/index.html`.

The monthly ZORI refresh has also not been moved yet.

## What was left out

Personal health records, payroll data, credentials, and other private files from Claude sessions were not published. The S&P 500 three-statement models are a separate project and are not in this repo.

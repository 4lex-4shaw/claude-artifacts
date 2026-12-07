# S&P 500 Factor Dashboard — daily refresh runbook

Everything the dashboard needs is embedded in the previous day's HTML (a `<script id="dashdata">` JSON block:
dates, daily returns for 14 tickers, six Fama-French factors, the daily risk-free rate). A refresh appends the
new observations, rolls the 15-year window to today, and republishes. No local shell on the user's computer is
needed; data comes through the built-in browser pane (Yahoo, FRED, Dartmouth), the rebuild runs in the cloud
workspace, and the outputs go to the hosted artifact and the user's folder.

## Where things live
- User folder (connected to the task): `C:\Users\Alex Forshaw\Desktop\SP500_Models\`
  - `SP500_Factor_Dashboard_latest.html` — previous build (input); overwrite with the new build (output)
  - `SP500_Factor_Dashboard_YYYY-MM-DD.html` — dated copy of each build
  - `factor_dashboard_tools\refresh.py`, `make_snippets.py`, `RUNBOOK.md` — this toolkit
- Hosted artifact (update in place, same URL): https://claude.ai/artifact/M35U6GzGD5DYwrb75E8wJi
  Publishing from a new conversation requires reading it first: Artifact `action:"read"` with that `url`,
  then Artifact publish with `file_path` = artifact.html and the same `url`. Do not pass a favicon.

## Conventions (do not change)
- Prices: Yahoo chart API, split/dividend-adjusted closes; daily return = adj[t]/adj[t-1] − 1, 9 dp.
  Drop a bar for a session still in progress; the dashboard ends on the last settled US close.
  Tickers: SPY ^GSPC ^SP500TR SPYV SPYG SPLV SPHB SPHQ SPMO SPGP RSP XLG SPYD SPHD.
  If Yahoo returns a null daily bar, fall back to `meta.chartPreviousClose` from a `range=1d` request for that
  ticker (the official previous close) and compute the return from that; note it in the summary.
- Risk-free: FRED DGS1MO (percent). Daily = (1+y/100)^(1/252) − 1, forward-filled when FRED is missing.
- Fama-French: Ken French daily 5-factor (2x3) + momentum files, values stored as decimals (bp/10000).
  The library is rebuilt monthly and can revise history; the FF snippet compares monthly sums with the
  previous build and returns only rows for changed months plus rows after the previous ff_end.
- Window: from (run date − 15 years) to the last settled close. Every stat in the page is computed live in JS.

## Steps
1. Stage from the user folder: `SP500_Factor_Dashboard_latest.html`, and `factor_dashboard_tools/refresh.py`,
   `make_snippets.py` (device_stage_files with the Windows paths). Copy them to the working directory.
2. `python3 make_snippets.py --prev SP500_Factor_Dashboard_latest.html --outdir snip` — prints the previous
   as-of dates and writes `snip/fetch_prices.js`, `snip/fetch_fred.js`, `snip/fetch_ff.js`.
3. Built-in browser pane:
   a. preview_start `https://query1.finance.yahoo.com/v8/finance/chart/SPY?range=5d&interval=1d`, then run
      `fetch_prices.js` with the JavaScript tool. Result: `{meta, prices, overlap, divs}`. Check `overlap`
      returns match the previous build (the last 3 dates; differences should be < 1e-6 — if larger, Yahoo revised
      a close: pass those dates in `prices` too, refresh.py only appends dates after the previous end, so instead
      note the revision in the summary). `prices` holds only new settled dates; may be empty on weekends/holidays.
   b. navigate to `https://fred.stlouisfed.org/series/DGS1MO`, run `fetch_fred.js` → CSV text; take every
      row with a value (skip blanks).
   c. navigate to `https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html`, run
      `fetch_ff.js` → `{build, last, changed_months, rows}`. Usually `rows` is empty. When the library has been
      rebuilt (new `build` tag), `rows` carries the revised months and the new month.
   Sites are pre-approved for the browser pane; if one asks for access, request it with scope "site".
4. Write `inputs.json` (see the docstring in refresh.py): `prices` = the new dates from 3a (each with all 14
   tickers), `fred` = rows from 3b, `ff` = `rows` from 3c, `ff_end` = `last` from 3c, `ff_build` = `build`.
5. `python3 refresh.py --prev SP500_Factor_Dashboard_latest.html --inputs inputs.json --run-date <today, ET>
   --out SP500_Factor_Dashboard_<today>.html --artifact artifact.html`. It asserts calendar consistency and
   prints the new window and as-of dates.
6. Verify: render `SP500_Factor_Dashboard_<today>.html` in headless Chromium (Playwright is installed:
   `chromium.launch()`; wait ~1.5 s; read `#stamp` text and the `.tile` texts; confirm no page errors and that
   the stamp's price date equals the last settled close).
7. Deliver: copy the dated file to `/mnt/user-data/outputs/`, SendUserFile it; device_commit_files it to the
   user folder as both `SP500_Factor_Dashboard_<today>.html` and `SP500_Factor_Dashboard_latest.html`
   (force=true for the latter). Artifact: read the URL above, then publish `artifact.html` with that `url`,
   label "Through <date> close".
8. SendUserMessage a 3–5 sentence summary: window, last settled close, the day's SPY move and the best/worst
   sleeves that day, headline tiles (S&P p.a., best/weakest factor vs index, factors beating index), FF and RF
   as-of dates, and any data caveats (null bars, revisions, library rebuild).

## If something is unavailable
- Browser pane offline / computer not reachable: stop and report; do not fabricate data.
- Yahoo blocks the query1 host: try query2. FRED/Dartmouth: retry once; if still failing, run with what is
  available (refresh.py accepts empty sections) and say so.

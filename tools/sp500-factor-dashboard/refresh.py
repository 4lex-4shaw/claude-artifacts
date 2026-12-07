#!/usr/bin/env python3
"""
Daily refresh for the S&P 500 Factor Performance Dashboard.

Self-contained: takes the previous dashboard HTML (which embeds all data in the
<script id="dashdata"> block) and an inputs JSON, and writes a new HTML with the
15-year window rolled to the run date and any new observations appended.

    python3 refresh.py --prev PREV.html --inputs inputs.json --run-date YYYY-MM-DD \
        --out index.html --artifact artifact.html

inputs.json (every key optional):
{
  "prices":  {"2026-09-30": {"SPY": 0.00123, "^GSPC": ..., ... 14 tickers ...}, ...},
             # daily simple returns from split/dividend-adjusted closes, 9 dp,
             # only for dates AFTER the previous file's last date; every ticker must be present
  "fred":    {"2026-09-29": 4.04, ...},          # DGS1MO percent yields, any dates (new or revised)
  "ff":      {"2026-09-01": [mktrf, smb, hml, rmw, cma, mom], ...},  # basis points (int), new or revised rows
  "ff_end":  "2026-08-31",                       # last date the Ken French daily files cover
  "ff_build": "202608",                          # CRSP database tag from the file header
  "price_end": "2026-09-29"                      # last settled close being appended (defaults to last price date)
}

Conventions (must match the original build):
  * price returns: adjclose[t]/adjclose[t-1]-1, rounded to 9 dp
  * RF daily = (1 + DGS1MO/100)^(1/252) - 1, rounded to 9 dp, forward-filled on days FRED is missing
  * Fama-French values stored as decimals with 6 dp (bp / 10000); None after ff_end
  * window: START = run date minus 15 years (first trading day on/after), END = price_end
"""
import argparse, json, re, datetime as dt

TICKERS = ['SPY', '^GSPC', '^SP500TR', 'SPYV', 'SPYG', 'SPLV', 'SPHB', 'SPHQ', 'SPMO', 'SPGP', 'RSP', 'XLG', 'SPYD', 'SPHD']
FF_KEYS = ['ff_Mkt-RF', 'ff_SMB', 'ff_HML', 'ff_RMW', 'ff_CMA', 'ff_Mom']
MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']


def nice(d):
    y, m, dd = d.split('-')
    return f"{int(dd)} {MONTHS[int(m) - 1]} {y}"


def rf_daily(yield_pct):
    return round((1 + yield_pct / 100) ** (1 / 252) - 1, 9)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--prev', required=True)
    ap.add_argument('--inputs', default=None)
    ap.add_argument('--run-date', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--artifact', default=None)
    a = ap.parse_args()

    html = open(a.prev, encoding='utf-8').read()
    m = re.search(r'<script id="dashdata" type="application/json">(.*?)</script>', html, re.S)
    D = json.loads(m.group(1))
    inp = json.load(open(a.inputs)) if a.inputs else {}

    dates = list(D['dates'])
    R = {k: list(v) for k, v in D['returns'].items()}
    old_last = dates[-1]

    # ---- append new price dates ----
    new_px = sorted(d for d in inp.get('prices', {}) if d > old_last)
    for d in new_px:
        row = inp['prices'][d]
        missing = [t for t in TICKERS if t not in row]
        assert not missing, f'{d}: missing tickers {missing}'
        dates.append(d)
        for t in TICKERS:
            R[t].append(round(float(row[t]), 9))
        for k in FF_KEYS + ['RF']:
            R[k].append(None)
    price_end = inp.get('price_end', dates[-1])
    assert price_end == dates[-1], (price_end, dates[-1])

    # ---- Fama-French overrides / additions ----
    ff_end = inp.get('ff_end', D['asOf']['ff'])
    ff = inp.get('ff', {})
    idx = {d: i for i, d in enumerate(dates)}
    for d, vals in ff.items():
        assert d in idx, f'FF date {d} not in price calendar'
        assert len(vals) == 6, d
        for k, v in zip(FF_KEYS, vals):
            R[k][idx[d]] = round(int(v) / 10000, 6)
    for i, d in enumerate(dates):
        if d > ff_end:
            for k in FF_KEYS:
                R[k][i] = None
        else:
            for k in FF_KEYS:
                assert R[k][i] is not None, f'FF value missing on {d} ({k})'

    # ---- risk-free ----
    fred = {d: float(v) for d, v in inp.get('fred', {}).items() if v not in (None, '')}
    rf_end = D['asOf']['rf']
    if fred:
        rf_end = max(rf_end, max(fred))
    # rebuild RF forward from the earliest FRED date supplied (or from the first None)
    start_i = None
    if fred:
        first = min(fred)
        start_i = next((i for i, d in enumerate(dates) if d >= first), None)
    first_none = next((i for i, v in enumerate(R['RF']) if v is None), None)
    if first_none is not None:
        start_i = first_none if start_i is None else min(start_i, first_none)
    if start_i is not None:
        last_val = None
        for i in range(start_i, len(dates)):
            d = dates[i]
            if d in fred:
                last_val = rf_daily(fred[d])
            elif last_val is None:
                # keep the existing value if we have one, else carry the previous day's
                last_val = R['RF'][i] if R['RF'][i] is not None else R['RF'][i - 1]
            R['RF'][i] = last_val
    assert all(v is not None for v in R['RF']), 'RF has gaps'

    # ---- roll the 15-year window ----
    run = dt.date.fromisoformat(a.run_date)
    start_target = run.replace(year=run.year - 15).isoformat()
    keep = [i for i, d in enumerate(dates) if d >= start_target]
    dates = [dates[i] for i in keep]
    R = {k: [v[i] for i in keep] for k, v in R.items()}

    coverage = {}
    for k, s in R.items():
        valid = [d for d, v in zip(dates, s) if v is not None]
        coverage[k] = {'first': valid[0], 'last': valid[-1], 'n': len(valid)}

    D['generated'] = dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
    D['dates'] = dates
    D['returns'] = R
    D['asOf'] = {'prices': price_end, 'ff': ff_end, 'rf': rf_end, 'priceNote': 'last settled US market close'}
    D['coverage'] = coverage
    if inp.get('ff_build'):
        D['ffBuild'] = inp['ff_build']

    js = json.dumps(D, separators=(',', ':'), ensure_ascii=False)
    out = html[:m.start(1)] + js + html[m.end(1):]
    out = re.sub(r'Daily data, \d{1,2} \w{3} \d{4} – \d{1,2} \w{3} \d{4} \(last settled close\)',
                 f'Daily data, {nice(dates[0])} – {nice(dates[-1])} (last settled close)', out)
    open(a.out, 'w', encoding='utf-8').write(out)

    if a.artifact:
        h = out
        h = re.sub(r'<script type="application/json" id="cowork-artifact-meta">.*?</script>\s*', '', h, flags=re.S)
        h = re.sub(r'^\s*<!DOCTYPE html>\s*', '', h)
        h = re.sub(r'<html[^>]*>\s*', '', h, count=1).replace('</html>', '')
        h = re.sub(r'<head>\s*', '', h, count=1).replace('</head>', '')
        h = re.sub(r'<meta charset="utf-8">\s*|<meta name="viewport"[^>]*>\s*', '', h)
        h = re.sub(r'<body[^>]*>\s*', '', h, count=1).replace('</body>', '')
        open(a.artifact, 'w', encoding='utf-8').write(h)

    print(json.dumps({'window': [dates[0], dates[-1]], 'n': len(dates), 'appended': new_px,
                      'asOf': D['asOf'], 'ff_rows_applied': len(ff), 'fred_rows': len(fred),
                      'SPY_last3': R['SPY'][-3:], 'RF_last3': R['RF'][-3:]}, indent=1))


if __name__ == '__main__':
    main()

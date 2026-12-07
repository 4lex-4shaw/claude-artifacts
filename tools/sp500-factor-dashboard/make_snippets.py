#!/usr/bin/env python3
"""Generate the browser-pane snippets for one refresh run from the previous dashboard HTML.
    python3 make_snippets.py --prev PREV.html --outdir DIR
Writes DIR/fetch_prices.js, DIR/fetch_fred.js, DIR/fetch_ff.js and prints the previous as-of dates.
Each snippet is pasted into the built-in browser's JavaScript tool on the right origin and returns a compact JSON.
"""
import argparse, json, re
from collections import defaultdict

ap = argparse.ArgumentParser(); ap.add_argument('--prev', required=True); ap.add_argument('--outdir', required=True)
a = ap.parse_args()
h = open(a.prev, encoding='utf-8').read()
D = json.loads(re.search(r'<script id="dashdata" type="application/json">(.*?)</script>', h, re.S).group(1))
last_px, ff_end, rf_end = D['asOf']['prices'], D['asOf']['ff'], D['asOf']['rf']

# ---- prices ----
px = r"""
const LAST = '%s';
const tickers = ['SPY','^GSPC','^SP500TR','SPYV','SPYG','SPLV','SPHB','SPHQ','SPMO','SPGP','RSP','XLG','SPYD','SPHD'];
const fmt = ts => new Date(ts*1000).toLocaleDateString('en-CA', {timeZone:'America/New_York'});
const p1 = Math.floor((new Date(LAST+'T00:00:00Z').getTime()/1000) - 8*86400);
const p2 = Math.floor(Date.now()/1000) + 3600;
const prices = {}, overlap = {}, divs = {}; let meta = null;
for (const t of tickers) {
  const j = await fetch(`https://query1.finance.yahoo.com/v8/finance/chart/${encodeURIComponent(t)}?period1=${p1}&period2=${p2}&interval=1d&events=div%%2Csplits`, {cache:'no-store'}).then(r=>r.json());
  const r = j.chart.result[0];
  let ts = r.timestamp, adj = r.indicators.adjclose[0].adjclose;
  const open = r.meta.currentTradingPeriod && r.meta.regularMarketTime < r.meta.currentTradingPeriod.regular.end;
  if (t === 'SPY') meta = {open, lastBar: fmt(ts[ts.length-1]), now: new Date().toISOString()};
  if (open && fmt(ts[ts.length-1]) === fmt(Date.now()/1000)) { ts = ts.slice(0,-1); adj = adj.slice(0,-1); }
  const d = ts.map(fmt);
  divs[t] = r.events?.dividends ? Object.values(r.events.dividends).map(x=>fmt(x.date)) : [];
  for (let i = 1; i < d.length; i++) {
    if (adj[i] == null || adj[i-1] == null) { (prices[d[i]] ||= {})[t] = null; continue; }
    const v = +(adj[i]/adj[i-1]-1).toFixed(9);
    if (d[i] > LAST) (prices[d[i]] ||= {})[t] = v; else (overlap[d[i]] ||= {})[t] = v;
  }
}
const ok = Object.keys(overlap).sort().slice(-3); for (const k of Object.keys(overlap)) if (!ok.includes(k)) delete overlap[k];
JSON.stringify({meta, prices, overlap, divs});
""" % last_px

# ---- FRED ----
fred = "await fetch('https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS1MO&cosd=%s',{cache:'no-store'}).then(r=>r.text())" % rf_end

# ---- Fama-French: embed previous monthly bp sums so the browser returns only what changed ----
keys = ['ff_Mkt-RF', 'ff_SMB', 'ff_HML', 'ff_RMW', 'ff_CMA', 'ff_Mom']
old = defaultdict(lambda: [0] * 6); cnt = defaultdict(int)
for i, d in enumerate(D['dates']):
    if D['returns'][keys[0]][i] is None: continue
    ym = d[:4] + d[5:7]; cnt[ym] += 1
    for j, k in enumerate(keys): old[ym][j] += round(D['returns'][k][i] * 1e4)
first_month = min(old)  # the window's first month is usually partial; skip it
old_full = {ym: v for ym, v in old.items() if ym != first_month}
ff = r"""
const OLD = %s;   // month -> [MktRF,SMB,HML,RMW,CMA,Mom] bp sums in the previous build
const PREV_END = '%s';
async function unzipFirst(url){const buf=new Uint8Array(await fetch(url,{cache:'no-store'}).then(r=>r.arrayBuffer()));const dv=new DataView(buf.buffer);const method=dv.getUint16(8,true),nameLen=dv.getUint16(26,true),extraLen=dv.getUint16(28,true);let eocd=buf.length-22;while(dv.getUint32(eocd,true)!==0x06054b50)eocd--;const cdOff=dv.getUint32(eocd+16,true);const compSize=dv.getUint32(cdOff+20,true);const data=buf.slice(30+nameLen+extraLen,30+nameLen+extraLen+compSize);if(method===0)return new TextDecoder().decode(data);return await new Response(new Blob([data]).stream().pipeThrough(new DecompressionStream('deflate-raw'))).text();}
const base='https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/';
const f5=await unzipFirst(base+'F-F_Research_Data_5_Factors_2x3_daily_CSV.zip');
const mom=await unzipFirst(base+'F-F_Momentum_Factor_daily_CSV.zip');
const build=(f5.match(/using the (\d{6}) CRSP/)||[])[1];
const m={};for(const line of mom.split(/\r?\n/)){const x=line.match(/^(\d{8}),\s*(-?[\d.]+)/);if(x)m[x[1]]=Math.round(+x[2]*100);}
const monthly={}, all={}; let last=null;
for(const line of f5.split(/\r?\n/)){const x=line.match(/^(\d{8}),(.*)$/);if(!x||x[1]<'20110901')continue;const v=x[2].split(',').map(s=>Math.round(+s.trim()*100));const r=[v[0],v[1],v[2],v[3],v[4],m[x[1]]];if(r.some(z=>z==null||isNaN(z)))throw new Error('bad row '+x[1]);last=x[1];const ym=x[1].slice(0,6);monthly[ym]=monthly[ym]||[0,0,0,0,0,0];r.forEach((z,j)=>monthly[ym][j]+=z);all[x[1]]=r;}
const lastIso=`${last.slice(0,4)}-${last.slice(4,6)}-${last.slice(6)}`;
const changed=Object.keys(OLD).filter(ym=>monthly[ym]&&OLD[ym].some((z,j)=>z!==monthly[ym][j])).sort();
const rows={};for(const [d,r] of Object.entries(all)){const ym=d.slice(0,6);const iso=`${d.slice(0,4)}-${d.slice(4,6)}-${d.slice(6)}`;if(changed.includes(ym)||iso>PREV_END)rows[iso]=r;}
JSON.stringify({build,last:lastIso,changed_months:changed,new_rows_from:PREV_END,rows});
""" % (json.dumps(old_full, separators=(',', ':')), ff_end)

import os
os.makedirs(a.outdir, exist_ok=True)
open(f'{a.outdir}/fetch_prices.js', 'w').write(px.strip() + '\n')
open(f'{a.outdir}/fetch_fred.js', 'w').write(fred + '\n')
open(f'{a.outdir}/fetch_ff.js', 'w').write(ff.strip() + '\n')
print(json.dumps({'prev_prices': last_px, 'prev_ff': ff_end, 'prev_rf': rf_end, 'prev_window': [D['dates'][0], D['dates'][-1]]}))

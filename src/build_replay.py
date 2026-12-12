"""Collect and build an interactive replay of the 2025 Abu Dhabi Grand Prix."""
from __future__ import annotations
import csv,json,hashlib,urllib.parse,urllib.request
from pathlib import Path
from datetime import datetime,timezone,timedelta
import pandas as pd,numpy as np

ROOT=Path(__file__).resolve().parents[1];RAW=ROOT/'data/raw/openf1';PROC=ROOT/'data/processed';OUT=ROOT/'outputs';DOC=ROOT/'docs';SESSION=9839;STEP_SECONDS=15
def fetch(endpoint,params):
    query=urllib.parse.urlencode(params);key=hashlib.sha256(query.encode()).hexdigest()[:10];p=RAW/f'{endpoint}_{key}.json';RAW.mkdir(parents=True,exist_ok=True)
    if p.exists():return json.loads(p.read_text(encoding='utf-8'))
    url='https://api.openf1.org/v1/'+endpoint+'?'+query
    req=urllib.request.Request(url,headers={'User-Agent':'F1RaceReplayPortfolio/1.0'})
    with urllib.request.urlopen(req,timeout=120) as r:b=r.read()
    p.write_bytes(b);return json.loads(b)
def save_csv(path,rows):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]) if rows else ['empty']);w.writeheader();w.writerows(rows)
def parse_time(v):return pd.to_datetime(v,utc=True,format='mixed')

def main():
    for p in (RAW,PROC,OUT,DOC):p.mkdir(parents=True,exist_ok=True)
    session=fetch('sessions',{'session_key':SESSION})[0]
    if session['session_name']!='Race' or session['circuit_short_name']!='Yas Marina Circuit':raise ValueError('Unexpected session metadata')
    drivers=fetch('drivers',{'session_key':SESSION});pos=fetch('position',{'session_key':SESSION});intervals=fetch('intervals',{'session_key':SESSION});stints=fetch('stints',{'session_key':SESSION});laps=fetch('laps',{'session_key':SESSION})
    names={int(x['driver_number']):x for x in drivers}
    p_df=pd.DataFrame(pos);i_df=pd.DataFrame(intervals);l_df=pd.DataFrame(laps)
    for df in (p_df,i_df,l_df):df['date']=parse_time(df['date']) if 'date' in df else parse_time(df['date_start'])
    numbers=sorted(set(int(x) for x in p_df.driver_number.unique())&set(int(x) for x in i_df.driver_number.unique()))
    if len(numbers)<18:raise ValueError(f'Unexpectedly sparse driver coverage: {len(numbers)}')
    start=min(p_df.date.min(),i_df.date.min());end=max(p_df.date.max(),i_df.date.max())
    stamps=pd.date_range(start.floor('s'),end.ceil('s'),freq=f'{STEP_SECONDS}s',tz='UTC')
    frames=[];timeline=[]
    for ts in stamps:
        frame=[]
        for num in numbers:
            pp=p_df[p_df.driver_number==num].sort_values('date');ii=i_df[i_df.driver_number==num].sort_values('date');ll=l_df[l_df.driver_number==num].sort_values('date')
            pidx=np.searchsorted(pp.date.astype('int64').to_numpy(),ts.value,side='right')-1
            iidx=np.searchsorted(ii.date.astype('int64').to_numpy(),ts.value,side='right')-1
            lidx=np.searchsorted(ll.date.astype('int64').to_numpy(),ts.value,side='right')-1
            if pidx<0:continue
            pr=pp.iloc[pidx];pg=float((ts-pr.date).total_seconds())
            gap=None;itl=None;ig=None
            if iidx>=0:
                ir=ii.iloc[iidx];ig=float((ts-ir.date).total_seconds())
                if ig<=45:
                    gap=ir.get('gap_to_leader');itl=ir.get('interval')
            lap=int(ll.iloc[lidx].lap_number) if lidx>=0 else 0
            st=next((x for x in stints if int(x['driver_number'])==num and int(x['lap_start'])<=lap<=int(x['lap_end'])),None)
            d=names[num]
            frame.append({'driver_number':num,'driver':d.get('name_acronym') or str(num),'driver_name':d.get('full_name',''),'team':d.get('team_name',''),'team_colour':d.get('team_colour','777777'),'position':int(pr.position),'gap_to_leader':gap,'interval':itl,'gap_age_s':round(ig,1) if ig is not None else None,'position_age_s':round(pg,1),'lap':lap,'compound':st.get('compound','') if st else '', 'stint':int(st['stint_number']) if st else None,'tyre_age_start':int(st['tyre_age_at_start']) if st and st.get('tyre_age_at_start') is not None else None})
        frame.sort(key=lambda x:(x['position'],x['driver']))
        frames.append(frame);timeline.append(ts.isoformat())
    # Keep all source records in normalized CSV ledgers and bound HTML size with 15-second frames.
    save_csv(PROC/'position_changes.csv',pos);save_csv(PROC/'interval_samples.csv',intervals);save_csv(PROC/'tyre_stints.csv',stints);save_csv(PROC/'lap_timing.csv',laps)
    replay={'session':session,'step_seconds':STEP_SECONDS,'timeline':timeline,'frames':frames,'drivers':[{k:v for k,v in x.items() if k in ('driver_number','name_acronym','full_name','team_name','team_colour')} for x in drivers]}
    OUT.joinpath('replay_data.json').write_text(json.dumps(replay,separators=(',',':')),encoding='utf-8')
    make_html(replay)
    per_driver=i_df.groupby('driver_number').date.max()
    quality=[{'check':'Position records','status':'PASS','value':len(pos),'detail':f'{len(numbers)} drivers represented in position and interval streams.'},{'check':'Interval samples','status':'PASS' if len(intervals)>10000 else 'REVIEW','value':len(intervals),'detail':'Gap samples aligned as-of to 15-second replay frames; stale gaps older than 45 seconds are hidden.'},{'check':'Tyre stints','status':'PASS' if len(stints)>20 else 'REVIEW','value':len(stints),'detail':'Compound and lap range retained for each source stint.'},{'check':'Replay coverage','status':'PASS','value':f'{len(timeline)} frames from {timeline[0]} to {timeline[-1]}','detail':f'{STEP_SECONDS}-second interval; event-driven position changes carried forward.'},{'check':'Gap feed coverage','status':'REVIEW','value':f"latest per-driver gap update ranges {per_driver.min().isoformat()}–{per_driver.max().isoformat()}",'detail':'Coverage differs by driver. For example, leader VER gaps last update at 14:28:06 UTC; the UI blanks that driver’s gap after 45 seconds without a new sample.'}]
    save_csv(PROC/'data_quality_checks.csv',quality)
    manifest=[]
    for p in sorted(RAW.glob('*.json')):manifest.append({'file':p.name,'size_bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
    save_csv(PROC/'source_file_manifest.csv',manifest)
    write_docs(session,len(pos),len(intervals),len(stints),len(laps),len(numbers),len(timeline))
    print(f"{session['circuit_short_name']} {session['year']} race; drivers={len(numbers)} positions={len(pos)} intervals={len(intervals)} stints={len(stints)} laps={len(laps)} frames={len(timeline)}")

def make_html(replay):
    payload=json.dumps(replay,separators=(',',':'))
    html='''<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Abu Dhabi 2025 Race Replay</title><style>
    :root{--bg:#0b1118;--panel:#15212c;--muted:#95a4b2;--line:#2b3b49;--red:#e10600;--white:#f3f6f8}*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--white);font:15px Segoe UI,Arial,sans-serif}header{padding:24px 4vw;background:linear-gradient(115deg,#111a23,#202d38)}h1{margin:0 0 6px;color:#fff;font-size:clamp(23px,4vw,38px)}header p{margin:0;color:var(--muted)}main{padding:20px 4vw;max-width:1500px;margin:auto}.controls,.card{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:18px;margin-bottom:16px}.row{display:flex;gap:14px;align-items:center;flex-wrap:wrap}button,select{background:#263744;color:white;border:1px solid #536577;border-radius:7px;padding:9px 13px}input[type=range]{width:min(800px,68vw);accent-color:#e10600}.muted,small{color:var(--muted)}.kpis{display:flex;gap:10px;flex-wrap:wrap;margin:14px 0}.kpi{background:#0d1720;border-radius:9px;padding:10px 14px}.tablewrap{overflow:auto}table{width:100%;border-collapse:collapse;min-width:760px}th,td{text-align:left;padding:10px;border-bottom:1px solid var(--line)}th{color:#9fb2c3;font-size:12px;text-transform:uppercase;letter-spacing:.06em}.bar{height:13px;background:#263744;border-radius:10px;overflow:hidden;min-width:120px}.fill{height:100%;border-radius:10px}.badge{padding:4px 8px;border-radius:999px;background:#324454;font-weight:700;font-size:12px}.MEDIUM{background:#f5c542;color:#1b1b1b}.HARD{background:#efefef;color:#111}.SOFT{background:#e10600;color:white}.INTERMEDIATE{background:#31a354}.WET{background:#2678d4}.foot{line-height:1.55}</style></head><body><header><h1>Abu Dhabi Grand Prix 2025 — Race Replay</h1><p>Position, gap-to-leader, interval, lap and tyre-stint context · Historical timing reconstruction</p></header><main><section class="controls"><div class="row"><button id="play">▶ Play</button><label>Race timeline <input id="slider" type="range" min="0" max="0" value="0"></label><strong id="clock"></strong><label>Highlight <select id="highlight"><option value="">All drivers</option></select></label></div><div class="kpis"><div class="kpi"><span class="muted">Frame</span> <b id="frameNo"></b></div><div class="kpi"><span class="muted">Field shown</span> <b id="fieldNo"></b></div><div class="kpi"><span class="muted">Timing note</span> <b>stale gaps hidden</b></div></div></section><section class="card"><h2 id="title">Race order</h2><div class="tablewrap"><table><thead><tr><th>Pos</th><th>Driver / team</th><th>Position view</th><th>Gap to leader</th><th>Interval</th><th>Lap</th><th>Tyre / stint</th></tr></thead><tbody id="body"></tbody></table></div></section><section class="card foot"><h3>How to read this replay</h3><p>Move the slider or press Play to inspect the reconstructed race state. Position changes are event-driven and carried forward until the next recorded update. Gap values are shown only when the latest interval sample is no more than 45 seconds old. Tyre compound is matched by the driver's lap number to the recorded stint lap range.</p><p class="muted">This is an unofficial OpenF1 historical-data visualization. It is not synchronized to broadcast graphics and does not reproduce every timing correction, classification, pit-lane event, or race-control decision.</p></section></main><script>const D=PAYLOAD;const slider=document.querySelector('#slider'),body=document.querySelector('#body'),hl=document.querySelector('#highlight');slider.max=D.frames.length-1;for(const d of D.drivers){const o=document.createElement('option');o.value=d.driver_number;o.textContent=d.name_acronym+' · '+d.team_name;hl.appendChild(o)}function draw(){const i=+slider.value,ts=new Date(D.timeline[i]);const f=D.frames[i];document.querySelector('#clock').textContent=ts.toLocaleTimeString([],{hour:'2-digit',minute:'2-digit',second:'2-digit',timeZone:'UTC'})+' UTC';document.querySelector('#frameNo').textContent=(i+1)+' / '+D.frames.length;document.querySelector('#fieldNo').textContent=f.length;document.querySelector('#title').textContent='Race order · '+ts.toLocaleString([],{timeZone:'UTC'})+' UTC';let maxgap=Math.max(1,...f.map(x=>typeof x.gap_to_leader==='number'?x.gap_to_leader:0));body.innerHTML=f.map(x=>{let is=x.driver_number==hl.value,colour='#'+(x.team_colour||'777777');let g=x.gap_to_leader==null?'—':(x.gap_to_leader===0?'Leader':(typeof x.gap_to_leader==='number'?x.gap_to_leader.toFixed(3)+' s':x.gap_to_leader));let int=x.interval==null?'—':(typeof x.interval==='number'?x.interval.toFixed(3)+' s':x.interval);let tyre=x.compound?`<span class="badge ${x.compound}">${x.compound}</span> <small>stint ${x.stint??'—'}</small>`:'—';return `<tr style="${is?'background:#293642':''}"><td><b>${x.position}</b></td><td><span style="display:inline-block;width:9px;height:22px;vertical-align:middle;background:${colour};margin-right:8px;border-radius:4px"></span><b>${x.driver}</b> <small>${x.team}</small></td><td><div class="bar"><div class="fill" style="width:${Math.max(10,100*(f.length-x.position+1)/f.length)}%;background:${colour}"></div></div></td><td>${g}</td><td>${int}</td><td>${x.lap||'—'}</td><td>${tyre}</td></tr>`}).join('')}slider.oninput=draw;hl.onchange=draw;let timer=null;document.querySelector('#play').onclick=()=>{if(timer){clearInterval(timer);timer=null;document.querySelector('#play').textContent='▶ Play'}else{document.querySelector('#play').textContent='❚❚ Pause';timer=setInterval(()=>{slider.value=(+slider.value+1)%D.frames.length;draw()},350)}};draw()</script></body></html>'''.replace('PAYLOAD',payload)
    OUT.joinpath('replay_dashboard.html').write_text(html,encoding='utf-8')
def write_docs(session,npos,nint,nst,nlap,ndr,nframes):
    DOC.joinpath('methodology.md').write_text(f'''# Methodology

- Event: 2025 Abu Dhabi Grand Prix, OpenF1 session key {SESSION}; session metadata is preserved in the raw JSON snapshots.
- Endpoints: `/position`, `/intervals`, `/stints`, `/laps`, `/drivers`, and `/sessions`.
- Replay clock: UTC, sampled onto {STEP_SECONDS}-second display frames.
- Position updates are event-driven. For each frame, the most recent recorded position is carried forward (as-of join).
- Gap and interval values use the most recent prior row per driver. Gap values older than 45 seconds are blanked in the replay to make staleness visible.
- Tyre compound and stint number are joined using current lap and each source stint's inclusive lap range.
- The slider changes the selected time frame; the play control advances at a readable demo pace. The data remains local and embedded in the HTML file.

Counts: {ndr} drivers, {npos} position records, {nint} interval records, {nst} stints, {nlap} lap records, and {nframes} replay frames. Gap update coverage varies by driver. For example, the leader's interval stream last updated at 14:28:06 UTC while overall race event records continued later; gaps are hidden for that driver after the 45-second freshness threshold.

## Sources and caveats

OpenF1 is an unofficial API. Historical data from 2023 onward is available without authentication. Timing updates are asynchronous/event-driven, so this is a reconstruction, not a broadcast-accurate replay. Gaps can be stale and are intentionally hidden after 45 seconds. Retired or lapped drivers may have less frequent samples. This dashboard should not be used as an official classification source.

- API documentation: https://openf1.org/docs/
- OpenF1 service: https://openf1.org/
''',encoding='utf-8')
    DOC.joinpath('findings.md').write_text('''# Race replay finding

The local dashboard allows a presenter to scrub or play the 2025 Abu Dhabi race timeline while seeing event-updated order, as-of gap values and each driver's lap-matched tyre compound/stint. The record counts and stale-value policy are in `methodology.md`; validation output is in `../data/processed/data_quality_checks.csv`.

This makes the title contenders' order and gap context explorable at arbitrary times. It does not infer pit strategy effects or recreate race control decisions.
''',encoding='utf-8')
if __name__=='__main__':main()

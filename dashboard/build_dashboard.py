from pathlib import Path
from collections import defaultdict
from datetime import datetime
from bisect import bisect_right
import csv, json, math
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
def read(p):
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def number(v,default=None):
    try:
        n=float(v)
        return n if math.isfinite(n) else default
    except (ValueError,TypeError):return default
def stamp(s):return datetime.fromisoformat(s.replace('Z','+00:00')).timestamp()
P4=ROOT
# Reconstruct as-of records with timestamps in the same unit. Never use future samples.
proc=P4/'data/processed'
drivers=json.loads(next((P4/'data/raw/openf1').glob('drivers_*.json')).read_text(encoding='utf8'))
names={int(d['driver_number']):d for d in drivers}
positions=defaultdict(list); gaps=defaultdict(list); laps=defaultdict(list); stints=defaultdict(list)
for r in read(proc/'position_changes.csv'): positions[int(r['driver_number'])].append((stamp(r['date']),int(r['position'])))
for r in read(proc/'interval_samples.csv'): gaps[int(r['driver_number'])].append((stamp(r['date']),number(r['gap_to_leader']),number(r['interval'])))
for r in read(proc/'lap_timing.csv'):
    if r['date_start'] and r['lap_number']: laps[int(r['driver_number'])].append((stamp(r['date_start']),int(r['lap_number'])))
for r in read(proc/'tyre_stints.csv'): stints[int(r['driver_number'])].append((int(r['lap_start']),int(r['lap_end'] or 999),r['compound'],int(r['stint_number'])))
for group in (positions,gaps,laps):
    for v in group.values(): v.sort(key=lambda x:x[0])
def lookup(v,t):
    if not v: return None
    i=bisect_right(v,(t, float('inf')))-1
    return v[i] if i>=0 else None
# The tuple search needs only the timestamp as later fields may be null.
def lookup(v,t):
    if not v:return None
    i=bisect_right([x[0] for x in v],t)-1
    return v[i] if i>=0 else None
start=stamp('2025-12-07T13:00:00+00:00')
end=max(x[0] for v in positions.values() for x in v)
frames=[]
for t in range(int(start),int(end)+1,15):
    rows=[]
    for n,d in names.items():
        p=lookup(positions[n],t)
        if not p:continue
        g=lookup(gaps[n],t); l=lookup(laps[n],t); lap=l[1] if l else 0
        st=next((s for s in stints[n] if s[0]<=lap<=s[1]),None)
        rows.append([d['name_acronym'],d['full_name'],d['team_name'],d.get('team_colour') or '777777',p[1],g[1] if g and t-g[0]<=45 else None,g[2] if g and t-g[0]<=45 else None,lap,st[2] if st else '',st[3] if st else 0])
    frames.append([t,sorted(rows,key=lambda x:(x[4],x[0]))])
DATA={'frames':frames}

def write_dashboard(data):
    template=(HERE/'index.html').read_text(encoding='utf8')
    css=(HERE/'styles.css').read_text(encoding='utf8')
    def script(s):return '<script>'+s.replace('</script','<\\/script')+'</script>'
    payload=json.dumps(data,ensure_ascii=True,separators=(',',':'),allow_nan=False).replace('<','\\u003c')
    html=template.replace('<link rel="stylesheet" href="styles.css">','<style>'+css+'</style>').replace('<body>','<body class="single">')
    html=html.replace('<script src="data.js"></script>',script('window.STUDIO_VIEW= 3;window.F1_DATA='+payload+';'))
    for name in ['app.js','three.min.js','engineering.js','studio_ui.js']:
        html=html.replace('<script src="'+name+'"></script>',script((HERE/name).read_text(encoding='utf8')))
    out=ROOT/'outputs/interactive_dashboard.html'
    out.parent.mkdir(exist_ok=True)
    out.write_text(html,encoding='utf8')
    print('Created',out)
write_dashboard(DATA)

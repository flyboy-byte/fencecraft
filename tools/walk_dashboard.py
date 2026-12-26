#!/usr/bin/env python3
"""Live page for a two-board radio and GPS walk (firmware/collar/README.md, `ping on`).

  tools/walk_dashboard.py PORT                 open http://127.0.0.1:8911
  tools/walk_dashboard.py --replay FILE.csv    look at a saved walk again

It owns the board's USB port and saves every line to runs/bench/walks/ (git-ignored: real positions). Anything else that
wants to talk to the board asks this program, from this computer only:
  curl -sH 'X-Walk: 1' -d 'ping on' http://127.0.0.1:8911/cmd     (ping on TRANSMITS: LoRa antenna on first)
"""
import argparse
import json
import pathlib
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parent.parent
HEAD = "wall_time,kind,t_ms,seq,fix,lat_e7,lon_e7,sats,rssi_dbm,snr_db,other_heard,other_rssi_dbm"
COMMANDS = {"ping on", "ping off", "ping log", "gps", "gps log", "gps wire", "identify", "status"}
KINDS = {"tx", "rx", "txfail"}
rows, state, lock = [], {"connected": False, "replay": False, "file": ""}, threading.Lock()
talk = threading.Lock()   # one command at a time
port, reply = None, None  # the open port; lines collected for the command being answered


def parse(line):
    """A live `tx,`/`rx,`/`txfail,` line as [kind, 10 whole numbers], or None (log text, or a line cut by the USB)."""
    p = line.split(",")
    if len(p) != 11 or p[0] not in KINDS:
        return None
    try:
        return [p[0], *map(int, p[1:])]
    except ValueError:
        return None


def reader(name, out):
    global port
    import serial
    while True:
        try:
            with serial.Serial(name, 115200, timeout=0.3) as s, out.open("a") as f:
                s.write(b"\r")
                port, state["connected"] = s, True
                buf = b""
                while True:
                    buf += s.read(max(1, s.in_waiting))
                    *whole, buf = buf.split(b"\n")
                    for raw in whole:
                        line = raw.decode("utf8", "replace").strip()
                        if row := parse(line):
                            now = round(time.time(), 1)
                            with lock:
                                rows.append([now, *row])
                            print(f"{now},{line}", file=f, flush=True)
                        elif reply is not None and line:
                            reply.append(line)
        except (OSError, serial.SerialException):
            port, state["connected"] = None, False
            time.sleep(1)


def ask(cmd):
    global reply
    with talk:
        if port is None:
            return "error: the board is not connected"
        reply = got = []
        try:
            port.write(cmd.encode() + b"\r")
        except OSError:
            return "error: the board went away"
        end = time.time() + (90 if cmd.endswith("log") else 3 if cmd == "gps wire" else 1.5)
        while time.time() < end and not (got and f"{cmd} end" in got[-1]):
            time.sleep(0.05)
        reply = None
        return "\n".join(got)


class Page(BaseHTTPRequestHandler):
    def answer(self, body, kind="text/plain", code=200):
        body = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def local(self):  # a web page elsewhere can't reach this through the browser
        return self.headers.get("Host", "").rsplit(":", 1)[0] in ("127.0.0.1", "localhost")

    def do_GET(self):
        if not self.local():
            return self.answer("no", code=403)
        if self.path == "/data":
            with lock:
                return self.answer(json.dumps({**state, "now": time.time(), "rows": rows[-6000:]}), "application/json")
        self.answer(HTML, "text/html") if self.path == "/" else self.answer("no", code=404)

    def do_POST(self):
        if not self.local() or self.headers.get("X-Walk") != "1" or self.path != "/cmd":
            return self.answer("no", code=403)
        cmd = self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 64)).decode("utf8", "replace").strip()
        self.answer(ask(cmd) + "\n" if cmd in COMMANDS else f"allowed: {', '.join(sorted(COMMANDS))}\n")

    def log_message(self, *a):
        pass


HTML = r"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Fencecraft radio walk</title><style>
:root{color-scheme:light;--page:#f5f5f4;--card:#fff;--ink:#191919;--ink2:#666;--grid:#e6e6e6;--s1:#257de0;--s2:#f47230;
--weak:#84b9f3;--mid:#257de0;--strong:#0e3d7e;--good:#0aac23;--bad:#dc3c3d}
@media (prefers-color-scheme:dark){:root{color-scheme:dark;--page:#101010;--card:#191919;--ink:#efefef;--ink2:#9c9c9c;
--grid:#303030;--s1:#338ced;--s2:#e76624;--weak:#1757ac;--mid:#338ced;--strong:#cce3fd}}
*{box-sizing:border-box}body{margin:0;padding:16px;background:var(--page);color:var(--ink);font:15px system-ui,sans-serif}
h1{font-size:20px;margin:0}h2{font-size:15px;margin:0 0 6px}header{display:flex;gap:16px;align-items:baseline;flex-wrap:wrap;margin-bottom:12px}
.k,.note{color:var(--ink2);font-size:13px}.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin-bottom:12px}
.card{background:var(--card);border:1px solid var(--grid);border-radius:10px;padding:12px;min-width:0}.v{font-size:28px;font-weight:650;white-space:nowrap}
.two{display:grid;grid-template-columns:1fr 1fr;gap:12px}@media(max-width:900px){.two{grid-template-columns:1fr}}
svg{display:block;width:100%;height:380px;touch-action:none}svg text{fill:var(--ink2);font-size:12px}
.key{display:inline-block;width:14px;height:4px;border-radius:2px;margin:0 5px 3px 12px}.dot{width:10px;height:10px;border-radius:50%;margin-bottom:0}
#tip{position:fixed;pointer-events:none;background:var(--card);border:1px solid var(--grid);border-radius:8px;padding:8px 10px;font-size:13px;display:none;box-shadow:0 2px 10px #0003;white-space:pre-line;z-index:2}
table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}td,th{text-align:right;padding:4px 8px;border-bottom:1px solid var(--grid)}th{color:var(--ink2);font-weight:500}
details{margin-top:12px}summary{cursor:pointer}</style>
<header><h1>Fencecraft radio walk</h1><span id="link"></span><span class="note" id="file"></span></header>
<div class="tiles" id="tiles"></div>
<div class="two"><section class="card"><h2>Where the walking board was heard</h2><div class="note" id="mapkey"></div><svg id="map"></svg></section>
<section class="card"><h2>Signal, dBm (higher is stronger)</h2><div class="note" id="sigkey"></div><svg id="sig"></svg></section></div>
<details class="card"><summary>Last 50 packets heard</summary><table id="tab"></table></details><div id="tip"></div>
<script>
const $=i=>document.getElementById(i),NS='http://www.w3.org/2000/svg';
const [W,KIND,T,SEQ,FIX,LAT,LON,SATS,RSSI,SNR,OH,ORSSI]=[0,1,2,3,4,5,6,7,8,9,10,11];
function el(p,n,a={},t){const e=document.createElementNS(NS,n);for(const k in a)e.setAttribute(k,a[k]);if(t!=null)e.textContent=t;p.append(e);return e}
function tip(ev,t){const d=$('tip');if(!t){d.style.display='none';return}d.textContent=t;d.style.display='block';
 d.style.left=Math.min(ev.clientX+14,innerWidth-d.offsetWidth-8)+'px';d.style.top=Math.min(ev.clientY+14,innerHeight-d.offsetHeight-8)+'px'}
const ft=m=>m<300?Math.round(m*3.28084)+' ft':(m/1609.344).toFixed(2)+' mi',clock=w=>new Date(w*1000).toLocaleTimeString();
const ago=s=>s<90?Math.round(s)+' s':Math.round(s/60)+' min',median=a=>a.slice().sort((x,y)=>x-y)[a.length>>1];
function key(id,items){const d=$(id);d.replaceChildren();for(const [c,t,dot] of items){const k=document.createElement('i');k.className='key'+(dot?' dot':'');k.style.background=`var(${c})`;d.append(k,t)}}
function tiles(list){$('tiles').replaceChildren(...list.map(([k,v,n])=>{const c=document.createElement('div');c.className='card';
 for(const [cl,t] of [['k',k],['v',v],['note',n]]){const x=document.createElement('div');x.className=cl;x.textContent=t;c.append(x)}return c}))}
// Share of the sender's packets that arrived, from gaps in its numbering; a restart of the sender starts a new run.
function share(rx){let sent=0,got=0,last=null;for(const r of rx){sent+=last==null||r[SEQ]<=last?1:r[SEQ]-last;got++;last=r[SEQ]}return sent?100*got/sent:null}
const level=r=>r>=-90?'--strong':r>=-110?'--mid':'--weak';
let last='';
function draw(d){
 const rx=d.rows.filter(r=>r[KIND]=='rx'),tx=d.rows.filter(r=>r[KIND]!='rx'),L=rx.at(-1),O=tx.at(-1),here=tx.filter(r=>r[FIX]),there=rx.filter(r=>r[FIX]);
 const base=here.length?[median(here.map(r=>r[LAT])),median(here.map(r=>r[LON]))]:null,org=base||(there[0]&&[there[0][LAT],there[0][LON]]);
 const xy=r=>[(r[LON]-org[1])*.0111320*Math.cos(org[0]*1e-7*Math.PI/180),(r[LAT]-org[0])*.0111320],dist=r=>base&&r[FIX]?Math.hypot(...xy(r)):null;
 const quiet=L?d.now-L[W]:null,far=Math.max(0,...there.map(r=>dist(r)||0)),s=share(rx.slice(-60)),F=there.at(-1);
 $('link').textContent=d.replay?'Saved walk, not live':d.connected?'● Board connected':'○ Board not connected';
 $('link').style.color=`var(${d.replay?'--ink2':d.connected?'--good':'--bad'})`;$('file').textContent=d.file;
 const bad=tx.filter(r=>r[KIND]=='txfail').length;
 tiles([['Last heard',L?(d.replay?clock(L[W]):ago(quiet)+' ago'):'Nothing yet',!L?'Waiting for the other board':d.replay||quiet<20?rx.length+' packets in all':'Out of range, or off'],
  ['Distance',F&&base?ft(dist(F)):'–',!F?'Walking board has no GPS position yet':!base?'This board has no GPS position':'Farthest heard: '+ft(far)],
  ['Signal here',L?L[RSSI]+' dBm':'–',L?'SNR '+L[SNR]+' dB':''],['Signal there',L&&L[OH]?L[ORSSI]+' dBm':'–',L?(L[OH]?'It has heard '+L[OH]+' of ours':'It has not heard us yet'):''],
  ['Packets arriving',s==null?'–':Math.round(s)+' %','Of its last numbered packets'],
  ['Satellites',(L?L[SATS]:'–')+' / '+(O?O[SATS]:'–'),'Walking / this board'+(bad?' · '+bad+' sends failed':'')]]);
 // map: metres around this board, equal scale both ways, north up
 const m=$('map'),w=m.clientWidth,h=m.clientHeight;m.replaceChildren();
 key('mapkey',[['--strong','-90 dBm or better',1],['--mid','-90 to -110',1],['--weak','below -110',1]]);
 if(!there.length)el(m,'text',{x:w/2,y:h/2,'text-anchor':'middle'},'No GPS position from the walking board yet');
 else{const P=there.map(xy),X=[0,...P.map(p=>p[0])],Y=[0,...P.map(p=>p[1])],x0=Math.min(...X),x1=Math.max(...X),y0=Math.min(...Y),y1=Math.max(...Y);
  const k=Math.min((w-70)/Math.max(x1-x0,20),(h-80)/Math.max(y1-y0,20)),sx=x=>w/2+(x-(x0+x1)/2)*k,sy=y=>h/2-10-(y-(y0+y1)/2)*k;
  el(m,'polyline',{points:P.map(p=>sx(p[0])+','+sy(p[1])).join(' '),fill:'none',stroke:'var(--grid)','stroke-width':2});
  P.forEach((p,i)=>{const r=there[i],last=i==P.length-1;el(m,'circle',{cx:sx(p[0]),cy:sy(p[1]),r:last?8:5,fill:`var(${level(r[RSSI])})`,stroke:'var(--card)','stroke-width':2})});
  const p=P.at(-1);el(m,'text',{x:sx(p[0]),y:sy(p[1])-13,'text-anchor':'middle',style:'fill:var(--ink)'},'Walker');
  if(base){el(m,'rect',{x:sx(0)-6,y:sy(0)-6,width:12,height:12,fill:'var(--s2)',stroke:'var(--card)','stroke-width':2});el(m,'text',{x:sx(0),y:sy(0)+22,'text-anchor':'middle',style:'fill:var(--ink)'},'This board')}
  const step=[10,25,50,100,250,500,1000,2640,5280,10560,26400].findLast(f=>f*.3048*k<w/3)||10,len=step*.3048*k;
  el(m,'line',{x1:14,x2:14+len,y1:h-14,y2:h-14,stroke:'var(--ink2)','stroke-width':2});el(m,'text',{x:14,y:h-20},step<5280?step+' ft':step/5280+' mi');el(m,'text',{x:w-14,y:h-14,'text-anchor':'end'},'North is up');
  m.onpointerleave=()=>tip();m.onpointermove=ev=>{const b=m.getBoundingClientRect(),ex=ev.clientX-b.left,ey=ev.clientY-b.top;let bi=-1,bd=30;
   P.forEach((p,i)=>{const q=Math.hypot(sx(p[0])-ex,sy(p[1])-ey);if(q<bd){bd=q;bi=i}});if(bi<0)return tip();const r=there[bi],q=dist(r);tip(ev,`${r[RSSI]} dBm\n${q==null?'':ft(q)+' away\n'}${r[SATS]} satellites\n${clock(r[W])}`)}}
 // signal, both directions on one dBm axis; the line breaks where packets were missed for over 15 s
 const g=$('sig'),gw=g.clientWidth,gh=g.clientHeight;g.replaceChildren();key('sigkey',[['--s1','heard here'],['--s2','heard by the walking board']]);
 if(!rx.length){el(g,'text',{x:gw/2,y:gh/2,'text-anchor':'middle'},'Nothing heard yet');g.onpointermove=null}
 else{const t0=rx[0][W],t1=Math.max(d.replay?L[W]:d.now,t0+30),lo=-130,hi=Math.max(-20,...rx.map(r=>Math.max(r[RSSI],r[OH]?r[ORSSI]:-999))),x=t=>44+(t-t0)/(t1-t0)*(gw-58),y=v=>12+(hi-v)/(hi-lo)*(gh-44);
  for(let v=-120;v<=hi;v+=20){el(g,'line',{x1:44,x2:gw-14,y1:y(v),y2:y(v),stroke:'var(--grid)'});el(g,'text',{x:38,y:y(v)+4,'text-anchor':'end'},v)}
  el(g,'text',{x:44,y:gh-8},clock(t0));el(g,'text',{x:gw-14,y:gh-8,'text-anchor':'end'},d.replay?clock(t1):'now');
  for(const [c,f,ok] of [['--s1',RSSI,()=>1],['--s2',ORSSI,r=>r[OH]]]){let run=[],prev=null;const flush=()=>{if(run.length>1)el(g,'polyline',{points:run.join(' '),fill:'none',stroke:`var(${c})`,'stroke-width':2,'stroke-linejoin':'round'});
    else if(run.length)el(g,'circle',{cx:run[0].split(',')[0],cy:run[0].split(',')[1],r:3,fill:`var(${c})`});run=[]};
   for(const r of rx){if(!ok(r))continue;if(prev&&r[W]-prev>15)flush();run.push(x(r[W])+','+y(r[f]));prev=r[W]}flush()}
  const hair=el(g,'line',{y1:12,y2:gh-32,stroke:'var(--ink2)',visibility:'hidden'});g.onpointerleave=()=>{tip();hair.setAttribute('visibility','hidden')};
  g.onpointermove=ev=>{const ex=ev.clientX-g.getBoundingClientRect().left,r=rx.reduce((a,b)=>Math.abs(x(b[W])-ex)<Math.abs(x(a[W])-ex)?b:a),q=dist(r);hair.setAttribute('x1',x(r[W]));hair.setAttribute('x2',x(r[W]));hair.setAttribute('visibility','visible');
   tip(ev,`${r[RSSI]} dBm heard here\n${r[OH]?r[ORSSI]+' dBm heard by the walker':'walker has not heard us'}${q==null?'':'\n'+ft(q)+' away'}\n${clock(r[W])}`)}}
 const tb=$('tab');tb.replaceChildren();const line=(tag,c)=>{const tr=tb.insertRow();c.forEach(v=>{const e=document.createElement(tag);e.textContent=v;tr.append(e)})};
 line('th',['Time','Packet','Signal here','SNR','Signal there','Distance','Satellites']);
 for(const r of rx.slice(-50).reverse()){const q=dist(r);line('td',[clock(r[W]),r[SEQ],r[RSSI]+' dBm',r[SNR]+' dB',r[OH]?r[ORSSI]+' dBm':'–',q==null?'–':ft(q),r[SATS]])}
}
async function go(){try{const d=await(await fetch('/data')).json();if(!d.replay||!last||last!=innerWidth){last=innerWidth;draw(d)}}catch(e){$('link').textContent='○ The dashboard program has stopped';$('link').style.color='var(--bad)'}setTimeout(go,1000)}go();
</script></html>"""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("port", nargs="?")
    ap.add_argument("--replay", type=pathlib.Path)
    ap.add_argument("--http", type=int, default=8911)
    a = ap.parse_args()
    if a.replay:
        state.update(replay=True, file=a.replay.name)
        for line in a.replay.read_text().splitlines()[1:]:
            wall, rest = line.split(",", 1)
            if row := parse(rest):
                rows.append([float(wall), *row])
    elif a.port:
        out = ROOT / "runs/bench/walks" / f"{time.strftime('%Y%m%d-%H%M%S')}-live.csv"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(HEAD + "\n")
        state["file"] = out.name
        threading.Thread(target=reader, args=(a.port, out), daemon=True).start()
    else:
        ap.error("give the board's port, or --replay FILE.csv")
    print(f"http://127.0.0.1:{a.http}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", a.http), Page).serve_forever()


if __name__ == "__main__":
    main()

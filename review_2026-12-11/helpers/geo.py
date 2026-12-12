"""Raw .kicad_pcb geometry helper (read-only). Pads abs positions, tracks, vias, zones."""
import sys, math, pickle, os
sys.path.insert(0,'/home/choomek/.claude/plugins/cache/kicad-happy/kicad-happy/3.0.2/skills/kicad/scripts')
from kicad_core import sexp
PCBS={'hat':'/home/choomek/Documents/adam/konar/kabelki/minimoducard3/MMS3_hat_screen_controller_generator/Hardware/MMS3_hat_templates.kicad_pcb',
      'mms3':'/home/choomek/Documents/adam/konar/kabelki/minimoducard3/MMS3/MMS3/MMS3.kicad_pcb'}
def _v(n,k,i=1,d=None):
    x=sexp.find_first(n,k)
    return x[i] if x and len(x)>i else d
def load(which):
    cache=f'/home/choomek/Documents/adam/konar/kabelki/minimoducard3/review_2026-12-11/helpers/{which}_geo.pkl'
    if os.path.exists(cache): return pickle.load(open(cache,'rb'))
    root=sexp.parse_file(PCBS[which])
    nets={}
    for n in sexp.find_all(root,'net'):
        if len(n)>=3: nets[str(n[1])]=sexp.unescape_quoted(n[2]) if isinstance(n[2],str) else n[2]
    pads=[]; fps={}
    for fp in sexp.find_all(root,'footprint'):
        at=sexp.find_first(fp,'at'); fx,fy=float(at[1]),float(at[2]); fa=float(at[3]) if len(at)>3 else 0.0
        layer=_v(fp,'layer')
        ref=None
        for pr in sexp.find_all(fp,'property'):
            if pr[1]=='Reference': ref=pr[2]
        fps[ref]=dict(x=fx,y=fy,a=fa,layer=layer)
        for pd in sexp.find_all(fp,'pad'):
            num=pd[1]; typ=pd[2]; shape=pd[3]
            pat=sexp.find_first(pd,'at'); px,py=float(pat[1]),float(pat[2]); pa=float(pat[3]) if len(pat)>3 else 0.0
            sz=sexp.find_first(pd,'size'); sx,sy=float(sz[1]),float(sz[2])
            r=math.radians(-fa); ax=fx+px*math.cos(r)-py*math.sin(r); ay=fy+px*math.sin(r)+py*math.cos(r)
            nn=sexp.find_first(pd,'net'); net=None
            if nn:
                net = nn[2] if len(nn)>2 else nn[1]
                if isinstance(net,str) and net.isdigit(): net=nets.get(net,net)
            ly=sexp.find_first(pd,'layers'); layers=list(ly[1:]) if ly else []
            dr=sexp.find_first(pd,'drill'); drill=float(dr[1]) if dr and len(dr)>1 and not isinstance(dr[1],list) and dr[1]!='oval' else (float(dr[2]) if dr and len(dr)>2 and dr[1]=='oval' else None)
            pads.append(dict(ref=ref,num=num,typ=typ,shape=shape,x=ax,y=ay,sx=sx,sy=sy,rot=fa+pa,net=net,layers=layers,drill=drill,fplayer=layer))
    segs=[]
    for s in sexp.find_all(root,'segment'):
        st=sexp.find_first(s,'start'); en=sexp.find_first(s,'end')
        nn=sexp.find_first(s,'net'); net=nn[1] if nn else None
        if isinstance(net,str) and net.isdigit(): net=nets.get(net,net)
        segs.append(dict(x1=float(st[1]),y1=float(st[2]),x2=float(en[1]),y2=float(en[2]),w=float(_v(s,'width')),layer=_v(s,'layer'),net=net))
    vias=[]
    for v in sexp.find_all(root,'via'):
        at=sexp.find_first(v,'at'); nn=sexp.find_first(v,'net'); net=nn[1] if nn else None
        if isinstance(net,str) and net.isdigit(): net=nets.get(net,net)
        vias.append(dict(x=float(at[1]),y=float(at[2]),size=float(_v(v,'size')),drill=float(_v(v,'drill')),net=net))
    zones=[]
    for z in sexp.find_all(root,'zone'):
        nn=sexp.find_first(z,'net_name'); net=nn[1] if nn else None
        if net is None:
            nz=sexp.find_first(z,'net'); net=nz[1] if nz else None
        ly=sexp.find_first(z,'layers') or sexp.find_first(z,'layer'); layers=list(ly[1:])
        name=_v(z,'name')
        keep=sexp.find_first(z,'keepout') is not None
        fills=[]
        for fp_ in sexp.find_all(z,'filled_polygon'):
            l=_v(fp_,'layer'); pts=sexp.find_first(fp_,'pts')
            xy=[(float(p[1]),float(p[2])) for p in pts[1:] if isinstance(p,list) and p[0]=='xy']
            fills.append((l,xy))
        pts=sexp.find_first(sexp.find_first(z,'polygon') or [],'pts') if sexp.find_first(z,'polygon') else None
        outline=[(float(p[1]),float(p[2])) for p in pts[1:] if isinstance(p,list) and p[0]=='xy'] if pts else []
        zones.append(dict(net=net,layers=layers,name=name,keepout=keep,fills=fills,outline=outline,priority=_v(z,'priority')))
    d=dict(nets=nets,pads=pads,fps=fps,segs=segs,vias=vias,zones=zones)
    pickle.dump(d,open(cache,'wb'))
    return d
def pip(x,y,poly):
    inside=False; n=len(poly); j=n-1
    for i in range(n):
        xi,yi=poly[i]; xj,yj=poly[j]
        if ((yi>y)!=(yj>y)) and (x < (xj-xi)*(y-yi)/((yj-yi) or 1e-12)+xi): inside=not inside
        j=i
    return inside
def copper_at(d,x,y,layer):
    """return list of zone nets with filled copper at (x,y) on layer"""
    out=[]
    for z in d['zones']:
        for l,poly in z['fills']:
            if l==layer and pip(x,y,poly): out.append(z['net'])
    return out
def pad(d,ref,num):
    for p in d['pads']:
        if p['ref']==ref and str(p['num'])==str(num): return p
def dist(a,b): return math.hypot(a['x']-b['x'],a['y']-b['y'])

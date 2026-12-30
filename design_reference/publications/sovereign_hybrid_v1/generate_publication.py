from pathlib import Path
import math, json, calendar, sys
import numpy as np
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from matplotlib.textpath import TextPath
from matplotlib.path import Path as MPath
from matplotlib.font_manager import FontProperties

ROOT=Path(__file__).resolve().parent
OUT=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'REGIME_Sovereign_Hybrid_Publication.pdf'
FONTS=ROOT/'fonts'
for name,file in [('I','Inter_400Regular.ttf'),('IB','Inter_700Bold.ttf'),('S','PlayfairDisplay_400Regular.ttf'),('SI','PlayfairDisplay_400Regular_Italic.ttf'),('M','DejaVuSansMono.ttf')]:
    pdfmetrics.registerFont(TTFont(name,str(FONTS/file)))
W,H=A4; M=52; CW=W-2*M; G=14
P={'mid':'#080F1C','midpanel':'#142238','atlas':'#081B25','atlaspanel':'#12303E','gold':'#C9AA72','goldink':'#92713C','ivory':'#F5F3ED','ivpanel':'#E5E5DC','forest':'#203D35','ink':'#203043','muted':'#526578','faint':'#64768A','line':'#D0D9E3','white':'#FFFFFF','platinum':'#EDF1F5','teal':'#4DC9BD','tealD':'#16796D','blue':'#77A9DB','blueD':'#426B9B','red':'#B13D4C','pink':'#E48288','light':'#E8EDF4','mist':'#AAB8CA','graphite':'#191E25','obsidian':'#0B0D10'}
C=canvas.Canvas(str(OUT),pagesize=A4,pageCompression=1)
C.setTitle('REGIME | Sovereign Publications - The Architecture of Capital')
C.setAuthor('REGIME | Sovereign Intelligence'); C.setSubject('Sovereign Hybrid v1.0 visual reference - entirely synthetic data')
C.setCreator('REGIME Sovereign Hybrid reference generator')
def col(c): return HexColor(P.get(c,c))
def box(x,y,w,h,fill,stroke=None,r=0):
    C.setFillColor(col(fill)); C.setStrokeColor(col(stroke or fill)); C.setLineWidth(.55)
    if r:C.roundRect(x,H-y-h,w,h,r,fill=1,stroke=int(bool(stroke)))
    else:C.rect(x,H-y-h,w,h,fill=1,stroke=int(bool(stroke)))
def rule(x,y,x2,y2,c='line',lw=.6,dash=None):
    C.setStrokeColor(col(c)); C.setLineWidth(lw)
    C.setDash(dash or [])
    C.line(x,H-y,x2,H-y2); C.setDash([])
def tx(x,y,s,fs=10,font='I',color='ink',align='left',maxw=None):
    s=str(s); tw=pdfmetrics.stringWidth(s,font,fs)
    if maxw is not None and tw>maxw+.2: raise ValueError(f'Text too wide {s!r}: {tw:.1f} > {maxw:.1f}')
    C.setFont(font,fs); C.setFillColor(col(color)); yy=H-y-fs*.86
    if align=='right':C.drawRightString(x,yy,s)
    elif align=='center':C.drawCentredString(x,yy,s)
    else:C.drawString(x,yy,s)
def track(x,y,s,fs=9,color='gold',spacing=1.5,font='IB',align='left'):
    w=pdfmetrics.stringWidth(s,font,fs)+max(0,len(s)-1)*spacing
    if align=='center':x-=w/2
    if align=='right':x-=w
    t=C.beginText(x,H-y-fs*.86); t.setFont(font,fs); t.setFillColor(col(color));t.setCharSpace(spacing);t.textOut(s);t.setCharSpace(0);C.drawText(t)
def para(x,y,s,w,fs=10.4,leading=15.3,font='I',color='ink',maxh=None):
    lines=[]
    for part in s.split('\n'):
        line=''
        for word in part.split():
            test=(line+' '+word).strip()
            if pdfmetrics.stringWidth(test,font,fs)>w and line: lines.append(line);line=word
            else: line=test
        lines.append(line)
    hh=len(lines)*leading
    if maxh is not None and hh>maxh+.1: raise ValueError(f'Paragraph overflow {s[:65]}: {hh} > {maxh}')
    for i,line in enumerate(lines):tx(x,y+i*leading,line,fs,font,color,maxw=w)
    return y+hh
def circle(x,y,r,fill=None,stroke=None,lw=.7):
    C.setLineWidth(lw); C.setFillColor(col(fill or 'white'));C.setStrokeColor(col(stroke or fill or 'white')); C.circle(x,H-y,r,fill=int(bool(fill)),stroke=int(bool(stroke)))
def ellipse(x,y,rx,ry,stroke='gold',lw=.65,angle=0):
    C.saveState();C.translate(x,H-y);C.rotate(angle);C.setStrokeColor(col(stroke));C.setLineWidth(lw);C.ellipse(-rx,-ry,rx,ry,stroke=1,fill=0);C.restoreState()
def path(points,c='teal',lw=1.3,fill=None,closed=False,dash=None):
    pp=C.beginPath(); pp.moveTo(points[0][0],H-points[0][1])
    for x,y in points[1:]:pp.lineTo(x,H-y)
    if closed:pp.close()
    C.setStrokeColor(col(c)); C.setFillColor(col(fill or c));C.setLineWidth(lw);C.setDash(dash or []);C.drawPath(pp,stroke=int(lw>0),fill=int(bool(fill)));C.setDash([])
def monogram(x,y,r=17,fg='gold'):
    circle(x,y,r,stroke=fg,lw=.85);circle(x,y,r-3,stroke=fg,lw=.33);tx(x,y-r*.68,'R',r*1.35,'S',fg,'center')
def link(x,y,w,h,key):C.linkRect('',key,(x,H-y-h,x+w,H-y),relative=0,thickness=0)
def start(n,key,section,bg='white',dark=False):
    box(0,0,W,H,bg)
    C.bookmarkPage(key);C.addOutlineEntry(section,key,level=0,closed=False)
    if n not in (1,13):
        track(M,25,'REGIME',11,'gold' if dark else 'goldink',2.4,'S')
        tx(M+88,27,'/  SOVEREIGN PUBLICATIONS',7.4,'IB','mist' if dark else 'muted')
        tx(W-M,27,section.upper(),7.4,'M','mist' if dark else 'muted','right')
        rule(M,46,W-M,46,'gold' if dark else 'goldink',.65)
def finish(n,dark=False):
    if n not in (1,13):
        rule(M,795,W-M,795,'gold' if dark else 'line',.55)
        tx(M,806,'DESIGN PROTOTYPE  /  SYNTHETIC DATA ONLY',7.1,'M','mist' if dark else 'muted')
        tx(W-M,805,f'{n:02d} / 13',8.4,'M','gold' if dark else 'goldink','right')
    C.showPage()
def head(k,title,sub,dark=False):
    track(M,65,k,8.4,'teal' if dark else 'goldink',1.45)
    tx(M,83,title,31,'S','light' if dark else 'ink',maxw=CW)
    para(M,126,sub,CW,10.4,15,'I','mist' if dark else 'muted',maxh=32)
def section(x,y,title,sub=None,dark=False):
    tx(x,y,title,12.4,'IB','light' if dark else 'ink')
    if sub:tx(x,y+20,sub,8.4,'I','mist' if dark else 'muted')
def label(x,y,s,dark=False):track(x,y,s.upper(),8,'gold' if dark else 'goldink',.85)
def caption(x,y,s,w,dark=False):
    return para(x,y,s,w,8.2,11.4,'I','mist' if dark else 'muted',maxh=35)
def badge(x,y,s,fill='platinum',fg='blueD'):
    w=pdfmetrics.stringWidth(s,'M',7.2)+15;box(x,y,w,18,fill,r=3);tx(x+7.5,y+5,s,7.2,'M',fg);return w
def table(x,y,w,cols,rows,weights=None,rowh=28,dark=False,fs=9):
    weights=weights or [1/len(cols)]*len(cols); widths=[w*a for a in weights]; xs=np.cumsum([x]+widths[:-1])
    box(x,y,w,rowh,'midpanel' if dark else 'platinum')
    for j,s in enumerate(cols):
        xx=xs[j]+9 if j==0 else xs[j]+widths[j]-8
        tx(xx,y+(rowh-8.3)/2,s,8.3,'IB','mist' if dark else 'muted','left' if j==0 else 'right',widths[j]-14)
    for i,row in enumerate(rows):
        yy=y+(i+1)*rowh
        if i%2==1:box(x,yy,w,rowh,'midpanel' if dark else '#F4F7F9')
        for j,s in enumerate(row):
            xx=xs[j]+9 if j==0 else xs[j]+widths[j]-8
            tx(xx,yy+(rowh-fs)/2,s,fs,'IB' if j==0 else 'I','light' if dark else 'ink','left' if j==0 else 'right',widths[j]-14)
        rule(x,yy+rowh,x+w,yy+rowh,'#2C3C54' if dark else 'line',.4)
    return y+(len(rows)+1)*rowh
def legend(x,y,items,dark=False,step=112):
    for i,(name,co) in enumerate(items):
        xx=x+i*step;rule(xx,y+5,xx+14,y+5,co,2);tx(xx+20,y,name,8.4,'I','mist' if dark else 'muted',maxw=step-21)
def globe(cx,cy,r):
    for a in [.25,.5,.75,1]:
        circle(cx,cy,r*a,stroke='#294657',lw=.55)
    for v in [.25,.5,.78,1]:ellipse(cx,cy,r*v,r,'#35566A',.7)
    for v in [.30,.60]:ellipse(cx,cy,r,r*v,'#35566A',.6)
    ellipse(cx,cy,r*1.29,r*.31,'gold',.9,27)
    ring=[(cx+r*1.12*math.cos(t),cy+r*1.12*math.sin(t)) for t in np.linspace(0,2*math.pi,16,endpoint=False)]
    for x,y in ring:circle(x,y,1.3,fill='gold')
    for angle,rd in [(35,.75),(136,.9),(242,.65),(300,.95)]:
        a=math.radians(angle);x=cx+rd*r*math.cos(a);y=cy+rd*r*math.sin(a);circle(x,y,3,'gold')
    # Abstract, non-data cartographic grid, original motif
    path([(cx-r*.83,cy+r*.35),(cx-r*.46,cy+r*.18),(cx-r*.15,cy+r*.23),(cx+r*.19,cy-r*.22),(cx+r*.45,cy-r*.08),(cx+r*.8,cy-r*.54)],'teal',2.0)
    for px,py in [(cx-r*.83,cy+r*.35),(cx+r*.19,cy-r*.22),(cx+r*.8,cy-r*.54)]:circle(px,py,3.8,'atlas','teal',1.2)
def eq(x,y,w,formula,fs=20,color='ink'):
    t=TextPath((0,0),formula,size=fs,prop=FontProperties(family='DejaVu Serif'),usetex=False)
    bb=t.get_extents(); scale=min(1,(w-20)/bb.width,32/bb.height)
    xx=x+(w-bb.width*scale)/2-bb.x0*scale
    yy=H-y-(32-bb.height*scale)/2-bb.y1*scale
    p=C.beginPath()
    for verts,code in t.iter_segments(curves=True):
        vs=list(verts); pt=lambda a,b:(xx+a*scale,yy+b*scale)
        if code==MPath.MOVETO:p.moveTo(*pt(*vs))
        elif code==MPath.LINETO:p.lineTo(*pt(*vs))
        elif code==MPath.CURVE3:
            # Convert quadratic to cubic with the last point from the iterator tracked below
            q=np.array(pt(*vs[:2])); end=np.array(pt(*vs[2:4])); start=np.array(last); c1=start+2/3*(q-start);c2=end+2/3*(q-end);p.curveTo(*c1,*c2,*end)
        elif code==MPath.CURVE4:p.curveTo(*pt(*vs[:2]),*pt(*vs[2:4]),*pt(*vs[4:6]))
        elif code==MPath.CLOSEPOLY:p.close()
        if code!=MPath.CLOSEPOLY:last=pt(*vs[-2:])
    C.setFillColor(col(color));C.drawPath(p,stroke=0,fill=1)
def linechart(x,y,w,h,series,low=None,high=None,yticks=5,labels=None,dark=False,fmt=lambda v:f'{v:.0f}',band=None,zero=False):
    fg='mist' if dark else 'muted'; grid='#2C3C54' if dark else 'line'
    left=x+44; right=x+w-12; top=y+9; bot=y+h-24
    vals=np.concatenate([np.array(v) for n,v,c in series]+([np.array(band[0]),np.array(band[1])] if band else []))
    low=float(np.min(vals)) if low is None else low; high=float(np.max(vals)) if high is None else high
    ns=len(series[0][1]);xx=lambda i:left+(right-left)*i/(ns-1);yy=lambda v:bot-(v-low)/(high-low)*(bot-top)
    for v in np.linspace(low,high,yticks):
        ly=yy(v);rule(left,ly,right,ly,grid,.55);tx(left-8,ly-4,fmt(v),8,'M',fg,'right')
    if zero and low<0<high:rule(left,yy(0),right,yy(0),fg,.9)
    if band:
        a,b,fc=band;path([(xx(i),yy(v)) for i,v in enumerate(a)]+[(xx(i),yy(v)) for i,v in reversed(list(enumerate(b)))],fc,0,fc,True)
    for n,v,c in series:path([(xx(i),yy(z)) for i,z in enumerate(v)],c,1.8)
    if labels is None:labels=[(0,'Start'),(ns-1,'End')]
    for i,t in labels:tx(xx(i),bot+8,t,8,'M',fg,'center')
def bars(x,y,w,items,scale,unit='',dark=False,h=42):
    fg='mist' if dark else 'muted'
    for i,(name,value,colour) in enumerate(items):
        yy=y+i*h;tx(x,yy,name,9.3,'IB','light' if dark else 'ink')
        tx(x+w,yy,f'{value:.1f}{unit}',9.6,'M',fg,'right')
        box(x,yy+19,w,7,'midpanel' if dark else 'platinum',r=3)
        if value>0:box(x,yy+19,w*value/scale,7,colour,r=3)
def metric(x,y,w,k,v,sub,dark=False,fill=None):
    box(x,y,w,77,fill or ('midpanel' if dark else 'white'),stroke='#2C3C54' if dark else 'line',r=4)
    tx(x+12,y+11,k.upper(),7.8,'IB','mist' if dark else 'muted',maxw=w-24)
    tx(x+12,y+26,v,23,'S','light' if dark else 'ink',maxw=w-24)
    tx(x+12,y+58,sub,7.4,'I','mist' if dark else 'muted',maxw=w-24)
def note(x,y,w,k,s,dark=False):
    box(x,y,w,74,'atlaspanel' if dark else 'platinum',r=3);box(x,y,3,74,'gold' if dark else 'goldink')
    tx(x+13,y+11,k,10.1,'IB','light' if dark else 'ink')
    para(x+13,y+29,s,w-26,9.3,13.3,'I','mist' if dark else 'muted',maxh=41)

# Deterministic hypothetical 24-month fixture, no real market observations.
rng=np.random.default_rng(20261230)
assets=['Global equity','Govt. bonds','IG credit','Gold','Cash']
mu=np.array([.007,.0033,.0045,.005,.003])
vol=np.array([.036,.017,.020,.030,0])
corr=np.array([[1,.05,.6,-.05],[.05,1,.35,.15],[.6,.35,1,.1],[-.05,.15,.1,1.]])
R=rng.multivariate_normal(mu[:4],corr*np.outer(vol[:4],vol[:4]),size=24)
R=np.c_[R,np.repeat(mu[4],24)]
weights=np.array([[.32,.28,.15,.10,.15],[.65,.10,.15,.05,.05],[.15,.42,.18,.10,.15],[.60,.40,0,0,0]])
names=['Balanced','Growth','Defensive','60/40']
Y=R@weights.T; paths=np.vstack([np.ones(4)*100,np.cumprod(1+Y,axis=0)*100])
ann=(paths[-1]/100)**.5-1
vols=Y.std(axis=0,ddof=1)*np.sqrt(12)
ex=Y-R[:,4,None]; sharpe=ex.mean(axis=0)/ex.std(axis=0,ddof=1)*np.sqrt(12)
dd=paths/np.maximum.accumulate(paths,axis=0)-1
mdd=dd.min(axis=0); cov=np.cov(R,rowvar=False,ddof=1)*12
w=weights[0]; rc=w*(cov@w)/(w@cov@w)
rf=(1+mu[4])**12-1
months=[f'{2025+i//12}-{i%12+1:02d}' for i in range(24)]
p=lambda a:f'{a*100:.1f}%'; pn=lambda a:f'{a*100:+.1f}%'; num=lambda a:f'{a:.2f}'
cols=['gold','blue','teal','mist']
prob=[.44,.26,.18,.12]
# Illustrative regime probability fixture and scenario shocks.
scenario=np.array([[-.12,.04,-.035,.035,.0],[-.08,-.075,-.045,.055,.0],[.08,.015,.04,.025,.0],[-.17,-.02,-.09,.025,.0]])
slabels=['Growth slowdown','Inflation surprise','Soft landing','Credit shock']
sreturn=scenario@w
# Synthetic calibration bins; predetermined outcomes with an illustrative probability forecast.
pp=np.array([.10,.25,.40,.55,.70,.85]); nn=np.array([20,20,20,20,20,20]); successes=np.array([3,5,9,10,14,16]); actual=successes/nn
brier=(successes*(1-pp)**2+(nn-successes)*pp**2).sum()/nn.sum()
base=.50; baseb=(successes*(1-base)**2+(nn-successes)*base**2).sum()/nn.sum()
fixture={'notice':'synthetic, not market observations or validated results','seed':20261230,'assets':assets,'months':months,'monthly_returns':R.tolist(),'strategies':names,'weights':weights.tolist(),'model_probs':pp.tolist(),'model_bin_n':nn.tolist(),'model_bin_positive':successes.tolist(),'scenarios':slabels,'asset_shocks':scenario.tolist(),'regime_probabilities':prob}
(ROOT/'synthetic_fixture.json').write_text(json.dumps(fixture,indent=2))

# 01. Cover
start(1,'cover','Cover','mid',True)
box(0,0,8,H,'gold');monogram(M+18,61,17)
track(M+48,44,'REGIME',22,'gold',5,'S')
track(M+49,79,'SOVEREIGN PUBLICATIONS',8,'mist',2.1)
rule(M,111,W-M,111,'gold',.65)
track(M,146,'WEEKLY INTELLIGENCE  /  DESIGN REFERENCE',8.7,'teal',1.2)
tx(M,191,'The Architecture',42,'S','light',maxw=CW)
tx(M,248,'of Capital',52,'S','light')
tx(M,321,'Global economics & investment strategy',13,'SI','gold')
globe(W/2,519,124)
rule(M,685,W-M,685,'gold',.6)
tx(M,706,'30 DECEMBER 2026',10,'IB','light')
tx(W-M,706,'PROFESSIONAL EDITION',9,'M','mist','right')
para(M,731,'Sovereign Hybrid v1.0  |  Sample publication',CW,11,15,'I','light')
badge(M,760,'ILLUSTRATIVE DATA ONLY','midpanel','gold')
tx(W-M,765,'NO LIVE INVESTMENT RESULTS',7.3,'M','mist','right')
finish(1,True)

# 02. Contents
start(2,'contents','Contents','ivory')
head('Publication guide','Inside this edition','A single editorial system for decision briefs, analytical exhibits and reproducible research.')
items=[('Executive briefing','executive',3,'Meridian Ivory'),('Macroeconomic intelligence','macro',4,'Atlas Ocean'),('Capital architecture','capital',5,'Arctic Platinum'),('Strategy Arena','strategy',6,'Sovereign exhibit'),('Risk observatory','risk',7,'Arctic Platinum'),('Economic Time Machine','scenario',8,'Atlas / Platinum'),('Model evolution','model',9,'Obsidian / Platinum'),('Investment mathematics','math',10,'White technical'),('Evidence & provenance','appendix',11,'White technical'),('Publication design standard','design',12,'Meridian / Platinum')]
label(M,177,'Navigate the publication')
for i,(t,k,pn_,style) in enumerate(items):
    yy=202+i*43
    tx(M,yy,f'{pn_:02d}',11,'M','goldink');tx(M+42,yy-2,t,15,'S','ink')
    tx(W-M,yy+2,style,8.1,'I','muted','right')
    rule(M,yy+29,W-M,yy+29,'line',.55);link(M,yy-5,CW,37,k)
note(M,655,CW,'Reading this sample','All financial values and model diagnostics are synthetic. The design is the reference; the numbers are not a recommendation, backtest, live valuation or approved model output.')
para(M,747,'Click any chapter above, or use your PDF viewer’s bookmarks.',CW,9,13,'I','muted')
finish(2)

# 03. Executive
start(3,'executive','Executive briefing','ivory')
head('Executive intelligence','Capital in perspective.','A compact overview of the same hypothetical 24-month data used throughout this sample publication.')
mw=(CW-2*G)/3
metric(M,170,mw,'Annualized return',p(ann[0]),'Balanced | compounded')
metric(M+mw+G,170,mw,'Annualized volatility',p(vols[0]),'Monthly sample estimate')
metric(M+2*(mw+G),170,mw,'Cash allocation',p(w[-1]),'Fixed target weight')
section(M,273,'The evidence at a glance','Growth of a hypothetical 100-unit allocation')
box(M,315,CW,227,'white',stroke='line',r=4)
legend(M+17,328,[('Balanced','tealD'),('60/40 reference','blueD')],step=175)
lo=math.floor(min(paths[:,0].min(),paths[:,3].min())/10)*10;hi=math.ceil(max(paths[:,0].max(),paths[:,3].max())/10)*10
linechart(M+10,352,CW-20,175,[('Balanced',paths[:,0],'tealD'),('60/40',paths[:,3],'blueD')],low=lo,high=hi,yticks=round((hi-lo)/10)+1,labels=[(0,'Jan 25'),(8,'Aug 25'),(16,'Apr 26'),(24,'Dec 26')])
colw=(CW-G)/2
label(M,566,'What the sample shows');label(M+colw+G,566,'What remains unknown')
para(M,590,f'The balanced allocation compounds at {p(ann[0])}, compared with {p(ann[3])} for the 60/40 reference. Its annualized volatility is {p(vols[0])}. This is a distinction between the two sample paths, not evidence of live investment skill.',colw,10.4,15.2,maxh=110)
para(M+colw+G,590,'No transaction costs, taxes, financing constraints, slippage or genuine out-of-sample observations are included. A live report must retain the actual evidence, benchmark definitions and uncertainty.',colw,10.4,15.2,maxh=110)
note(M,701,CW,'Decision status: not assessed','This is a graphic and mathematical demonstration only. No strategy is approved, no order is proposed and no investment action is implied.')
finish(3)

# 04. Macro dark exhibit
start(4,'macro','Macroeconomic intelligence','atlas',True)
head('Regime Compass','The economic cycle.','Illustrative regime probabilities and relative macroeconomic conditions; not current economic observations.',True)
x=M;y=175;qw=(CW-5)/2;qh=147
qs=[('Expansion',prob[0],'teal','High growth / low inflation'),('Inflationary growth',prob[1],'gold','High growth / high inflation'),('Slowdown',prob[2],'blue','Low growth / low inflation'),('Stagflation',prob[3],'pink','Low growth / high inflation')]
for i,(name,v,co,sub) in enumerate(qs):
    xx=x+(i%2)*(qw+5);yy=y+(i//2)*(qh+5)
    box(xx,yy,qw,qh,'atlaspanel',r=4);box(xx+0,yy,4,qh,co)
    tx(xx+15,yy+16,name,13,'IB','light')
    tx(xx+15,yy+44,p(v),36,'S',co)
    tx(xx+15,yy+100,sub,9,'I','mist')
    box(xx+15,yy+121,qw-30,7,'#294450',r=3);box(xx+15,yy+121,(qw-30)*v,7,co,r=3)
circle(W/2,y+qh+2.5,20,'atlas','gold',1.2);tx(W/2,y+qh-10,'REGIME',6.5,'M','gold','center');tx(W/2,y+qh+1,'100%',10.4,'S','light','center')
caption(M,485,'Probability mass sums to 100%. Regime labels and values are fixed design fixtures; no calibration or external data source is implied.',CW,True)
section(M,532,'Economic transmission','Hypothetical standardized indicator scores',True)
items=[('Growth',.6,'teal'),('Inflation',.3,'gold'),('Policy tightness',-.2,'blue'),('Credit conditions',-.4,'pink')]
gx=M+158;gw=CW-198;center=gx+gw/2
for i,(lab,v,co) in enumerate(items):
    yy=574+i*32;tx(M,yy,lab,9.4,'I','light');box(gx,yy+1,gw,13,'atlaspanel',r=2)
    rule(center,yy-2,center,yy+17,'mist',.6)
    box(min(center,center+v*gw/2),yy+1,abs(v*gw/2),13,co,r=2)
    tx(W-M,yy-2,f'{v:+.1f}',9,'M','light','right')
tx(gx,700,'-1',8,'M','mist');tx(center,700,'0',8,'M','mist','center');tx(gx+gw,700,'+1',8,'M','mist','right')
note(M,712,CW,'Interpretation','In a production report, publish the regime model, as-of time, uncertainty, data vintage and observed drivers for every inference.',True)
finish(4,True)

# 05. Capital architecture
start(5,'capital','Capital architecture')
head('Portfolio intelligence','Where capital meets risk.','A hypothetical allocation across five assets, with capital weight and signed variance contribution shown separately.')
section(M,171,'Allocation architecture','Fixed target weights | sum = 100%')
co=['#37596B','#398D85','#789DBF','#BF9E64','#DCE5E9']
xx=M
for i,z in enumerate(w):
    ww=CW*z;box(xx,213,ww-2,108,co[i],r=2)
    tx(xx+8,236,f'{z*100:.0f}%',21 if ww>83 else 14,'S','white' if i<4 else 'ink',maxw=ww-16)
    s=['Equity','Govt. bonds','IG credit','Gold','Cash'][i]
    para(xx+8,267,s,ww-16,9,12,'IB','white' if i<4 else 'ink',maxh=25)
    xx+=ww
caption(M,334,'Area is proportional to portfolio weight. No holdings are represented.',CW)
section(M,376,'Capital weight vs. variance contribution','Variance contributions can be negative for diversifying assets.')
rows=[[a,p(ww),pn(rr)] for a,ww,rr in zip(assets,w,rc)]+[['Total',p(w.sum()),p(rc.sum())]]
table(M,416,CW,['Asset','Capital weight','Signed variance share'],rows,[.43,.25,.32],rowh=30)
section(M,648,'Risk composition')
# paired bar graphic with the same signed risk values; draw horizontal positive and negative region.
maxv=max(.50,max(abs(rc))); scale=maxv*1.12
bx=M+138;bw=CW-150;center=bx+bw*.24
for i,(a,ww,rr) in enumerate(zip(assets,w,rc)):
    y=675+i*19;tx(M,y,a,8.6,'I','muted')
    rule(center,y-2,center,y+13,'line',.5)
    width=abs(rr)/scale*bw*.70
    if width>.05:box(center if rr>=0 else center-width,y+2,width,8,'tealD' if rr>=0 else 'blueD',r=2)
    tx(W-M,y,pn(rr),8.6,'M','muted','right')
finish(5)

# 06. Strategy exhibit
start(6,'strategy','Strategy Arena','platinum')
head('Comparative performance','Strategy Arena.','Identical synthetic returns, fixed weights and a common two-year measurement window for all candidates.')
box(M,165,CW,326,'mid',r=5)
section(M+17,181,'Performance Theatre','Indexed wealth | base 100 at start of sample',True)
legend(M+17,224,[('Balanced','gold'),('Growth','blue'),('Defensive','teal'),('60/40','mist')],True,114)
lo2=math.floor(paths.min()/10)*10;hi2=math.ceil(paths.max()/10)*10
linechart(M+13,249,CW-26,206,[(n,paths[:,i],cols[i]) for i,n in enumerate(names)],lo2,hi2,yticks=round((hi2-lo2)/10)+1,labels=[(0,'Jan 25'),(6,'Jun 25'),(12,'Dec 25'),(18,'Jun 26'),(24,'Dec 26')],dark=True)
tx(M+17,466,'SYNTHETIC HISTORY  /  MONTHLY REBALANCING',7.4,'M','mist')
section(M,516,'Comparative evidence','Annualized geometric returns; sample standard deviation; excess-return Sharpe.')
rows=[[n,p(ann[i]),p(vols[i]),num(sharpe[i]),p(mdd[i])] for i,n in enumerate(names)]
table(M,555,CW,['Profile','Return','Vol.','Sharpe','Max DD'],rows,[.28,.19,.17,.17,.19],rowh=29)
note(M,712,CW,'No ranking or approval','Return, risk and drawdown describe this synthetic path only. Real strategies require costs, constraints, validation and comparable benchmark evidence.')
finish(6)

# 07. Risk
start(7,'risk','Risk observatory')
head('Risk intelligence','Resilience under pressure.','Downside behavior and simple portfolio shock sensitivities, with signs retained rather than hidden.')
mw=(CW-2*G)/3
metric(M,169,mw,'Max drawdown',p(mdd[0]),'Balanced | peak to trough',fill='platinum')
metric(M+mw+G,169,mw,'Volatility',p(vols[0]),'Annualized estimate',fill='platinum')
metric(M+2*(mw+G),169,mw,'Worst month',p(Y[:,0].min()),'24 monthly observations',fill='platinum')
section(M,271,'Drawdown anatomy','Balanced and 60/40 reference | from prior peak')
legend(M,311,[('Balanced','tealD'),('60/40 reference','blueD')],step=170)
lb=math.floor(dd.min()*100/5)*5
linechart(M,337,CW,181,[('Balanced',dd[:,0]*100,'tealD'),('60/40',dd[:,3]*100,'blueD')],lb,0,yticks=round(-lb/5)+1,labels=[(0,'Jan 25'),(12,'Dec 25'),(24,'Dec 26')],fmt=lambda q:f'{q:.0f}%')
section(M,538,'Stress matrix','One-period asset-return shocks; weighted linear impact')
# diverging signed horizontal bars
smax=max(abs(sreturn))*.1+max(abs(sreturn));origin=M+251;right=W-M-58;left=M+132;extent=min(origin-left,right-origin)
for i,(s,val) in enumerate(zip(slabels,sreturn)):
    yy=581+i*35;tx(M,yy,s,9,'I','ink')
    rule(left,yy+8,right,yy+8,'line',.6);rule(origin,yy-3,origin,yy+20,'muted',.5)
    length=abs(val)/smax*extent
    box(origin if val>=0 else origin-length,yy+2,length,12,'tealD' if val>=0 else 'red',r=2)
    tx(W-M,yy+1,pn(val),10,'M','tealD' if val>=0 else 'red','right')
note(M,712,CW,'Stress is conditional, not a probability','The shocks are hypothetical and simultaneous. The linear result omits convexity, liquidity effects, path dependence and rebalancing.')
finish(7)

# 08. Scenario / uncertainty
start(8,'scenario','Economic Time Machine','ivory')
head('Intelligence Studio','Alternative futures.','An illustrative conditional fan chart and a transparent map of the assumptions behind it.')
box(M,170,CW,330,'atlas',r=5)
section(M+16,187,'Conditional path | base 100','Hypothetical log-normal illustration, not a calibrated forecast',True)
tt=np.arange(13)/12
sig=.085; drift=.045
med=100*np.exp(drift*tt);lower=100*np.exp(drift*tt-1.645*sig*np.sqrt(tt));upper=100*np.exp(drift*tt+1.645*sig*np.sqrt(tt))
lo3=math.floor(lower.min()/5)*5; hi3=math.ceil(upper.max()/5)*5
linechart(M+12,242,CW-24,205,[('Median',med,'gold'),('Upper',upper,'teal'),('Lower',lower,'teal')],lo3,hi3,yticks=round((hi3-lo3)/5)+1,labels=[(0,'0 mo'),(3,'3 mo'),(6,'6 mo'),(9,'9 mo'),(12,'12 mo')],dark=True,band=(lower,upper,'#204653'))
legend(M+17,467,[('Median','gold'),('90% interval','teal')],True,160)
section(M,523,'Assumption passport','Parameters are selected solely to demonstrate the visual grammar.')
table(M,563,CW,['Assumption','Illustrative value'],[['Starting index','100'],['Log-return drift (annual)','4.5%'],['Log-return volatility (annual)','8.5%'],['Interval','Central 90% under model'],['Horizon','12 months']],[.63,.37],rowh=24)
note(M,712,CW,'Production requirement','Use genuine model forecasts, deterministic data vintages and empirically assessed coverage. Never label this sample as a forecast.')
finish(8)

# 09. Model technical
start(9,'model','Model evolution')
head('Quantitative evidence','Behind the model.','A synthetic binary event calibration example demonstrates model diagnostics and review status.')
mw=(CW-2*G)/3
metric(M,170,mw,'Brier score',num(brier),'Six synthetic bins',fill='platinum')
metric(M+mw+G,170,mw,'Reference Brier',num(baseb),'Fixed 0.50 forecast',fill='platinum')
metric(M+2*(mw+G),170,mw,'Observations',str(nn.sum()),'20 per bin',fill='platinum')
section(M,269,'Reliability diagram','Observed event frequency vs. predicted probability | dashed = ideal calibration')
box(M,311,CW,235,'platinum',r=4)
# weighted graph with clear ticks, diagonal and sample bins
lx=M+52;rx=W-M-24;ty=337;by=509
X=lambda t:lx+(rx-lx)*t; YY=lambda t:by-(by-ty)*t
for v in [0,.25,.5,.75,1]:
    rule(X(v),ty,X(v),by,'line',.55);rule(lx,YY(v),rx,YY(v),'line',.55)
    tx(X(v),by+7,f'{v:.2f}',8,'M','muted','center');tx(lx-9,YY(v)-4,f'{v:.2f}',8,'M','muted','right')
rule(lx,by,rx,ty,'muted',1,[3,3])
path([(X(a),YY(b)) for a,b in zip(pp,actual)],'blueD',1.6)
for a,b in zip(pp,actual):circle(X(a),YY(b),4,'blueD','white',.8)
tx(M+15,322,'Observed',8,'I','muted');tx(W-M-14,535,'Predicted probability',8,'I','muted','right')
section(M,573,'Review and governance')
table(M,605,CW,['Control','Sample state'],[['Model version','Synthetic fixture v1'],['Out-of-sample validation','Not performed'],['Drift / stability monitoring','Not assessed'],['Recalibration / promotion','Not authorized']],[.58,.42],rowh=29)
caption(M,763,'Scores demonstrate calculation and display only. A production report must show real model lineage, dates, validation and governance.',CW)
finish(9)

# 10. Mathematics
start(10,'math','Investment mathematics')
head('Technical methodology','The mathematics of capital.','Clean vector typesetting with defined inputs, explicit conventions and reproducible sample values.')
blocks=[
('01  Portfolio variance',r'$\sigma_p^2=\mathbf{w}^{\mathsf{T}}\Sigma\,\mathbf{w}$',f'Annualized covariance uses 12 times the sample monthly covariance. For the balanced profile, annualized volatility is {p(vols[0])}.'),
('02  Signed risk shares',r'$RC_i=\dfrac{w_i(\Sigma\mathbf{w})_i}{\mathbf{w}^{\mathsf{T}}\Sigma\mathbf{w}},\quad\sum_i RC_i=1$',f'Risk shares use the same covariance and weights as portfolio variance. Equity contributes {pn(rc[0])} of sampled variance.'),
('03  Compounded annualized return',r'$R_{ann}=\left[\prod_{t=1}^{T}(1+r_{p,t})\right]^{12/T}-1$',f'With T = 24 monthly returns, the balanced synthetic path annualizes to {p(ann[0])}. The return is geometric, not an arithmetic average.'),
('04  Excess-return Sharpe ratio',r'$S=\sqrt{12}\,\dfrac{\overline{r_p-r_f}}{s(r_p-r_f)}$',f'Use monthly aligned excess returns and their sample standard deviation. The fixture cash proxy compounds to {p(rf)} per year; balanced Sharpe is {num(sharpe[0])}.'),
('05  Probability calibration',r'$BS=\dfrac{1}{N}\sum_{i=1}^{N}(p_i-y_i)^2$',f'For the illustrative binary outcomes, Brier score equals {brier:.3f}. Lower is better on the same event definition and evaluation sample.')]
for i,(title,formula,body) in enumerate(blocks):
    yy=165+i*122
    label(M,yy,title);box(M,yy+20,CW,46,'platinum',r=3);eq(M,yy+27,CW,formula,19 if i==1 else 21)
    para(M,yy+76,body,CW,9.4,13.4,'I','muted',maxh=40)
finish(10)

# 11. Appendix
start(11,'appendix','Evidence & provenance')
head('Technical appendix','Evidence passport.','Every published number must be traceable to a defined series, metric convention, sample and transformation.')
section(M,166,'Dataset register','Synthetic data specification | no external market inputs')
table(M,206,CW,['Field','Definition'],[['Fixture','PCG64 seed 20261230'],['Sample, monthly','Jan 2025 - Dec 2026'],['Number of observations','24'],['Portfolio treatment','Fixed weights / monthly reset'],['Return convention','Simple monthly, total growth'],['Currency and costs','Unitless, no costs or taxes']],[.49,.51],rowh=25,fs=8.8)
section(M,398,'Example observations','Monthly asset returns | first five fabricated periods')
rows=[[months[i]]+[pn(v) for v in R[i]] for i in range(5)]
table(M,437,CW,['Period','Equity','Gov.','Credit','Gold','Cash'],rows,[.20,.16,.16,.16,.16,.16],rowh=26,fs=8.6)
section(M,618,'Production evidence checklist')
checks=[('Data lineage','Source, timestamp, vintage, series identity and missingness'),('Metric definitions','Units, frequency, benchmarks and return conventions'),('Model provenance','Version, evaluation windows, calibration and approvals'),('Reproducibility','Inputs, parameters, code version and generation identifier')]
for i,(a,b) in enumerate(checks):
    yy=651+i*31;circle(M+4,yy+6,3,None,'goldink');tx(M+15,yy,a,9.4,'IB','ink');tx(M+144,yy,b,8.6,'I','muted',maxw=CW-144)
finish(11)

# 12. Design reference
start(12,'design','Publication design standard','ivory')
head('Sovereign Hybrid v1.0','The publication language.','The exact page geometry, typography and visual tokens used by this reference. Adopt these styles without changing the underlying financial results.')
section(M,174,'Identity & color')
sw=[('Sovereign','mid'),('Atlas','atlas'),('Gold','gold'),('Meridian','ivory'),('Platinum','platinum'),('Obsidian','obsidian')]
ww=(CW-5*8)/6
for i,(nm,co_) in enumerate(sw):
    x=M+i*(ww+8);box(x,210,ww,52,co_,stroke='line',r=3)
    tx(x,269,nm,8.3,'IB','ink',maxw=ww);tx(x,284,P[co_],7.7,'M','muted')
section(M,319,'Typography and dimensions')
table(M,355,CW,['Component','Reference specification'],[['Headline family','Playfair Display Regular'],['Body and tables','Inter Regular / Bold'],['Metadata','DejaVu Sans Mono'],['Page title / body','31 pt / 10.4 pt'],['Tables / metadata','8.6-9 pt / 7.1-9 pt'],['Paper / margin','A4 portrait / 52 pt'],['Grid / gutter','12-column concept / 14 pt'],['Chart geometry','Vector paths, labeled axes']],[.47,.53],rowh=26,fs=8.8)
section(M,614,'Page atmosphere')
for i,(a,b,co_) in enumerate([('Editorial','Meridian Ivory','ivory'),('Analytical','Arctic Platinum','platinum'),('Signature exhibit','Atlas / Sovereign','mid'),('Technical','White / graphite','white')]):
    x=M+(i%2)*((CW-G)/2+G);yy=649+(i//2)*48
    box(x,yy,31,34,co_,stroke='line',r=2)
    tx(x+42,yy+1,a,9.3,'IB','ink')
    tx(x+42,yy+17,b,8.6,'I','muted')
caption(M,756,'Exact embedded fonts are the available editorial and monospace substitutes for Newsreader and IBM Plex Mono proposed in the concept. This rendered reference defines v1.0.',CW)
finish(12)

# 13. Closing cover
start(13,'closing','Closing cover','mid',True)
box(0,0,8,H,'gold')
monogram(W/2,189,33);track(W/2,241,'REGIME',30,'gold',7,'S','center')
track(W/2,291,'SOVEREIGN PUBLICATIONS',9,'mist',2.8,'IB','center')
rule(W/2-100,322,W/2+100,322,'gold',.7)
tx(W/2,345,'Intelligence with perspective.',21,'SI','light','center')
globe(W/2,512,100)
rule(M,684,W-M,684,'gold',.7)
tx(M,705,'SOVEREIGN HYBRID  /  VERSION 1.0',9.4,'M','gold')
para(M,731,'Design reference for the REGIME publication system. All displayed financial and model data are synthetic, with no live investment results or execution authority.',CW,10.4,15,'I','mist')
tx(M,784,'REGIME | SOVEREIGN INTELLIGENCE',8,'M','mist')
finish(13,True)

C.save()
print(OUT)
print('Metrics:',dict(zip(names,zip(ann.tolist(),vols.tolist(),sharpe.tolist(),mdd.tolist()))))

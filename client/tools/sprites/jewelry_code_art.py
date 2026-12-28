"""Twenty rings and necklaces drawn by code, 32 x 32, hard alpha (O1241, owner 2026-12-28 "arte do amuleto muito ruim"; pair 126).

A loop or a band, and on it what the item's name says; each part in a dark outline, light from the top left. No picture is
read. `tile(server id)` is one icon; gen_jewelry_art.py puts them in the atlas art_import/jewelry.png."""
import math
import numpy as np

OUT=(12,8,8)
# ------------------------------------------------------------------ the foxtail amulet
F=[(74,24,16),(124,42,18),(176,68,22),(214,100,30),(240,142,52),(252,190,98)]
C=[(110,92,84),(166,146,128),(214,200,178),(246,238,220)]
G=[(70,42,16),(126,82,26),(190,136,42),(232,190,82),(255,238,160)]
def bez(p,t):
    a=(1-t)
    return tuple(a**3*p[0][i]+3*a*a*t*p[1][i]+3*a*t*t*p[2][i]+t**3*p[3][i] for i in(0,1))
def tail(P,R,tip,jag=1.0,zz=1.3):
    """each pixel: nearest point of the spine; side and distance give the light"""
    ts=np.linspace(0,1,400); pts=np.array([bez(P,t) for t in ts])
    im=np.zeros((32,32,4),np.uint8)
    for y in range(32):
        for x in range(32):
            px,py=x+.5,y+.5
            r=np.array([np.interp(t,*zip(*R)) for t in ts])
            d=np.hypot(pts[:,0]-px,pts[:,1]-py); k=int(np.argmin(d-r)); t=ts[k]
            a=pts[min(k+1,399)]-pts[max(k-1,0)]; a=a/np.hypot(*a)
            s=(px-pts[k,0])*a[1]-(py-pts[k,1])*a[0]     # + = right of the way down
            q=s/max(r[k],.5)
            L=t*24                                       # length along the tail, px
            lock=((L+abs(s)*1.1)%4)/4                    # chevron locks of fur sweeping to the tip
            edge=r[k]+jag*(lock-.45)*(t>.12)*(t<.92)
            if d[k]>edge: continue
            light=.62-.52*q*(1 if a[1]>=0 else -1)-.10*(d[k]/max(r[k],.5))**2
            light+=(.22 if lock<.28 else -.16 if lock>.78 else 0)
            white=t>tip+zz*.05*math.cos(s*2.2)
            ramp=C if white else F
            i=int(np.clip(light*len(ramp),0,len(ramp)-1))
            im[y,x]=ramp[i]+(255,)
    return im
def line(im,col=OUT):
    """the shape in a dark outline of one pixel"""
    a=im[...,3]>0; o=im.copy()
    for y in range(32):
        for x in range(32):
            if a[y,x]: continue
            if any(0<=y+j<32 and 0<=x+i<32 and a[y+j,x+i] for j,i in((0,1),(1,0),(0,-1),(-1,0))): o[y,x]=col+(255,)
    return o
LINKS=((15,1),(14,1),(13,1),(12,1),(11,2),(10,2),(9,3),(8,4),(7,5),(7,6),(7,7),(8,8),(9,9),(10,10),(11,10),(12,11),(13,11),(14,11))
def chain():
    """a gold chain: the left half as drawn, the right half mirrored and in the shade"""
    im=np.zeros((32,32,4),np.uint8)
    for i,(x,y) in enumerate(LINKS):
        im[y,x]=G[(4 if 4<=i<=7 else 3) if i%2 else 2]+(255,)
        im[y,31-x]=G[3 if i%2 else 2]+(255,)
    return im
def calm(im):
    """a pixel no neighbour shares takes the colour most of its neighbours have"""
    o=im.copy()
    for y in range(1,31):
        for x in range(1,31):
            if not im[y,x,3]: continue
            n=[tuple(im[y+j,x+i]) for j,i in((0,1),(1,0),(0,-1),(-1,0)) if im[y+j,x+i,3]]
            if tuple(im[y,x]) not in n and n: o[y,x]=max(sorted(set(n)),key=n.count)
    return o
def cap(x,y):
    im=np.zeros((32,32,4),np.uint8)
    rows=[[None,3,2,None],[4,3,2,1],[3,4,2,1]]
    for j,r in enumerate(rows):
        for i,c in enumerate(r):
            if c is not None: im[y+j,x+i]=G[c]+(255,)
    return im
def foxtail():
    P=((16,14),(20.5,17.5),(21.5,23),(11.5,29.6))
    R=((0,1.9),(.25,3.1),(.5,4.5),(.72,3.9),(.88,2.2),(1,.3))
    return over(line(chain()),line(calm(tail(P,R,.66))),line(cap(14,11)),chain())
# ------------------------------------------------------------------ the tools
def H(s): return [tuple(int(c[i:i+2],16) for i in (0,2,4)) for c in s.split()]
R={ # dark to light
 'gold':H('46290f 7e521a be882a e8be52 ffeea0'), 'silver':H('2c3038 565e6c 8c96a4 c4ccd4 f6fafc'),
 'bronze':H('3a1e12 6c3a1e a0602e cc8c4a f0c080'), 'iron':H('16141c 2c2834 4a4456 726a80 a69eb4'),
 'cord':H('2a1a12 4c3020 74503a 9c7454 c49c78'), 'ruby':H('4a0614 8c0e22 cc1e2e f0504a ffb8a0'),
 'green':H('0c3018 146030 22963c 58cc50 c4f890'), 'blue':H('0e1c50 1c3e92 2a72d0 54b0f0 c4ecff'),
 'violet':H('28104c 502082 8238b8 b86ce4 ecc0ff'), 'bone':H('4e443c 8a7c6c baaa90 e0d4b6 fcf6e2'),
 'onyx':H('08080c 14141c 24242e 40404e d0d4e8'), 'pearl':H('5c5870 9a94ac cac6d4 ece8ee ffffff'),
 'teal':H('0a2c34 105058 1c8484 44bcac b0f0dc'), 'amber':H('5c2208 a04a0c dc8412 fcc034 fff0a8'),
 'pink':H('5a1040 9c2064 d8488c f48cb4 ffd8e4'), 'yellow':H('5c4408 a07c10 dcb41c f8e048 fffac0'),
 'orange':H('5a2008 a0400c e07018 fca43c ffdc98')}
def new(): return np.zeros((32,32,4),np.uint8)
def put(im,x,y,ramp,v):
    if 0<=x<32 and 0<=y<32: im[y,x]=R[ramp][int(np.clip(v,0,.999)*5)]+(255,)
def over(*ls):
    o=new()
    for l in ls: m=l[...,3]>0; o[m]=l[m]
    return o
def oval(cx,cy,rx,ry,ramp,shine=True,lo=.12,hi=.86):
    """a rounded stone: light from the top left, a glint"""
    im=new()
    for y in range(32):
        for x in range(32):
            u,v=(x+.5-cx)/rx,(y+.5-cy)/ry; d=u*u+v*v
            if d<=1: put(im,x,y,ramp,lo+(hi-lo)*(.5-.42*(u+v)*.8-.12*d+(.28 if u+v>.75 else 0)*.6))
    if shine: put(im,int(cx-rx*.38),int(cy-ry*.45),ramp,.99)
    return im
def inside(p,x,y):
    c=False
    for (ax,ay),(bx,by) in zip(p,p[1:]+p[:1]):
        if (ay>y)!=(by>y) and x<(bx-ax)*(y-ay)/(by-ay)+ax: c=not c
    return c
def poly(im,p,ramp,v,v2=None):
    """a flat facet; with v2 the light falls from v at the top to v2 at the foot"""
    ys=[q[1] for q in p]; a,b=min(ys),max(ys)
    for y in range(32):
        for x in range(32):
            if inside(p,x+.5,y+.5): put(im,x,y,ramp,v if v2 is None else v+(v2-v)*(y+.5-a)/(b-a))
    return im
def art(im,x0,y0,rows,keys):
    """pixels by hand: a letter of `keys` is (ramp, step 0-4)"""
    for j,r in enumerate(rows):
        for i,c in enumerate(r):
            if c in keys: k,s=keys[c]; put(im,x0+i,y0+j,k,(s+.5)/5)
    return im
def loop(ramp,kind='links'):
    im=new()
    for i,(x,y) in enumerate(LINKS):
        if kind=='cord': a=b=2 if i%3 else 1
        else: a,b=(3 if i%2 else 2),(3 if i%2 else 2)
        a+=(1 if 4<=i<=7 else 0); b-=(1 if i>8 else 0)
        put(im,x,y,ramp,(a+.5)/5); put(im,31-x,y,ramp,(b+.5)/5)
    return line(im)
def bail(ramp): return line(art(new(),14,11,['.32.','4321'],{str(k):(ramp,k) for k in range(5)}))
def neck(ramp,*parts,cord=False,own=None): return over(loop(ramp,'cord' if cord else 'links'),bail(own or ramp),*parts)
def band(ramp):
    """a ring seen from above and a little to the side"""
    im=new(); cx,cy,a=15.5,20.0,math.radians(-14)
    for y in range(32):
        for x in range(32):
            dx,dy=x+.5-cx,y+.5-cy
            u,v=dx*math.cos(a)+dy*math.sin(a),-dx*math.sin(a)+dy*math.cos(a)
            o=(u/11)**2+(v/9.4)**2; h=((u-.6)/7.6)**2+((v+1.2)/6)**2
            if o>1: continue
            if h<=1: continue
            t=math.atan2(v,u); lit=.52+.34*math.cos(t+2.3)
            lit+= .22 if h<1.32 and v>0 else -.16 if o>.84 and v>0 else 0
            if v<0 and h<1.3: lit-=.25
            put(im,x,y,ramp,lit)
    for t in (2.45,2.6): put(im,int(cx+9.4*math.cos(t)),int(cy+7.6*math.sin(t)),ramp,.99)
    return line(im)
def step_cut(cx,cy,w,h,ramp):
    """a step cut stone"""
    p=lambda k:[(cx-w*k,cy-h*k*.55),(cx-w*k*.55,cy-h*k),(cx+w*k*.55,cy-h*k),(cx+w*k,cy-h*k*.55),(cx+w*k,cy+h*k*.55),(cx+w*k*.55,cy+h*k),(cx-w*k*.55,cy+h*k),(cx-w*k,cy+h*k*.55)]
    im=new(); o=p(1)
    for i,v in enumerate((.75,.9,.6,.42,.12,.12,.3,.6)): poly(im,[o[i],o[(i+1)%8],(cx,cy)],ramp,v)
    q=p(.58); poly(im,q,ramp,.66,.42)
    put(im,int(cx-w*.4),int(cy-h*.4),ramp,.99); return im
# ------------------------------------------------------------------ rings
def power(): return over(band('gold'),line(step_cut(15.5,10,8.6,7.4,'gold')),line(step_cut(15.5,9.6,5.6,4.8,'ruby')))
def death():
    k={'4':('bone',4),'3':('bone',3),'2':('bone',2),'1':('bone',1),'0':('onyx',0),'g':('green',3),'G':('green',4)}
    s=art(new(),10,2,['...44433...','..4444332..','.444443332.','.444433332.','.400430032.','.40G430g32.','.400420022.','..44302221.','...330221..','...433221..','...4.3.2...','...3.2.1...'],k)
    return over(band('iron'),line(s))
RAIN=('ruby','orange','yellow','green','blue','violet')
def prism_stone(cx,cy,w,h):
    im=new()
    for y in range(32):
        for x in range(32):
            u,v=(x+.5-cx)/w,(y+.5-cy)/h
            if abs(u)+abs(v)>1: continue
            b=RAIN[int(np.clip((u-v*.35+1)/2*6,0,5))]
            put(im,x,y,b,(.72 if v<0 else .5)+(.22 if u<0 and v<0 else 0)-(.2 if u>.25 and v>0 else 0))
    return im
def prismring(): return over(band('silver'),line(oval(15.5,10.5,6,5,'silver',False)),line(prism_stone(15.5,9,8.6,8)))
def temptation():
    s=over(oval(12.6,10,5.2,6.2,'ruby'),oval(18.2,10,5.2,6.2,'ruby',False,.02,.7))
    m=new()
    for y in range(4,17):
        for x in range(8,24):
            if s[y,x,3]: 
                u,v=(x+.5-15.5)/8,(y+.5-10)/6.4; put(m,x,y,'ruby',.5-.4*(u+v)-.1*(u*u+v*v))
    put(m,10,7,'ruby',.99); put(m,11,6,'ruby',.99); put(m,10,8,'ruby',.8)
    leaf=art(new(),15,1,['..4443.','c.43321','c..221.','c......'],{'4':('green',4),'3':('green',3),'2':('green',2),'1':('green',1),'c':('cord',2)})
    return over(band('gold'),line(m),line(leaf))
def butterfly():
    L=['.333......','43332.....','433332....','2433322...','.2334321..','..2333221.','...1222211','..2333221.','.2443321..','.243321...','..221.....']
    k={str(i):('blue',i) for i in range(5)}
    a=art(new(),5,3,L,k); b=np.zeros_like(a); b[:,:31]=a[:,::-1][:,1:]
    sh={R['blue'][i]:R['blue'][max(0,i-1)] for i in range(5)}
    for y in range(32):
        for x in range(32):
            if b[y,x,3]: b[y,x]=sh[tuple(int(c) for c in b[y,x,:3])]+(255,)
    body=art(new(),15,5,['4','3','3','2','3','2','2','1','1'],{str(i):('gold',i) for i in range(5)})
    return over(band('gold'),line(over(a,b)),body)
# ------------------------------------------------------------------ necklaces
def disc(ramp,cx=15.5+.5,cy=21,r=8.2):
    im=new()
    for y in range(32):
        for x in range(32):
            u,v=(x+.5-cx)/r,(y+.5-cy)/r; d=math.hypot(u,v)
            if d<=1:
                l=.5-.5*(u+v)/max(d,.01)*.7
                put(im,x,y,ramp,l+.1 if d>.76 else (.95-l)*.8 if d>.62 else .46-.12*(u+v))
    return im
def bronze():
    d=disc('bronze'); k={str(i):('bronze',i) for i in range(5)}
    for y in range(32):
        for x in range(32):
            if math.hypot(x+.5-16,y+.5-21)<=5.2: put(d,x,y,'bronze',.1 if y<19 else .28)
    art(d,12,17,['...43...','...43...','.4.43.2.','44443322','33332211','.3.32.1.','...32...','...21...'],k)
    return neck('bronze',line(d))
def protection():
    im=new(); s=[(8.5,14.5),(16,13.2),(23.5,14.5),(23.3,22),(20.5,27),(16,30.4),(11.5,27),(8.7,22)]
    poly(im,s,'silver',.8,.4)
    q=[(16+(x-16)*.72,21.3+(y-21.3)*.74) for x,y in s]
    poly(im,q,'blue',.62,.3)
    poly(im,[p for p in q if p[0]>=16],'blue',.42,.12)
    art(im,13,17,['..43..','..43..','444322','333211','..32..','..32..','..21..','..21..'],{str(i):('silver',i) for i in range(5)})
    return neck('silver',line(im))
def strange():
    im=new(); poly(im,[(6.5,14),(25.5,14),(16,30.5)],'bone',.78,.3); poly(im,[(16,14),(25.5,14),(16,30.5)],'bone',.55,.12)
    e=art(new(),10,16,['..444433....','.44vvvv33...','44vvVoov322.','.4vvvoov33..','..33vv22....'],{'4':('bone',4),'3':('bone',3),'2':('bone',2),'v':('violet',2),'V':('violet',4),'o':('onyx',0)})
    c=art(new(),15,24,['v','v','.','v'],{'v':('violet',1)})
    return neck('cord',line(im),line(e),c,cord=True)
def silver():
    im=new()
    for y in range(32):
        for x in range(32):
            a=math.hypot(x+.5-16,y+.5-21.8)/8.4; b=math.hypot(x+.5-18.6,y+.5-19.6)/6.3
            if a<=1 and b>1: put(im,x,y,'silver',.62-.5*((x+.5-16)+(y+.5-21.8))/12+(.2 if b<1.25 else 0))
    st=oval(18.4,20,2.6,2.6,'blue')
    return neck('silver',line(im),line(st))
def dragon():
    im=new()
    for p,v,w in (([(7,13),(12,17),(9.5,20)],.75,.4),([(25,13),(20,17),(22.5,20)],.55,.2),([(6,24),(10,20.5),(10.5,25)],.6,.3),([(26,24),(22,20.5),(21.5,25)],.4,.1),([(13,26),(19,26),(16,31)],.6,.15)): poly(im,p,'ruby',v,w)
    lid=oval(16,21.5,7.6,6.8,'ruby',False,.1,.8); eye=oval(16,21.5,5.6,4.2,'amber',False,.4,.95)
    slit=art(new(),15,18,['oo','oo','oo','oo','oo','oo','oo'],{'o':('onyx',0)}); put(slit,13,19,'amber',.99); put(slit,14,19,'amber',.99)
    return neck('gold',line(im),line(lid),line(eye),slit)
def elven():
    im=new(); s=[(16,13),(20.5,17),(22.5,21.5),(20.5,26),(16,31),(11.5,26),(9.5,21.5),(11.5,17)]
    poly(im,s,'green',.75,.5); poly(im,[p for p in s if p[0]>=16],'green',.45,.2)
    for y in range(14,30): put(im,15,y,'silver',.9-.02*(y-14))
    for j,y in enumerate((18,21,24)):
        for i in range(1,5-(j==2)):
            put(im,15-i,y-i//1+1,'green',.95); put(im,15+i,y-i+1,'green',.62)
    return neck('silver',line(im))
def garlic():
    B=['..3..','.43..','.433.','44332','43331','43221','.321.']
    k={str(i):('bone',i) for i in range(5)}
    im=loop('cord','cord'); 
    for x,y in ((3,4),(24,4),(6,11),(21,11)): im=over(im,line(art(new(),x,y,B,k)))
    big=art(new(),11,14,['....33....','....32....','...432....','..444322..','.44434332.','4443443322','4443443321','4433433321','.433433221','..3333221.','....21....'],k)
    return over(im,line(big))
def onyx():
    s=disc('gold',16,21.4,8.4); poly(s,[(8,15),(12,13),(12,17)],'gold',.9)
    return neck('gold',line(s),line(oval(16,21.4,5.6,5.8,'onyx',False,.0,.7)),art(new(),12,17,['..44.','.4...','4....'],{'4':('onyx',4)}))
def fan(ax,ay,r,ramp,up,spread=46,ribs=5,web=0.9):
    im=new()
    for y in range(32):
        for x in range(32):
            dx,dy=x+.5-ax,(ay-y-.5) if up else (y+.5-ay); k=math.hypot(dx,dy); t=math.degrees(math.atan2(dx,dy))
            if dy<=0 or abs(t)>spread: continue
            c=(t+spread)/(2*spread)*ribs; q=abs(c%1-.5)*2      # 0 on a rib, 1 between two
            if k>r-web*2*q*q-.02*abs(t): continue
            put(im,x,y,ramp,.72-.0062*(t+spread)*.9+(.2 if q<.35 else -.24 if q>.72 else 0)-(.14 if k<r*.35 else 0))
    return im
def deep():
    im=fan(16,29.5,15,'teal',True,48,5)
    base=art(new(),12,27,['.443321.','.433211.','..3221..'],{str(i):('teal',i) for i in range(5)})
    return neck('blue',line(over(im,base)),line(oval(16,23.6,2.9,2.9,'pearl',True,.3,1.)),own='gold')
def gill():
    return neck('cord',line(fan(16,12.5,18,'teal',False,40,5,1.8)),line(oval(16,15.4,2.6,2.4,'orange')),cord=True)
def prismneck(): return neck('silver',line(prism_stone(16,21.8,7.4,8.8)))
def feather(cx,top,a,l,ramp):
    im=new(); A=math.radians(a); d=(math.sin(A),math.cos(A)); n=(d[1],-d[0])
    for y in range(32):
        for x in range(32):
            dx,dy=x+.5-cx,y+.5-top; k=dx*d[0]+dy*d[1]; s=dx*n[0]+dy*n[1]
            if not 0<=k<=l: continue
            t=k/l; w=2.9*min(1,t*4)*(1 if t<.65 else math.sqrt(max(0,(1-t)/.35)))
            if abs(s)<=w+.25*(int(k+abs(s))%3==0): put(im,x,y,ramp,.95 if abs(s)<.5 else (.45+.2*(s>0))-.12*(int(k+abs(s))%3==0)-(.3 if t>.8 else 0))
    return line(im)
def exotic():
    return neck('gold',feather(14.6,14,-34,14.5,'green'),feather(17.4,14,34,14.5,'blue'),feather(16,14,0,17,'ruby'),line(oval(16,15,2.9,2.6,'amber')))
def rainbow():
    cx,cy,rx,ry=16,13.5,10.6,10.3; im=new(); n=14; cols=('ruby','orange','yellow','green','blue','violet','pink')
    ps=[(cx+rx*math.sin(2*math.pi*(i+.5)/n),cy-ry*math.cos(2*math.pi*(i+.5)/n),cols[(i if i<7 else 13-i)]) for i in range(n)]
    for x,y,c in ps: im=over(im,line(oval(round(x*2)/2,round(y*2)/2,2.1,2.1,c)))
    return over(im,line(prism_stone(16,25.6,4.6,5.4)))
def cobra():
    k={str(i):('gold',i) for i in range(5)}; k.update({'r':('ruby',2),'b':('green',3),'B':('green',1)})
    rows=['......4433......','.....444332.....','.....4r33r2.....','...4444332221...','..4443bbbb3211..','.4443BBBBBB2211.','.4433bbbbbb2211.','.443BBBBBBB2211.',
          '..443bbbbb211...','...43BBBB211....','....3bbbb21.....','....43BB321.....','..444433322211..','.44333333222211.','.33222222111111.','..222211111000..']
    return neck('gold',line(art(new(),8,14,rows,k)))
# server id -> its drawing
ART={2166:power,6300:death,18408:prismring,28691:temptation,26808:butterfly,2172:bronze,2200:protection,2161:strange,2170:silver,2201:dragon,2198:elven,2199:garlic,24851:onyx,15403:deep,18402:gill,18407:prismneck,27652:exotic,26807:foxtail,27251:rainbow,27215:cobra}


def tile(sid):
    """the icon of a server id, 32 x 32 RGBA; colour 0 under clear pixels"""
    a = ART[sid]().copy()
    a[a[..., 3] == 0] = 0
    return a

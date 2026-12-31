"""Articulated golfers with a constrained two-hand grip and a moving foreground walker."""
import math
from mathutils import Vector as V, Quaternion as Q
from stage import Props, Z, unit
from math import sin,cos,pi,sqrt
X=V((1,0,0));Y=V((0,1,0))
# shirt, pants, cap, trim, complexion
KIT=[('166698','ece6d8','fcf9ec','75d6d6','bb7149'),
     ('e75d38','22394d','f9f7df','ffc954','edb388'),
     ('125441','dedbc7','f3ebd9','a0ce6b','9b593a'),
     ('eee9d8','173953','174165','269fa1','bd7954'),
     ('865190','1b3048','f0cd52','f3e1ce','e6a873')]
BALL=V((0,-1.04,.055))
def mix(x,y,f):return x*(1-f)+y*f
def sat(x):return min(1,max(0,x))
def ease(x):x=sat(x);return x*x*(3-2*x)
def curve(knots,x):
    """Cubic Hermite interpolation with stationary endpoints."""
    if x<=knots[0][0]:return V(knots[0][1])
    if x>=knots[-1][0]:return V(knots[-1][1])
    j=1
    while knots[j][0]<x:j+=1
    x0,y0=knots[j-1];x1,y1=knots[j];d=x1-x0;u=(x-x0)/d
    y0=V(y0);y1=V(y1)
    a=V((0,)*len(y0)) if j==1 else (y1-V(knots[j-2][1]))*d/(x1-knots[j-2][0])
    b=V((0,)*len(y0)) if j==len(knots)-1 else (V(knots[j+1][1])-y0)*d/(knots[j+1][0]-x0)
    return y0+(y1-y0)*ease(u)+a*(u*(1-u)**2)-b*((1-u)*u*u)
def axisvec(t):return V((cos(t),sin(t),0))
def hinge(a,b,pole,length):
    delta=b-a
    n=delta.normalized()
    return (a+b)/2+(pole-n*pole.dot(n)).normalized()*sqrt(max(.00012,length**2-.25*delta.length_squared))

def face(p,neck,yaw,nod,kit,k=1):
    shirt,pants,cap,accent,skin=kit
    rot=Q(Z,yaw)@Q(X,nod)
    def local(x,y,z):return neck+rot@V((x*k,y*k,z*k))
    def blob(key,xyz,size,col):
        p.sphere(key,local(*xyz),tuple(k*d for d in size),col,rot)
    p.limb('Neck',neck-Z*.045*k,local(0,0,.092),.068*k,skin)
    blob('Face',(0,-.015,.151),(.107,.113,.136),skin)
    blob('Jaw',(0,-.053,.099),(.085,.074,.071),skin)
    blob('Hair',(0,.022,.208),(.117,.114,.11),'302525')
    blob('Nose',(0,-.121,.134),(.023,.027,.025),skin)
    for side,s in [('L',1),('R',-1)]:
        blob('Ear '+side,(s*.105,0,.143),(.018,.019,.034),skin)
        blob('Lens '+side,(s*.047,-.116,.16),(.049,.018,.030),'172d39')
        blob('Spec '+side,(s*.098,-.052,.163),(.010,.068,.009),'233343')
    blob('Bridge',(0,-.126,.164),(.022,.009,.010),'152d37')
    blob('Cap',(0,0,.227),(.124,.138,.085),cap)
    blob('Visor',(0,-.131,.219),(.114,.098,.013),cap)
    blob('Cap inset',(0,-.132,.249),(.026,.007,.013),accent)
    blob('Button',(0,0,.311),(.014,.014,.009),cap)

class Golfer:
    def __init__(self,plan,role):
        self.p=Props('01 • Player' if role=='player' else '02 • Neighbor')
        self.base=V((0,0,0) if role=='player' else plan['bay'])
        self.events=plan[role];self.k=plan[role+'Scale'];self.m=plan['hand']
        self.kit=KIT[(plan['wardrobe']+(2 if role=='neighbor' else 0))%len(KIT)]
        self.ball=plan['ball'] if role=='player' else 'ffffed'
        self.phase=(0 if role=='player' else 3.13)+plan['seed']%6
    def swing(self,t):
        # Wrist progression, unwrapped shaft angle in a tilted plane, shoulders, body rise.
        z=V((0,-.555,.87,0,0,0))
        for e in self.events:
            b,u,h,f=e['takeaway'],e['top'],e['plane'],e['finish']
            back=e['amplitude'];end=f+e['hold']
            if b<=t<=end+18:
                knots=[(b,z),(b+.43*(u-b),(-.425,-.48,1.12,-1.22,-.68,0)),
                  (u,(-.475,-.124,1.78,-4.42,-1.2,.026)),
                  (u+.6*(h-u),(-.395,-.454,1.17,-2.32,-.48,.002)),
                  (h,z),(h+.16*(f-h),(.465,-.44,1.15,1.87,.75,.024)),
                  (h+.52*(f-h),(.534,-.135,1.62,3.40,1.27,.083)),
                  (f,(.324,.015,1.725,4.89,1.56,.102))]
                state=curve(knots,min(f,t))
                if t> end:
                    # Return through a bent, upright carry rather than through the tee.
                    state=curve([(end,knots[-1][1]),(end+8,(.34,-.31,1.37,2.6,.73,.058)),
                                 (end+14,(.2,-.58,1.02,.62,.15,.02)),(end+18,z)],t)
                v=z+(state-z)*back
                v[2]+=e['lift']*math.exp(-((t-h)/5.8)**2)
                v[4]+=.29*math.exp(-((t-h)/4)**2)
                return v,0 if t==h else sat(abs(t-h)/3)
        # Non-stationary address and club waggle.
        a=.5+.5*sin(.159*t+self.phase)
        return z+V((.014*sin(.2*t),.0,.011*a,-.085*a,.028*sin(.1*t),.003*a)),1
    def motion(self,t):
        k=self.k
        (x,y,z,theta,turn,rise),away=self.swing(t)
        # Equal-scale variations above the feet. Club length is fixed per golfer.
        grip=V((x*k,y*k,z*k));rest=V((0,-.555*k,.87*k))
        head0=BALL+V((-.063,0,0))
        length=(head0-rest).length
        zero=math.asin(-.063/length);d=theta+zero-.05*away
        yz=V((0,head0.y-rest.y,head0.z-rest.z)).normalized()
        direction=X*sin(d)+yz*cos(d)
        club=grip+direction*length
        return grip,club,direction,d,turn,rise
    def resolve_contacts(self):
        # The collision model uses the forward face at the prescribed plane
        # crossing. A ball is only launched if the leading face touches it.
        ready=0
        for e in self.events:
            t=e['plane']
            grip,center,direction,d,*_=self.motion(t)
            normal=Q(Y,-d)@X
            face=center+.042*normal
            clearance=(face-BALL).length-.02135
            e['gap_m']=round(clearance,6)
            hit=clearance<.0005 and t>=ready
            e['impact']=t if hit else None
            assert hit==(e['kind']=='strike'), ('invalid contact plan',e)
            if hit:
                h=.01
                v=(self.motion(t+h)[1]-self.motion(t-h)[1])*30/(2*h)
                e['club_speed']=round(v.length,3)
                e['speed']=min(74,max(14,v.length*(1.12+.36*(e['speed']-37)/29)))
                ready=t+30*(e['feed_at']+e['feed_duration'])
    def projectile(self,t):
        """Piecewise free flight with quadratic speed attenuation in XY, gravity in Z.
        The practice dispenser introduces a separate ball after a variable delay."""
        last=next((e for e in self.events[::-1] if e['impact'] is not None and e['impact']<=t),None)
        if last is None:return BALL.copy(),'on_tee'
        dt=(t-last['impact'])/30
        if dt==0:return BALL.copy(),'contact'
        if dt<last['feed_at']:
            v,a,b=last['speed'],last['launch'],last['azimuth']
            d=math.log(1+.009*v*cos(a)*dt)/.009
            pos=BALL+V((d*cos(b),d*sin(b),v*sin(a)*dt-4.905*dt*dt))
            return pos,'flight' if pos.z>.022 else 'landed'
        if dt<last['feed_at']+last['feed_duration']:
            u=ease((dt-last['feed_at'])/last['feed_duration'])
            return BALL+V((-.73*(1-u),-.20*(1-u),-.029*(1-u))),'feed'
        return BALL.copy(),'on_tee'
    def pose(self,t):
        p=self.p;k=self.k;m=self.m;shirt,pants,cap,accent,skin=self.kit
        def at(v):return self.base+V((m*v[0],v[1],v[2]))
        grip,club,direction,d,turn,rise=self.motion(t)
        heel=sat(turn/1.35)
        hip=V((.10*sin(turn),.013,.886+rise*.42))*k
        top=V((.11*sin(turn),-.195+.113*heel,1.38+rise))*k
        axis=axisvec(turn)
        torso=Z.rotation_difference((at(top)-at(hip)).normalized())@Q(Z,m*turn)
        p.put('Shirt','torso',at((hip+top)*.5),(.219*k,.146*k,.278*k),shirt,torso)
        p.sphere('Seat',at(hip),(.18*k,.133*k,.124*k),pants,Q(Z,m*turn*.56))
        p.put('Belt','tube',at(hip+Z*.028),(.18*k,.14*k,.024),'362f36',Q(Z,m*turn*.56))
        neck=top+V((0,-.033,-.001))*k
        p.put('Collar','tube',at(neck),(.111*k,.094*k,.042*k),accent,Q(Z,m*turn))
        face(p,at(neck),m*(.1*turn+heel**2*1.09),.59-.51*heel,self.kit,k)
        points={}
        for side,s in [('lead',1),('trail',-1)]:
            foot=V((s*.262,-.012,.095))*k
            foot.x+=.076*heel if s<0 else 0
            rot=Q(Z,m*(s*.16+(.87*heel if s<0 else 0)))@Q(X,.44*heel if s<0 else 0)
            foot.z+=.075*heel if s<0 else 0
            p.sphere(side+' shoe',at(foot)+rot@V((0,-.047,-.023)),(.082*k,.163*k,.066*k),'f5f5ea',rot)
            p.sphere(side+' sole',at(foot)+rot@V((0,-.048,-.07)),(.085*k,.166*k,.022*k),'233c42',rot)
            hipj=hip+s*.104*k*axisvec(turn*.56)
            knee=hinge(hipj,foot,V((sin(turn)*.65,-1,0)),.419*k)
            p.limb(side+' thigh',at(hipj),at(knee),.093*k,pants,'taper')
            p.sphere(side+' knee',at(knee),.073*k,pants)
            p.limb(side+' calf',at(knee),at(foot),.074*k,pants,'taper')
            shoulder=top+s*.192*k*axis-Z*.056*k
            wrist=grip-direction*(.052*s)
            pole=V((.85*s,-.17,-1.1))
            elbow=hinge(shoulder,wrist,pole,.327*k)
            p.sphere(side+' shoulder',at(shoulder),.084*k,shirt)
            p.limb(side+' arm',at(shoulder),at(elbow),.062*k,skin,'taper')
            p.limb(side+' sleeve',at(shoulder),at(mix(shoulder,elbow,.59)),.086*k,shirt,'taper')
            p.limb(side+' trim',at(mix(shoulder,elbow,.54)),at(mix(shoulder,elbow,.62)),.067*k,accent)
            p.sphere(side+' elbow',at(elbow),.049*k,skin)
            p.limb(side+' forearm',at(elbow),at(wrist),.051*k,skin,'taper')
            p.sphere(side+' hand',at(wrist),.062*k,'fffbef' if s==1 else skin)
            for name,v in [('elbow',elbow),('wrist',wrist),('knee',knee),('ankle',foot),('shoulder',shoulder)]:
                points[side+'_'+name]=at(v)
        p.limb('Shaft',at(grip),at(club),.0105,'ccd9e0')
        p.limb('Grip',at(grip-direction*.156),at(grip+direction*.13),.019,'1e3037')
        p.limb('Ferrule',at(club-direction*.118),at(club),.014,'192d36')
        rot=Q(Y,-m*d)
        p.sphere('Driver',at(club),(.042,.072,.034),'202831',rot)
        p.sphere('Strike face',at(club)+rot@V((m*.037,0,0)),(.005,.052,.025),'c3cacf',rot)
        ball,status=self.projectile(t)
        p.sphere('Ball',at(ball) if status!='landed' else (0,0,-15),.02135,self.ball)
        points.update(club=at(club),ball=at(ball),grip=at(grip),pelvis=at(hip),neck=at(neck))
        return points,status

class Walker:
    def __init__(self,plan,right):
        self.p=Props('03 • Passing golfer');self.walks=plan['walks']
        self.right=right;self.cam=V(plan['camera']);self.kit=KIT[(plan['wardrobe']+1)%len(KIT)]
    def pose(self,t):
        p=self.p;e=min(self.walks,key=lambda w:abs(t-w['center']))
        dx=(t-e['center'])/30*e['speed']
        # Move along the aisle in front of the camera.
        point=mix(self.cam,V((0,-e['offset'],0)),e['depth'])+self.right*dx
        point.z=0
        if abs(dx)>3.5:point=V((0,0,-16))
        yaw=math.atan2(self.right.y,self.right.x)+(pi*.5 if e['speed']>0 else -pi*.5)
        rot=Q(Z,yaw);u=dx*4.8+e['phase']
        def loc(x,y,z):return point+rot@V((x,y,z))
        shirt,pants,cap,accent,skin=self.kit
        bob=.023*cos(2*u)
        p.put('Polo','torso',loc(0,-.02,1.18+bob),(.23,.165,.30),shirt,rot)
        p.sphere('Hips',loc(0,0,.91+bob),(.17,.14,.125),pants,rot)
        face(p,loc(0,-.05,1.46+bob),yaw,.13,self.kit)
        for s in (-1,1):
            key=str(s)
            hip=loc(s*.105,0,.915+bob);ankle=loc(s*.125,.3*s*sin(u),.09+.12*max(0,s*cos(u)))
            knee=hinge(hip,ankle,rot@V((0,-1,0)),.441)
            p.limb('Leg'+key,hip,knee,.105,pants,'taper');p.limb('Shin'+key,knee,ankle,.08,pants,'taper')
            p.sphere('Shoe'+key,ankle+rot@V((0,-.053,-.032)),(.085,.16,.066),'f1ecdf',rot)
            a=loc(.193*s,-.03,1.37+bob)
            b=loc(.244*s,-.20*s*sin(u),1.08+bob)
            c=loc(.24*s,-.12-.34*s*sin(u),.84+.08*abs(sin(u))+bob)
            p.limb('Arm'+key,a,b,.082,shirt,'barrel')
            p.limb('Forearm'+key,b,c,.063,skin,'taper');p.sphere('Hand'+key,c,.068,skin)
        return point

"""Blender scene geometry in meters, Z up, +X downrange for right handed players."""
import bpy, math, random
from mathutils import Vector as V, Quaternion
from math import sin,cos,pi,sqrt
from functools import lru_cache

Z=V((0,0,1))
unit=Quaternion()
@lru_cache(None)
def color(h):
    def linear(c): return c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4
    return tuple(linear(int(h[i:i+2],16)/255) for i in (0,2,4))+(1.,)
@lru_cache(None)
def geometry(shape):
    if shape=='box':
        vertices=[(x,y,z) for z in (-1,1) for y in (-1,1) for x in (-1,1)]
        faces=[(0,2,3,1),(4,5,7,6),(0,1,5,4),(3,2,6,7),(2,0,4,6),(1,3,7,5)]
    else:
        n=14
        if shape in ('orb','bush'):
            n=16 if shape=='orb' else 9
            steps=10 if shape=='orb' else 6
            rings=[(sin(i*pi/steps-pi/2),max(.012,sin(i*pi/steps))) for i in range(steps+1)]
        elif shape=='tube':rings=[(-1,1),(1,1)]
        elif shape=='taper':rings=[(-1,1),(1,.74)]
        elif shape=='pine':rings=[(-1,1),(.78,.14),(1,.012)];n=9
        elif shape=='torso':rings=[(-1,.75),(-.15,.81),(.53,1),(.78,.97),(1,.49)]
        elif shape=='barrel':rings=[(-1,.78),(-.96,.96),(-.84,1),(.84,1),(.96,.96),(1,.78)]
        else:raise ValueError(shape)
        vertices=[(r*cos(i*2*pi/n),r*sin(i*2*pi/n),z) for z,r in rings for i in range(n)]
        idx=(len(rings)-1)*n
        faces=[tuple(reversed(range(n))),tuple(range(idx,idx+n))]
        for a in range(0,idx,n):
            for j in range(n):
                l=a+j;u=a+(j+1)%n
                faces.append((l,u,u+n,l+n))
    mesh=bpy.data.meshes.new(shape)
    mesh.from_pydata(vertices,[],faces);mesh.update()
    if shape not in ('box','bush','pine'):
        for f in list(mesh.polygons)[2:]:f.use_smooth=True
    return mesh

class Props:
    def __init__(self,name):
        self.items={}
        self.collection=bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(self.collection)
    def put(self,key,shape,pos,scale,h,q=unit):
        obj=self.items.get(key)
        if obj is None:
            obj=bpy.data.objects.new(key,geometry(shape));self.collection.objects.link(obj)
            obj.rotation_mode='QUATERNION';obj.color=color(h)
            self.items[key]=obj
        obj.location=pos;obj.scale=scale;obj.rotation_quaternion=q
        return obj
    def limb(self,key,a,b,r,h,shape='tube',width=1):
        delta=b-a
        return self.put(key,shape,(a+b)/2,(r*width,r,max(.0001,delta.length*.5)),h,Z.rotation_difference(delta.normalized()))
    def sphere(self,key,pos,r,h,q=unit):
        return self.put(key,'orb',pos,(r,)*3 if isinstance(r,(float,int)) else r,h,q)

def landscaping(plan):
    p=Props('Course • Fairway & bays');r=random.Random(plan['seed']+20);hand=plan['hand']
    idx=0
    def add(shape,pt,d,c,rot=unit):
        nonlocal idx
        idx+=1;p.put('Terrain %03d'%idx,shape,pt,d,c,rot)
    add('box',(0,0,-.18),(95,95,.11),'72aa60')
    for i in range(18):
        add('box',((5+3.2*i)*hand,0,-.077),(1.6,55,.012),'84bb63' if i%2 else '76ad5c')
    add('box',(-1.8*hand,0,-.073),(3.1,40,.018),'a6b8b8')
    for i in range(-6,9):
        add('box',(-1.8*hand,i*3.2,-.053),(3.1,.015,.003),'718589')
    # Screens of trees and distant rolling terrain around two camera directions.
    for i in range(30):
        a=-.76+i*.106;rad=r.uniform(32,46)
        x=hand*rad*cos(a);y=rad*sin(a)
        add('bush',(x,y,-1),(9,8,r.uniform(3.2,6.7)),r.choice(['78a99a','68998d','7caa9b']))
    for i in range(42):
        a=-.71+i*.072;rad=r.uniform(20,30)
        x=hand*rad*cos(a);y=rad*sin(a);height=r.uniform(2.1,5.8)
        add('tube',(x,y,height*.23),(.135,.135,height*.24),'725843')
        if i%3:
            add('pine',(x,y,height*.60),(height*.23,height*.23,height*.40),r.choice(['2b6e59','3f8664','326853']))
            add('pine',(x,y,height*.78),(height*.17,height*.17,height*.32),'488c70')
        else:add('bush',(x,y,height*.68),(1.65,1.36,height*.34),r.choice(['51985c','44896d','71a95d']))
    for x,y in [(10,-3),(16,4),(9,9),(-4,16),(5,21),(23,-9)]:
        x*=hand
        add('tube',(x,y,-.047),(1.43,1.43,.02),'d5e29a')
        add('tube',(x,y,-.024),(1.31,1.31,.008),'5ca765')
        add('tube',(x,y,.94),(.024,.024,.96),'f9faf0')
        add('box',(x+.225,y,1.73),(.245,.02,.155),'ef603a',Quaternion(Z,.65))
    for n,(x,y,z) in enumerate([(0,0,0),plan['bay']]):
        add('box',(x,y-.44,-.037),(1.23,1.16,.028),'253c36')
        add('box',(x,y-.44,-.008),(1.21,1.14,.008),'318068' if n==0 else '3d8962')
        add('box',(x,y-1.06,.001),(1.18,.20,.001),'519859')
        for yy in (.57,-1.49):
            add('box',(x,y+yy,.002),(1.10,.011,.001),'a2ce92')
        for xx in (-1.09,1.09):
            for j in range(5):
                add('box',(x+xx,y+.4-j*.21,.002),(.052,.009,.001),'c8daac')
        bx=x-.88*hand;by=y-1.31
        add('taper',(bx,by,.112),(.15,.15,.11),'de803a',Quaternion((1,0,0),pi))
        add('tube',(bx,by,.212),(.157,.157,.018),'f2ae51')
        add('tube',(bx,by,.227),(.139,.139,.006),'724837')
        for j in range(12):
            a=j*2*pi/12
            add('orb',(bx+.105*cos(a),by+.105*sin(a),.24),(.023,)*3,'fdfbeb')
        for j in range(7):
            a=j*2*pi/7
            add('orb',(bx+.054*cos(a),by+.054*sin(a),.254),(.023,)*3,'fdfbeb')
        add('tube',(x,y-1.04,.016),(.008,.008,.016),'ece5c2')
        add('tube',(x,y-1.04,.030),(.017,.017,.005),'ece5c2')
    return p

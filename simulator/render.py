"""Run with Blender in background. See generate.py for orchestration."""
import sys,math,os,json,gzip,argparse
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bpy, numpy as np
from mathutils import Vector as V
from stage import color,Z
from actors import Golfer,Walker,BALL
from stage import landscaping
ap=argparse.ArgumentParser()
ap.add_argument('root',type=Path);ap.add_argument('sid');ap.add_argument('--save',action='store_true')
ap.add_argument('--sample',type=int,nargs='+');ap.add_argument('--limit',type=int)
args=ap.parse_args(sys.argv[sys.argv.index('--')+1:])
root=args.root.absolute();sid=args.sid
plan=json.loads((root/'plans'/f'{sid}.json').read_text())
for sub in ('work','truth','setup','scene'): (root/sub).mkdir(exist_ok=True,parents=True)
temp=root/'work'/sid;temp.mkdir(exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
s.render.engine='BLENDER_WORKBENCH'
s.display.render_aa='FXAA'
a=s.display.shading
a.light='STUDIO';a.studio_light='paint.sl';a.color_type='OBJECT'
a.show_shadows=True;a.show_cavity=False;a.show_specular_highlight=True
a.background_type='WORLD';a.shadow_intensity=.33
s.world=bpy.data.worlds.new('Sky');s.world.color=color(plan['sky'])[:3]
s.view_settings.view_transform='Standard';s.view_settings.exposure=.28
s.render.resolution_x=w=plan['width'];s.render.resolution_y=h=plan['height'];s.render.resolution_percentage=100
s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB'
s.render.image_settings.compression=21;s.render.fps=plan['fps']
s.frame_start=1;s.frame_end=n=args.limit or plan['frames']
cam=bpy.data.objects.new('Training camera',bpy.data.cameras.new('Training camera'));s.collection.objects.link(cam)
cam.location=origin=V(plan['camera']);forward=(V(plan['focus'])-origin).normalized()
cam.rotation_euler=forward.to_track_quat('-Z','Y').to_euler()
cam.data.lens=plan['lens'];cam.data.sensor_width=36;cam.data.clip_end=140
s.camera=cam
right=forward.cross(Z).normalized();up=right.cross(forward)
def project(pt):
    v=pt-origin;d=v.dot(forward)
    if d<.1:return [-1.,-1.]
    sc=w*cam.data.lens/36/d
    return [round(w/2+sc*right.dot(v),3),round(h/2-sc*up.dot(v),3)]
landscaping(plan)
players=[Golfer(plan,'player'),Golfer(plan,'neighbor')];walker=Walker(plan,right)
def set_frame(t):
    data=[p.pose(t) for p in players];foot=walker.pose(t)
    return data,foot
if args.sample:
    for t in args.sample:
        set_frame(t);s.render.filepath=str(temp/('shot%04d.png'%t));bpy.ops.render.render(write_still=True)
    sys.exit(0)

# Accumulate transforms and then bake through vectorized F-curve creation.
for player in players:player.resolve_contacts()
set_frame(0)
objects=[o for p in players+[walker] for o in p.p.items.values()]
transforms=np.empty((len(objects),n,10),np.float32)
pointrows=[]
for t in range(n):
    data,foot=set_frame(t)
    row={'frame':t,'walker_root':[round(d,4) for d in foot]}
    for role,(joints,status) in zip(('player','neighbor'),data):
        row[role]={'state':status,'tracks':{k:[*[round(x,5) for x in v],*project(v)] for k,v in joints.items()}}
    pointrows.append(row)
    for i,o in enumerate(objects):
        transforms[i,t]=(*o.location,*o.rotation_quaternion,*o.scale)
for i,obj in enumerate(objects):
    mat=transforms[i];quats=mat[:,3:7]
    signs=np.ones(n,dtype=np.float32)
    signs[1:]=np.where(np.sum(quats[:-1]*quats[1:],axis=1)<0,-1,1)
    quats*=np.cumprod(signs)[:,None]
    action=bpy.data.actions.new(obj.name)
    obj.animation_data_create().action=action
    for j in range(10):
        if np.ptp(mat[:,j])<.000001:continue
        path,idx=('location',j) if j<3 else (('rotation_quaternion',j-3) if j<7 else ('scale',j-7))
        fc=action.fcurves.new(data_path=path,index=idx)
        k=fc.keyframe_points;k.add(n)
        coords=np.column_stack([np.arange(1,n+1),mat[:,j]]).astype(np.float32)
        k.foreach_set('co',coords.ravel())
        k.foreach_set('interpolation',np.full(n,1,dtype=np.int32))
        fc.update()
s.frame_set(1)
# Test the actual mesh intersection on a ray to the tee, wrist and chest.
walkset={o.name for o in walker.p.items.values()}
for t,row in enumerate(pointrows):
    masks=[]
    if any(abs(t-e['center'])*abs(e['speed'])<48 for e in plan['walks']):
        s.frame_set(t+1);dg=bpy.context.evaluated_depsgraph_get()
        for key,pt in [('tee',BALL),('grip',V(row['player']['tracks']['grip'][:3])),
                       ('chest',V(row['player']['tracks']['neck'][:3])-Z*.17)]:
            delta=pt-origin
            hit=s.ray_cast(dg,origin,delta.normalized(),distance=delta.length)
            if hit[0] and hit[4].name in walkset:masks.append(key)
    row['walker_occludes']=masks
for role in ('player','neighbor'):
    for e in plan[role]:
        t=e['plane']
        if t>=n:continue
        e['walker_occludes_player']=pointrows[t]['walker_occludes']
        e['peak_occlusion_7f']=max(len(row['walker_occludes']) for row in pointrows[max(0,t-3):t+4])
        e['times_s']={k:round(e[k]/plan['fps'],6) if e[k]!=None else None
                      for k in ('address','takeaway','top','plane','impact','finish')}
        s.timeline_markers.new('%s %s'%(role,e['kind']),frame=t+1)
        if role=='player':
            for tag in ('takeaway','top','finish'):s.timeline_markers.new(tag,frame=e[tag]+1)
with gzip.open(root/'truth'/f'{sid}.jsonl.gz','wt') as f:
    for row in pointrows:f.write(json.dumps(row,separators=(',',':'))+'\n')
plan['tee_px']=project(BALL)
(root/'truth'/f'{sid}.json').write_text(json.dumps(plan,indent=2)+'\n')
setup=dict(tee_tap_px=[round(x+y) for x,y in zip(plan['tee_px'],plan['tap_noise'])],view=plan['view'],
           hand='right' if plan['hand']==1 else 'left')
(root/'setup'/f'{sid}.json').write_text(json.dumps(setup)+'\n')
s.frame_set(1)
if args.save:
    s.render.filepath='//frames/'
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            area.spaces.active.region_3d.view_perspective='CAMERA'
            area.spaces.active.overlay.show_overlays=False
            area.spaces.active.shading.type='SOLID'
            area.spaces.active.shading.color_type='OBJECT'
            area.spaces.active.shading.studio_light='paint.sl'
    bpy.ops.wm.save_as_mainfile(filepath=str(root/'scene'/(sid+'.blend')),compress=True)
s.render.filepath=str(temp/'f')
bpy.ops.render.render(animation=True)

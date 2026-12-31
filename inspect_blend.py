import bpy,gzip,json
from pathlib import Path
from mathutils import Vector
s=bpy.context.scene
file=Path(bpy.data.filepath)
rows=[json.loads(line) for line in gzip.open(file.parent.parent/'truth'/(file.stem+'.jsonl.gz'),'rt')]
bad=[]
for t in range(0,len(rows),13):
    s.frame_set(t+1)
    for ob,key in [('Driver','club'),('Ball','ball')]:
        xyz=Vector(rows[t]['player']['tracks'][key][:3])
        if key=='ball' and rows[t]['player']['state']=='landed':continue
        if (bpy.data.objects[ob].location-xyz).length>1e-4:bad.append((t,ob))
print('REOPEN',len(s.objects),s.frame_end,len(bpy.data.actions),len(s.timeline_markers),'mismatches',len(bad))
assert not bad

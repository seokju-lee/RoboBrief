"""Bounded data-only scene specification for the trusted Blender worker."""
import math
KINDS=('box','sphere','cylinder','cone','torus','arrow','robotarm','platform','path')
COLORS=('white','cyan','blue','gold','red','green','muted','dark')
V={'type':'array','items':{'type':'number'}}
KEY={'type':'object','properties':{'t':{'type':'number'},'position':V,'rotation':V,'joints':V},'required':['t','position']}
OBJ={'type':'object','properties':{'kind':{'type':'string','enum':list(KINDS)},'color':{'type':'string','enum':list(COLORS)},'position':V,'size':V,'rotation':V,'points':{'type':'array','items':V},'joints':V,'motion':{'type':'array','items':KEY}},'required':['kind','color','position','size']}
SCHEMA_3D={'type':'object','properties':{'objects':{'type':'array','items':OBJ},'camera':{'type':'object','properties':{'azimuth':{'type':'number'},'elevation':{'type':'number'},'orbit':{'type':'number'}}}},'required':['objects']}
PROMPT_3D='''For mechanism/task cuts provide scene3d: actual three-dimensional explanatory geometry, not projected polygons. Use 2–18 objects (box, sphere, cylinder, cone, torus, arrow, robotarm, platform, path), color white/cyan/blue/gold/red/green/muted/dark, position [x,y,z] in [-3,3] (z up; ground z=0), size [x,y,z] full dimensions 0.04–3, optional Euler rotation in degrees. Arrow points along local +Z; path uses absolute 3D points (2–24); robotarm is a generic illustrative 3-joint articulated arm, size is overall scale (use uniform size), joints [base yaw, shoulder pitch, elbow pitch] in degrees, not measured motion. Motion keyframes specify absolute position, optional rotation and joints, t 0..1. Camera azimuth -180..180, elevation 12..65, orbit -35..35 degrees. Keep objects within a compact stage, with a meaningful physical or conceptual transformation; maintain object consistency across cuts. Use existing spatial for dense network/embedding and jointchain geometry, rather than inventing experimental data. Do not add arbitrary code or asset paths. Use scene3d only where it explains the actual paper; do not depict a generic arm for unrelated tasks. This is an illustrative 3D visualization, not a physics simulation or exact robot model.'''
def num(x,a,b):
    if type(x) not in (int,float) or not math.isfinite(x) or not a<=x<=b:raise ValueError('invalid 3D number')
    return float(x)
def vec(x,a,b):
    if not isinstance(x,list) or len(x)!=3:raise ValueError('expected three coordinates')
    return [num(v,a,b) for v in x]
def validate_scene(raw):
    if not isinstance(raw,dict):raise ValueError('invalid 3D scene')
    objs=raw.get('objects')
    if not isinstance(objs,list) or not 2<=len(objs)<=18:raise ValueError('invalid object count')
    clean=[]
    for o in objs:
        if not isinstance(o,dict) or o.get('kind') not in KINDS or o.get('color') not in COLORS:raise ValueError('invalid object')
        p=vec(o.get('position'),-3,3);s=vec(o.get('size'),.04,3);r=vec(o.get('rotation',[0,0,0]),-180,180);j=vec(o.get('joints',[0,-20,45]),-150,150)
        points=o.get('points',[])
        if o['kind']=='path':
            if not isinstance(points,list) or not 2<=len(points)<=24:raise ValueError('invalid path')
            points=[vec(v,-3,3) for v in points]
        else:points=[]
        m=o.get('motion',[])
        if not isinstance(m,list) or len(m)>8:raise ValueError('invalid motion')
        keys=[]
        for k in m:
            if not isinstance(k,dict):raise ValueError('invalid key')
            keys.append(dict(t=num(k.get('t'),0,1),position=vec(k.get('position'),-3,3),rotation=vec(k.get('rotation',r),-180,180),joints=vec(k.get('joints',j),-150,150)))
        keys.sort(key=lambda k:k['t'])
        if len({k['t'] for k in keys})!=len(keys):raise ValueError('duplicate time')
        clean.append(dict(kind=o['kind'],color=o['color'],position=p,size=s,rotation=r,joints=j,points=points,motion=keys))
    c=raw.get('camera',{})
    if not isinstance(c,dict):raise ValueError('invalid camera')
    return dict(objects=clean,camera=dict(azimuth=num(c.get('azimuth',-55),-180,180),elevation=num(c.get('elevation',28),12,65),orbit=num(c.get('orbit',12),-35,35)))

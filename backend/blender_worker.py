"""Trusted Blender 4.x headless worker. Input is validated geometry, never executable AI code."""
import bpy, math, json, sys
from mathutils import Vector
from pathlib import Path

PAL={'white':(.73,.79,.86),'cyan':(.025,.64,.82),'blue':(.10,.29,.86),'gold':(.95,.48,.055),'red':(.82,.075,.11),'green':(.08,.62,.31),'muted':(.22,.30,.39),'dark':(.045,.055,.075)}
MATS={}
def mat(name,metal=.25):
    key=(name,metal)
    if key in MATS:return MATS[key]
    m=bpy.data.materials.new(name);m.use_nodes=True
    n=m.node_tree.nodes.get('Principled BSDF');n.inputs['Base Color'].default_value=(*PAL[name],1);n.inputs['Metallic'].default_value=metal;n.inputs['Roughness'].default_value=.30 if metal else .44
    MATS[key]=m;return m

def finish(o,color,bevel=0,smooth=False):
    o.data.materials.append(mat(color))
    if bevel:
        b=o.modifiers.new('Machined edges','BEVEL');b.width=bevel;b.segments=3
        o.modifiers.new('Normals','WEIGHTED_NORMAL')
    if smooth:
        for p in o.data.polygons:p.use_smooth=True
    return o

def mesh(kind,loc,size,color):
    if kind in ('box','platform'):
        bpy.ops.mesh.primitive_cube_add(size=1,location=loc);o=bpy.context.object;o.dimensions=size;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);return finish(o,color,min(size)*.09)
    if kind=='sphere':bpy.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=12,radius=.5,location=loc)
    elif kind=='cylinder':bpy.ops.mesh.primitive_cylinder_add(vertices=32,radius=.5,depth=1,location=loc)
    elif kind=='cone':bpy.ops.mesh.primitive_cone_add(vertices=32,radius1=.5,depth=1,location=loc)
    elif kind=='torus':bpy.ops.mesh.primitive_torus_add(major_segments=32,minor_segments=12,major_radius=.37,minor_radius=.13,location=loc)
    else:raise ValueError(kind)
    o=bpy.context.object;o.scale=size;return finish(o,color,smooth=True)

def empty(loc=(0,0,0),parent=None):
    o=bpy.data.objects.new('Pivot',None);bpy.context.collection.objects.link(o);o.parent=parent;o.location=loc;return o

def part(parent,kind,loc,size,color):
    o=mesh(kind,(0,0,0),size,color);o.parent=parent;o.location=loc;return o

def arm(root,color):
    # A generic serial chain, with real parent-child joint rotations and rigid links.
    part(root,'cylinder',(0,0,.10),(.72,.72,.20),'dark')
    yaw=empty((0,0,.20),root);part(yaw,'cylinder',(0,0,.13),(.46,.46,.26),color)
    sh=empty((0,0,.28),yaw);part(sh,'sphere',(0,0,0),(.37,.37,.37),'muted');part(sh,'box',(0,0,.38),(.25,.28,.76),color)
    el=empty((0,0,.76),sh);part(el,'sphere',(0,0,0),(.31,.31,.31),'muted');part(el,'box',(0,0,.34),(.21,.24,.68),color)
    wrist=empty((0,0,.68),el);part(wrist,'cylinder',(0,0,.08),(.25,.25,.16),'dark');part(wrist,'box',(0,0,.19),(.33,.20,.12),color)
    for x in (-.13,.13):part(wrist,'box',(x,0,.32),(.06,.13,.22),'muted')
    return yaw,sh,el

def path_mesh(points,color,r=.025):
    c=bpy.data.curves.new('Trajectory','CURVE');c.dimensions='3D';c.bevel_depth=r;c.bevel_resolution=2
    s=c.splines.new('POLY');s.points.add(len(points)-1)
    for p,v in zip(s.points,points):p.co=(*v,1)
    o=bpy.data.objects.new('Trajectory',c);bpy.context.collection.objects.link(o);c.materials.append(mat(color));return o

def set_pose(root,rig,k,f):
    root.location=k['position'];root.rotation_euler=[math.radians(x) for x in k['rotation']]
    root.keyframe_insert('location',frame=f);root.keyframe_insert('rotation_euler',frame=f)
    if rig:
        for joint,axis,value in zip(rig,[2,1,1],k['joints']):
            joint.rotation_euler[axis]=math.radians(value);joint.keyframe_insert('rotation_euler',frame=f)

def add_objects(plan,n):
    for spec in plan['objects']:
        root=empty();rig=None;kind=spec['kind'];s=spec['size'];color=spec['color']
        if kind=='robotarm':root.scale=(s[0],)*3;rig=arm(root,color)
        elif kind=='arrow':
            part(root,'cylinder',(0,0,s[2]*.36),(s[0]*.40,s[1]*.40,s[2]*.72),color)
            part(root,'cone',(0,0,s[2]*.86),(s[0],s[1],s[2]*.28),color)
        elif kind=='path':
            o=path_mesh(spec['points'],color);o.parent=root
        else:part(root,kind,(0,0,0),s,color)
        keys=spec['motion'] or [dict(t=0,position=spec['position'],rotation=spec['rotation'],joints=spec['joints'])]
        if keys[0]['t']>0:keys=[dict(t=0,position=spec['position'],rotation=spec['rotation'],joints=spec['joints'])]+keys
        for k in keys:set_pose(root,rig,k,1+round(k['t']*(n-1)))

def spatial_objects(sp,n):
    colors=['white','cyan','gold','red'];joint=sp['kind']=='jointchain'
    # Existing spatial data uses y-up, z-depth. Convert to Blender z-up.
    def xyz(p):return Vector((p[0]*1.7,p[2]*1.25,p[1]*1.35+1.5))
    a=[xyz(p) for p in sp['points']];b=[xyz(p) for p in sp['target']]
    for i,(v,w) in enumerate(zip(a,b)):
        d=.20 if joint else .11 if sp['kind']=='network' else .14
        o=mesh('sphere',v,(d,d,d),colors[sp['groups'][i]]);o.keyframe_insert('location',frame=1);o.location=w;o.keyframe_insert('location',frame=n)
    for i,j in sp['links']:
        o=mesh('cylinder',(0,0,0),(.11 if joint else .025,.11 if joint else .025,1),'muted')
        for f,p,q in [(1,a[i],a[j]),(n,b[i],b[j])]:
            d=q-p;o.location=(p+q)/2;o.scale.z=max(.001,d.length);o.rotation_mode='QUATERNION';o.rotation_quaternion=d.to_track_quat('Z','Y') if d.length>.0001 else (1,0,0,0)
            for k in ('location','scale','rotation_quaternion'):o.keyframe_insert(k,frame=f)

def light(name,pos,power,color,size):
    d=bpy.data.lights.new(name,'AREA');d.energy=power;d.color=color;d.shape='DISK';d.size=size;o=bpy.data.objects.new(name,d);bpy.context.collection.objects.link(o);o.location=pos;o.rotation_euler=(Vector((0,0,1))-o.location).to_track_quat('-Z','Y').to_euler()

def main():
    specfile,out=sys.argv[sys.argv.index('--')+1:];data=json.loads(Path(specfile).read_text());n=data['frames'];fps=data['fps']
    bpy.ops.wm.read_factory_settings(use_empty=True);sc=bpy.context.scene;sc.render.engine='CYCLES';sc.cycles.device='CPU';sc.cycles.samples=data['samples'];sc.cycles.use_denoising=True;sc.cycles.max_bounces=4;sc.render.threads_mode='FIXED';sc.render.threads=data['threads'];sc.render.use_persistent_data=True
    sc.world=bpy.data.worlds.new('Studio');sc.world.use_nodes=True;sc.world.node_tree.nodes['Background'].inputs[0].default_value=(.045,.055,.075,1);sc.world.node_tree.nodes['Background'].inputs[1].default_value=.32
    mesh('platform',(0,0,-.12),(14,14,.20),'dark')
    light('Soft key',(2,-4,6),850,(.85,.92,1),4);light('Warm fill',(-4,-1,3),480,(1,.79,.62),3);light('Rim',(1,5,5),1050,(.37,.70,1),3)
    plan=data.get('scene3d');sp=data.get('spatial')
    if plan:add_objects(plan,n)
    elif sp:spatial_objects(sp,n)
    else:raise ValueError('No 3D geometry')
    c=(plan or {}).get('camera',{'azimuth':-55,'elevation':25,'orbit':15});camd=bpy.data.cameras.new('Camera');cam=bpy.data.objects.new('Camera',camd);bpy.context.collection.objects.link(cam);sc.camera=cam;camd.type='ORTHO';camd.ortho_scale=7.4 if plan else 5.0
    target=Vector((0,0,1.1 if plan else 1.5));el=math.radians(c['elevation']);
    for f,az in [(1,c['azimuth']),(n,c['azimuth']+c['orbit'])]:
        az=math.radians(az);cam.location=target+Vector((9*math.cos(el)*math.cos(az),9*math.cos(el)*math.sin(az),9*math.sin(el)));cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();cam.keyframe_insert('location',frame=f);cam.keyframe_insert('rotation_euler',frame=f)
    sc.render.resolution_x=data['width'];sc.render.resolution_y=data['height'];sc.render.resolution_percentage=100;sc.render.fps=fps;sc.frame_start=1;sc.frame_end=n;sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_mode='RGB';sc.render.filepath=str(Path(out)/'frame_');sc.view_settings.view_transform='AgX';bpy.ops.render.render(animation=True)
if __name__=='__main__':main()

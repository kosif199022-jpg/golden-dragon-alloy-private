"""Original stylized dragon duel benchmark; launched only by workforce director."""
import bpy
import json
import math
import random
import sys
from pathlib import Path
from mathutils import Vector

src, dest, quality=sys.argv[sys.argv.index("--")+1:]
data=json.loads(Path(src).read_text(encoding="utf-8"))
dest=Path(dest)
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
scene=bpy.context.scene
scene.render.engine="BLENDER_EEVEE"
scene.render.resolution_x=360 if quality=="preview" else 640
scene.render.resolution_y=202 if quality=="preview" else 360
scene.render.resolution_percentage=100
fps=12 if quality=="preview" else 24
scene.render.fps=fps
scene.frame_start=1
scene.frame_end=5*fps
scene.render.image_settings.file_format="PNG"
scene.render.filepath=str(dest/"frame")
scene.world.color=(.12,.12,.12)
scene.view_settings.view_transform="AgX"

def mat(name,c,metal=0,rough=.5,emit=0):
    m=bpy.data.materials.new(name);m.diffuse_color=(*c,1);m.use_nodes=True
    bs=m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value=(*c,1)
    bs.inputs["Metallic"].default_value=metal
    bs.inputs["Roughness"].default_value=rough
    if emit:
        bs.inputs["Emission Color"].default_value=(*c,1)
        bs.inputs["Emission Strength"].default_value=emit
    return m
jade=mat("dragon jade",(.045,.22,.16),.18,.36)
dark=mat("dragon shadows",(.018,.065,.055),.1)
gold=mat("horn and armor trim",(.7,.34,.07),.65,.3)
wing=mat("wing membrane",(.32,.075,.08),.05,.65)
belly=mat("belly",(.24,.38,.18))
eye=mat("amber eyes",(.95,.38,.025),.1,.25,1.4)
pupil=mat("pupils",(.008,.009,.012))
iron=mat("steel",(.18,.24,.31),.82,.22)
blade=mat("polished blade",(.55,.77,.88),.85,.18)
cloth=mat("crimson cloak",(.34,.018,.045))
skin=mat("skin",(.56,.27,.14))
rock=mat("basalt",(.075,.095,.13),0,.9)
ground=mat("floor",(.12,.15,.17),0,.88)
fire=mat("flame orange",(1,.13,.006),0,.4,5)
core=mat("flame heart",(1,.65,.08),0,.3,8)
mist=mat("background mountains",(.035,.06,.11))
rng=random.Random(17)
physics=data.get("physics")
if physics:
    # Procedural micro-surface detail, no textures downloaded.
    for material,scale,strength,distance in [(jade,34,.27,.035),(rock,12,.38,.10),(ground,20,.34,.06),(iron,65,.12,.012),(cloth,45,.20,.018)]:
        nodes=material.node_tree.nodes
        links=material.node_tree.links
        texture=nodes.new("ShaderNodeTexNoise")
        texture.inputs["Scale"].default_value=scale
        texture.inputs["Detail"].default_value=3
        bump=nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value=strength
        bump.inputs["Distance"].default_value=distance
        links.new(texture.outputs["Fac"],bump.inputs["Height"])
        links.new(bump.outputs["Normal"],nodes.get("Principled BSDF").inputs["Normal"])


def apply(obj,m,parent=None):
    obj.data.materials.append(m)
    if parent:obj.parent=parent
    for f in getattr(obj.data,"polygons",[]): f.use_smooth=True
    return obj

def ball(name,p,s,m,parent=None):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20,ring_count=12,location=p)
    o=bpy.context.object;o.name=name;o.scale=s
    return apply(o,m,parent)

def empty(name,p,parent=None):
    o=bpy.data.objects.new(name,None);scene.collection.objects.link(o);o.location=p
    if parent:o.parent=parent
    return o

def tube(name,pts,r,m,parent=None):
    c=bpy.data.curves.new(name,"CURVE");c.dimensions="3D";c.resolution_u=12;c.bevel_depth=r;c.bevel_resolution=3
    spl=c.splines.new("BEZIER");spl.bezier_points.add(len(pts)-1)
    for b,p in zip(spl.bezier_points,pts):
        b.co=p;b.handle_left_type="AUTO";b.handle_right_type="AUTO"
    o=bpy.data.objects.new(name,c);scene.collection.objects.link(o);return apply(o,m,parent)

def mesh(name,verts,faces,m,parent=None):
    me=bpy.data.meshes.new(name);me.from_pydata(verts,[],faces);me.update()
    o=bpy.data.objects.new(name,me);scene.collection.objects.link(o);return apply(o,m,parent)

def cone(name,a,b,r,m,parent=None):
    a,b=Vector(a),Vector(b);v=b-a
    bpy.ops.mesh.primitive_cone_add(vertices=16,radius1=r,radius2=0,depth=v.length,location=(a+b)*.5)
    o=bpy.context.object;o.name=name;o.rotation_euler=v.to_track_quat("Z","Y").to_euler()
    return apply(o,m,parent)

def limb(name,r,m,parent):
    o=ball(name,(0,0,0),(r,r,1),m,parent)
    return o
def pose_limb(o,a,b,r):
    a,b=Vector(a),Vector(b);v=b-a;o.location=(a+b)*.5
    o.rotation_euler=v.to_track_quat("Z","Y").to_euler();o.scale=(r,r,v.length*.60)
def key(o,f,props=("location","rotation_euler","scale")):
    for p in props:o.keyframe_insert(data_path=p,frame=f)
def smooth(x):
    x=max(0,min(1,x));return x*x*(3-2*x)

# Landscaped stage: layered silhouettes, boulders and ruined columns.
bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.06));apply(bpy.context.object,ground)
for i in range(22):
    x=rng.uniform(-17,17);y=rng.uniform(5,14)
    ball("distant crag",(x,y,-.4),(rng.uniform(1,3),rng.uniform(.8,2.8),rng.uniform(1.3,4.8)),mist)
for i in range(36):
    x=rng.uniform(-8,8);y=rng.uniform(-3,4)
    if abs(x)<3 and abs(y)<1.3:continue
    b=ball("basalt fragment",(x,y,.12),(rng.uniform(.16,.6),rng.uniform(.18,.55),rng.uniform(.13,.65)),rock)
    b.rotation_euler=(rng.random(),rng.random(),rng.random()*6)
for x,y in [(-5,3),(5,3),(7,2)]:
    for k in range(4):
        bpy.ops.mesh.primitive_cylinder_add(vertices=10,radius=.33,depth=.56,location=(x,y,.28+k*.56))
        apply(bpy.context.object,rock)

dragon=empty("dragon",(1.4,0,0))
ball("ribcage",(.4,0,1.55),(1.25,.62,.76),jade,dragon)
ball("breast",(-.43,0,1.38),(.65,.52,.62),belly,dragon)
tube("tail",[(1.1,0,1.4),(2.1,.12,1.05),(3.0,.4,.65),(3.8,1.1,.95),(4.2,1.5,1.65)],.22,jade,dragon)
cone("tail tip",(3.95,1.37,1.2),(4.45,1.65,2.1),.22,gold,dragon)
for x,z in [(-.35,2.16),(.1,2.30),(.6,2.25),(1.05,2.05),(1.65,1.68),(2.15,1.25)]:
    cone("dorsal spike",(x,0,z),(x+.18,0,z+.42),.14,gold,dragon)
for y in [-.43,.43]:
    tube("foreleg",[(-.55,y,1.6),(-.8,y, .72),(-.95,y,.17)],.17,jade,dragon)
    ball("forepaw",(-.99,y,.14),(.3,.19,.13),dark,dragon)
    tube("hindleg",[(.95,y,1.5),(1.3,y,.7),(1.1,y,.16)],.24,jade,dragon)
    ball("hindpaw",(1.1,y,.13),(.32,.22,.14),dark,dragon)
    for j in range(3):
        cone("claw",(-1.15,y+(j-1)*.08,.13),(-1.34,y+(j-1)*.08,.03),.045,gold,dragon)
neck=empty("neck pivot",(-.55,0,1.65),dragon)
tube("curved neck",[(0,0,0),(-.28,0,.55),(-.65,0,1.05),(-1.1,0,1.10)],.36,jade,neck)
head=empty("head",(-1.05,0,1.08),neck)
ball("skull",(0,0,0),(.56,.39,.43),jade,head)
ball("snout",(-.48,0,-.14),(.5,.29,.24),jade,head)
jaw=empty("jaw hinge",(-.05,0,-.24),head)
ball("lower jaw",(-.39,0,-.08),(.52,.25,.12),belly,jaw)
for y in (-.24,.24):
    ball("eye",(-.26,y,.13),(.12,.12,.12),eye,head)
    ball("pupil",(-.3,y*1.27,.13),(.043,.04,.085),pupil,head)
    cone("horn",(.18,y,.26),(.55,y*1.6,.77),.14,gold,head)
    cone("fang",(-.57,y,-.22),(-.62,y,-.41),.06,gold,head)
    ball("nostril",(-.79,y*.7,-.07),(.07,.07,.05),dark,head)
# Ruby's actual radial coordinates determine the placement of flank scales.
for row in range(3):
    for j,p in enumerate(data["ruby"][:-1]):
        x=(p[0]-.5)*2.2+.3;y=-.59+row*.012;z=1.24+row*.3+(p[1]-.5)*.38
        ball("native Ruby scale",(x,y,z),(.11,.035,.073),belly if j%2 else dark,dragon)
wings=[]
for sign in (-1,1):
    w=empty("wing pivot",(.45,sign*.35,2.0),dragon);wings.append((w,sign))
    pts=[(0,0,0),(-.1,sign*.75,.85),(.42,sign*2.1,1.12),(1.4,sign*1.85,.45),(1.65,sign*.8,-.05),(.45,sign*.45,-.12)]
    mesh("wing skin",pts,[(0,1,2),(0,2,3),(0,3,4),(0,4,5)],wing,w)
    for i in (2,3,4,5):tube("wing spar",[pts[0],pts[i]],.06,jade,w)
    cone("wing claw",pts[2],(.23,sign*2.27,1.33),.09,gold,w)

man=empty("warrior",(-3.0,0,0))
ball("armored chest",(0,0,1.35),(.27,.19,.39),iron,man)
ball("waist",(0,0,1.03),(.22,.15,.15),cloth,man)
ball("face",(.02,0,1.83),(.17,.15,.21),skin,man)
ball("helmet",(.00,0,1.94),(.21,.19,.16),iron,man)
cone("helmet crest",(-.06,0,2.04),(-.26,0,2.28),.08,gold,man)
for y in [-.12,.12]:ball("eye",(.10,y,1.85),(.035,.028,.026),pupil,man)
cloak=mesh("cloak",[(-.12,-.18,1.62),(-.12,.18,1.62),(-.55,.37,.43),(-.55,-.37,.43)],[(0,1,2,3)],cloth,man)
arms=[limb("arm",.10,iron,man) for _ in range(4)]
legs=[limb("leg",.115,iron,man) for _ in range(4)]
boots=[ball("boot",(0,0,0),(.20,.13,.09),dark,man) for _ in range(2)]
sword=empty("sword",(0,0,0),man)
ball("sword pommel",(0,0,-.14),(.065,.065,.07),gold,sword)
tube("grip",[(0,0,-.12),(0,0,.09)],.042,dark,sword)
tube("guard",[(-.17,0,.10),(.17,0,.10)],.036,gold,sword)
mesh("blade",[(0,-.022,.1),(-.068,0,.17),(0,.022,.1),(.068,0,.17),(0,0,1.0)],[(0,1,4),(1,2,4),(2,3,4),(3,0,4)],blade,sword)
shield=empty("shield",(0,0,0),man)
ball("shield body",(0,0,0),(.26,.055,.32),iron,shield)
# JS native pattern as shield rim.
tube("JS shield engraving",[((p[0]-.5)*.52,-.063,(p[1]-.5)*.63) for p in data["javascript"]],.012,gold,shield)
# Nadesiko path shapes the spectral fire spiral and is reused per particle.
sparks=[ball("fire ember",(0,0,0),(.07,.07,.07),core if i%3==0 else fire) for i in range(48)]
flames=[ball("fire tongue",(0,0,0),(.23,.13,.13),fire) for _ in range(9)]

def light(name,p,energy,col,size):
    l=bpy.data.lights.new(name,"AREA");l.energy=energy;l.color=col;l.shape="DISK";l.size=size
    o=bpy.data.objects.new(name,l);scene.collection.objects.link(o);o.location=p
    o.rotation_euler=(Vector((0,0,1))-o.location).to_track_quat("-Z","Y").to_euler()
    return o
light("warm key",(-4,-4,7),1800,(1,.56,.32),6)
light("blue rim",(3,4,6),2400,(.28,.54,1),5)
light("soft fill",(0,-6,4),800,(.5,.65,1),5)
fl=bpy.data.lights.new("fire bounce","POINT");fl.color=(1,.25,.025);fl.energy=0
fo=bpy.data.objects.new("fire bounce",fl);scene.collection.objects.link(fo);fo.location=(-1,-.8,1.8)
cam=bpy.data.cameras.new("camera");co=bpy.data.objects.new("camera",cam);scene.collection.objects.link(co);scene.camera=co;cam.lens=41
for f in range(1,scene.frame_end+1):
    t=(f-1)/fps
    dynamics=physics["frames"][(f-1)*24//fps] if physics else None
    attack=smooth((t-1.4)/1.15);strike=smooth((t-2.65)/.32);recover=smooth((t-3.2)/1.1)
    breath=smooth((t-.35)/.28)*(1-smooth((t-1.65)/.45))
    man.location=(-3+1.85*attack-.25*recover,0,0)
    gait=data["tonyu"][int(t*24)%24];walk=math.sin(math.pi*attack)
    man.location.z=(gait["hip"]-.5)*walk*2
    swing=gait["left"]*.28*walk
    for k,sgn in enumerate((-1,1)):
        hip=(0,sgn*.11,1.04);knee=(swing*sgn+.09,sgn*.13,.56);ankle=(swing*sgn-.02,sgn*.13,.12)
        pose_limb(legs[k*2],hip,knee,.105);pose_limb(legs[k*2+1],knee,ankle,.095)
        boots[k].location=(ankle[0]+.07,ankle[1],.10)
    # Deliberately staged sword windup -> slash -> recovery.
    angle=-1.0+2.65*smooth((t-1.95)/.55)-3.6*strike+1.15*recover
    elbow=(.12+.12*attack,-.25,1.36+.14*math.sin(angle))
    wrist=(.28+.29*attack,-.28,1.50+.42*math.cos(angle))
    pose_limb(arms[0],(0,-.21,1.55),elbow,.095);pose_limb(arms[1],elbow,wrist,.085)
    e2=(.10,.26,1.25);w2=(.30,.27,1.33)
    pose_limb(arms[2],(0,.21,1.55),e2,.095);pose_limb(arms[3],e2,w2,.085)
    sword.location=wrist;sword.rotation_euler=(0,angle,0)
    shield.location=w2
    cloak.rotation_euler=(0,dynamics["cape"] if dynamics else -.13*math.sin(t*7)*walk,0)
    dragon.location=(1.55+.45*strike-.28*recover,0,0)
    neck.rotation_euler=(0,.15*breath-.48*strike+.30*recover,0)
    jaw.rotation_euler=(0,-.55*breath,0)
    for w,sgn in wings:
        w.rotation_euler=(sgn*(.18+.22*math.sin(t*4)+.38*strike),.1*math.sin(t*2),0)
        key(w,f)
    for i,o in enumerate(sparks):
        phase=(t*1.7+i/48)%1;p=data["nadesiko"][i%32]
        strength=breath if i<36 else strike*(1-recover)
        o.location=(-.1-phase*2.6,(p[0]-.5)*.9*phase,2.4+(p[1]-.5)*1.4*phase-.55*phase)
        r=max(.0001,strength*(.035+.06*(1-phase)))
        if dynamics:
            sample=dynamics["particles"][i]
            o.location=(sample["x"],sample["y"]+(p[0]-.5)*.18,sample["z"]+(p[1]-.5)*.18)
            r=max(.0001,sample["radius"])
        o.scale=(r,r,r);key(o,f)
    for i,o in enumerate(flames):
        q=(i+1)/10
        o.location=(-.35-q*2.3,0,2.3-.48*q+.09*math.sin(t*14+i))
        r=max(.0001,breath*(.16+.18*math.sin(math.pi*q)));o.scale=(r*2.3,r,r);key(o,f)
    fl.energy=dynamics["light"] if dynamics else 1600*breath+500*strike*(1-recover);fl.keyframe_insert(data_path="energy",frame=f)
    for o in [man,dragon,neck,jaw,cloak,sword,shield,*arms,*legs,*boots]:key(o,f)
    co.location=(.25-.8*attack,-12.5+1.4*attack,4.5-.4*attack)
    co.rotation_euler=(Vector((.1,0,1.5))-co.location).to_track_quat("-Z","Y").to_euler();key(co,f)
scene.frame_set(1)
bpy.ops.render.render(animation=True)

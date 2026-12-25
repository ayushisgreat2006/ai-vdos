"""V2: detailed rigged human characters in an original 30s village story."""
import argparse, math, random, sys
from pathlib import Path
import bpy
from mathutils import Vector
from math import sin, cos, pi
sys.path.insert(0,str(Path(__file__).resolve().parent))
from characters import setup,make_character,aim_bone,face_key

p=argparse.ArgumentParser()
p.add_argument("--out", required=True)
p.add_argument("--seconds",type=int,default=30)
p.add_argument("--fps",type=int,default=8)
p.add_argument("--width",type=int,default=360)
p.add_argument("--height",type=int,default=640)
p.add_argument("--samples",type=int,default=4)
p.add_argument("--seed",type=int,default=42)
a=p.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
rng=random.Random(a.seed)
frames=Path(a.out).resolve()/"frames"; frames.mkdir(parents=True,exist_ok=True)
bpy.ops.object.select_all(action="SELECT");bpy.ops.object.delete(use_global=False)
S=bpy.context.scene
S.render.engine="CYCLES"; S.cycles.device="CPU"; S.cycles.samples=a.samples
S.cycles.use_denoising=True
S.cycles.max_bounces=4; S.cycles.diffuse_bounces=2; S.cycles.glossy_bounces=2
S.render.resolution_x=a.width; S.render.resolution_y=a.height; S.render.resolution_percentage=100
S.render.fps=a.fps; S.frame_start=1; S.frame_end=a.seconds*a.fps
S.render.image_settings.file_format="PNG"; S.render.image_settings.color_mode="RGB"
S.render.filepath=str(frames/"frame_")
S.render.film_transparent=False
S.world=bpy.data.worlds.new("Warm village sky")
S.world.use_nodes=True
bg=S.world.node_tree.nodes.get("Background"); bg.inputs[0].default_value=(.24,.50,.80,1); bg.inputs[1].default_value=.30
S.view_settings.view_transform="AgX"
S.view_settings.exposure=-.20

def frame(t): return max(1,min(S.frame_end,round(t/30*(S.frame_end-1))+1))
def key(o,path,t): o.keyframe_insert(data_path=path,frame=frame(t))
def pos(o,xyz,t): o.location=xyz; key(o,"location",t)
def rot(o,xyz,t): o.rotation_euler=xyz; key(o,"rotation_euler",t)
def scale(o,xyz,t): o.scale=xyz; key(o,"scale",t)
def material(name,color,rough=.65,metal=0):
    m=bpy.data.materials.new(name); m.use_fake_user=True; m.diffuse_color=(*color,1); m.use_nodes=True
    n=m.node_tree.nodes.get("Principled BSDF"); n.inputs["Base Color"].default_value=(*color,1)
    n.inputs["Roughness"].default_value=rough; n.inputs["Metallic"].default_value=metal
    return m
def textured(name,c1,c2,size=5):
    m=material(name,c1); nt=m.node_tree; n=nt.nodes.get("Principled BSDF")
    tex=nt.nodes.new("ShaderNodeTexNoise"); tex.inputs["Scale"].default_value=size; tex.inputs["Detail"].default_value=2
    ramp=nt.nodes.new("ShaderNodeValToRGB"); ramp.color_ramp.elements[0].color=(*c1,1);ramp.color_ramp.elements[1].color=(*c2,1)
    nt.links.new(tex.outputs["Fac"],ramp.inputs[0]);nt.links.new(ramp.outputs["Color"],n.inputs["Base Color"])
    bump=nt.nodes.new("ShaderNodeBump");bump.inputs["Strength"].default_value=.20;bump.inputs["Distance"].default_value=.08;nt.links.new(tex.outputs["Fac"],bump.inputs["Height"]);nt.links.new(bump.outputs["Normal"],n.inputs["Normal"])
    return m

def finish(o,name,mat,smooth=False):
    o.name=name
    if mat:o.data.materials.append(mat)
    if smooth and hasattr(o.data,"polygons"):
        for poly in o.data.polygons:poly.use_smooth=True
    return o
def ell(name,loc,sc,mat,seg=20):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg,ring_count=max(8,seg//2),radius=1,location=loc)
    o=bpy.context.object;o.scale=sc;return finish(o,name,mat,True)
def box(name,loc,sc,mat,bevel=0,rotation=(0,0,0)):
    bpy.ops.mesh.primitive_cube_add(size=2,location=loc);o=bpy.context.object;o.scale=sc;o.rotation_euler=rotation
    if bevel:
        bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
        m=o.modifiers.new("Rounded edges","BEVEL");m.width=bevel;m.segments=2
        o.modifiers.new("Weighted normals","WEIGHTED_NORMAL")
    return finish(o,name,mat)
def cyl(name,loc,r1,r2,depth,mat,verts=20,rot=(0,0,0)):
    bpy.ops.mesh.primitive_cone_add(vertices=verts,radius1=r1,radius2=r2,depth=depth,location=loc,rotation=rot)
    return finish(bpy.context.object,name,mat,True)
def joint(name,p1,p2,r1,r2,mat):
    v1,v2=Vector(p1),Vector(p2);d=v2-v1
    o=cyl(name,(v1+v2)/2,r1,r2,d.length,mat,verts=16)
    o.rotation_euler=d.to_track_quat("Z","Y").to_euler(); return o
def torus(name,loc,major,minor,mat,rot=(0,0,0)):
    bpy.ops.mesh.primitive_torus_add(major_segments=24,minor_segments=10,location=loc,major_radius=major,minor_radius=minor,rotation=rot)
    return finish(bpy.context.object,name,mat,True)
def empty(name,loc):
    o=bpy.data.objects.new(name,None);S.collection.objects.link(o);o.location=loc;return o
def parent(o,root):
    bpy.context.view_layer.update();w=o.matrix_world.copy();o.parent=root;o.matrix_world=w;return o
def group(root,items):
    for item in items:parent(item,root)
    return root
def mesh(name,vs,faces,mat):
    m=bpy.data.meshes.new(name);m.from_pydata(vs,[],faces);m.update();o=bpy.data.objects.new(name,m);S.collection.objects.link(o);return finish(o,name,mat)
def oval_leaf(name,base,end,width,mat):
    b,e=Vector(base),Vector(end);o=ell(name,(b+e)/2,(width,.045,(e-b).length/2),mat,16)
    o.rotation_euler=(e-b).to_track_quat("Z","Y").to_euler();return o

earth=textured("Terracotta courtyard",(.20,.075,.025),(.48,.23,.09),17)
pathmat=textured("Sand path",(.65,.41,.22),(.86,.65,.4),12)
wall=textured("Warm limestone plaster",(.62,.31,.13),(.87,.55,.24),10)
roof=material("Terracotta roof",(.45,.13,.045));tile=material("Roof tiles",(.64,.23,.075))
teal=material("Turquoise painted wood",(.055,.38,.34));wood=material("Dark wood",(.095,.040,.022))
cream=material("Lime white",(.94,.83,.58));blue=material("Blue ceramic",(.04,.43,.65))
clay=material("Terracotta pot",(.62,.19,.075));soil=material("Potting soil",(.11,.052,.025))
leaf=material("Leaf green",(.12,.42,.055));leaf2=material("Bright leaf",(.28,.63,.075));bark=material("Tree bark",(.21,.09,.036))
grass=textured("Lush shrub",(.023,.18,.018),(.17,.40,.035),12);yellow=material("Sunflower petals",(.99,.65,.025),.42);brown=material("Sunflower centre",(.19,.07,.025))
white=material("Eye whites",(.98,.97,.92),.32);black=material("Pupils",(.018,.012,.018),.22)
skinA=material("Anaya skin",(.56,.27,.12),.6);skinB=material("Kabir skin",(.40,.18,.085),.6);skinC=material("Nani skin",(.64,.36,.19),.6)
hairA=material("Glossy chestnut hair",(.055,.025,.018),.35);hairB=material("Black hair",(.018,.016,.021),.42);hairC=material("Silver hair",(.60,.66,.70),.5)
coral=material("Coral kurta",(.91,.12,.22));gold=material("Mustard trim",(.97,.59,.06));shirt=material("Ocean blue kurta",(.025,.30,.72));pants=material("Navy trousers",(.026,.069,.16))
sari=material("Emerald sari",(.035,.47,.28));sariBorder=material("Sari marigold border",(.95,.45,.055));rose=material("Warm blush",(.72,.22,.16))
water=material("Water blue",(.09,.58,.95),.24,.15);canmat=material("Blue enamel watering can",(.08,.50,.75),.28,.1)
butterfly=material("Butterfly sapphire",(.08,.26,.94),.29);wingAccent=material("Butterfly pale gold",(.99,.64,.13),.4)
# Courtyard and gabled Indian house
box("Ground",(0,0,-.12),(15,15,.12),earth)
box("Garden pathway",(0,-1.7,.015),(2.8,1.75,.022),pathmat,.04)
box("House plaster",(0,3.7,1.65),(3.5,1.6,1.65),wall,.08)
box("Plinth",(0,2.05,.17),(3.65,.26,.17),cream,.04)
# true gable roof: along x, front slope rises towards ridge
roofVerts=[(-3.75,1.85,3.3),(3.75,1.85,3.3),(-3.75,5.55,3.3),(3.75,5.55,3.3),(-3.75,3.7,4.26),(3.75,3.7,4.26)]
mesh("Gabled roof",roofVerts,[(0,1,5,4),(4,5,3,2),(0,4,2),(1,3,5)],roof)
for row in range(5):
    y=1.86+row*.37;z=3.30+row*.19+.035
    for col in range(14):
        x=-3.53+col*.54
        box("Rounded terracotta roof tile",(x,y,z),(.255,.235,.065),tile,.045,(math.radians(27),0,0))
for side in [-1,1]:
    x=side*2.15
    box("Window surround",(x,2.065,1.85),(.68,.095,.63),cream,.06)
    box("Window recess",(x,1.955,1.85),(.54,.06,.50),wood,.025)
    for d in [-.24,0,.24]:box("Window vertical grille",(x+d,1.87,1.85),(.028,.035,.49),teal,.01)
    box("Window crossbar",(x,1.866,1.85),(.53,.035,.028),teal)
box("Door surround",(0,2.04,1.24),(.75,.11,1.20),cream,.06)
box("Turquoise door",(0,1.91,1.21),(.59,.075,1.07),teal,.055)
for z in [.53,1.27,1.91]:box("Door recessed panel",(0,1.825,z),(.45,.018,.24),material("Door panel "+str(z),(.085,.47,.40)),.04)
ell("Brass door knob",(.34,1.76,1.20),(.065,.055,.065),gold)
for i in range(3):box("Stone door steps",(0,1.75-i*.22,.12-i*.028),(.85+i*.15,.22,.12-i*.028),cream,.045)
# ornamental boundary, trees and clay pots
for x in [-5.2,5.2]:
    for i in range(5):box("Low garden wall",(x,-.3+i*.85,.32),(.18,.415,.32),wall,.045)
def tree(x,y,s):
    joint("Mango tree trunk",(x,y,0),(x,y,2.6*s),.21*s,.10*s,bark)
    for dx,dy,dz in [(-.7,.0,2.7),(.6,.13,2.85),(0,.25,3.18),(.0,-.45,2.75)]:
        ell("Leafy tree crown",(x+dx*s,y+dy*s,dz*s),(.94*s,.82*s,.8*s),grass,16)
for x,y,s in [(-4.8,1.2,1.1),(4.5,1.9,1.25),(-4.5,5.6,1.1),(5,5.1,1.0)]:tree(x,y,s)
for i in range(18):
    x=rng.uniform(-6,6);y=rng.uniform(-3.8,1.5)
    if abs(x)<3.3:continue
    ell("Soft hedge",(x,y,.28),(.45,.37,.31),leaf2,12)
def pot(x,y,s=1):
    items=[cyl("Earthen vessel",(x,y,.29*s),.24*s,.37*s,.58*s,clay),
           torus("Clay rim",(x,y,.61*s),.33*s,.04*s,cream),
           cyl("Dark soil",(x,y,.58*s),.30*s,.30*s,.028*s,soil)]
    return items
for x,y,s in [(-2.85,1.4,.8),(2.85,1.3,.8),(-3.25,-1.1,.6),(3.4,-.6,.65)]:
    pot(x,y,s)
    for j in range(5):
        phi=2*pi*j/5;oval_leaf("Potted leaf",(x,y,.57*s),(x+.38*cos(phi)*s,y+.38*sin(phi)*s,1.03*s),.105*s,leaf2)
# Nature detailing: individual grass blades in one mesh, flowering garden beds,
# foliage with layered silhouettes, patterned doorway and far hills.
for x,y in [(-4.7,1.1),(4.5,1.7),(-4.5,5.5),(5,5.0)]:
    for j in range(13):
        ang=2*pi*j/13
        ell("Layered tree foliage",(x+.84*cos(ang),y+.72*sin(ang),2.64+.22*sin(j*2.1)),(.43,.36,.45),grass,12)
flowers=[material("Hibiscus red",(.85,.045,.035),.48),material("Marigold orange",(1.,.33,.015),.55),material("Garden pink",(.94,.10,.37),.55)]
vs=[];faces=[]
for i in range(420):
    x=rng.uniform(-5,5);y=rng.uniform(-1.8,1.6)
    if abs(x)<2.3:continue
    z=rng.uniform(.08,.26);dx=rng.uniform(-.07,.07);dy=rng.uniform(-.07,.07)
    n=len(vs);vs.extend([(x-.018,y,.02),(x+.018,y,.02),(x+dx,y+dy,z)]);faces.append((n,n+1,n+2))
mesh("Hand-grown grass blades",vs,faces,leaf)
for x0 in [-2.4,2.4]:
    for k in range(9):
        x=x0+rng.uniform(-.38,.38);y=-.17+k*.16;h=rng.uniform(.27,.47)
        joint("Garden flowering stem",(x,y,.025),(x,y,h),.016,.011,leaf)
        for j in range(5):
            angle=2*pi*j/5;ell("Colourful garden blossom",(x+.065*cos(angle),y+.065*sin(angle),h),(.065,.065,.027),flowers[(k+j)%3],12)
        ell("Pollen",(x,y,h+.030),(.034,.034,.032),gold,12)
# Door garland of orange marigolds and decorative rangoli on doorstep.
for j in range(17):
    x=-.72+j*.09;z=2.57-.15*sin(pi*j/16)
    ell("Marigold festival garland",(x,1.81,z),(.058,.055,.059),flowers[1],12)
for j in range(16):
    angle=2*pi*j/16
    o=ell("Rangoli petal",(.55*cos(angle),1.04+.55*sin(angle),.08),(.075,.18,.015),flowers[j%3],12)
    o.rotation_euler.z=angle-pi/2
for i in range(6):
    ell("Distant green hill",(-9+i*3.5,9,1.1), (3.4,2.7,1.7),grass,12)
# Actual human characters: fitted clothes and skeletal/deform rig from V2 factory.
asset_root=setup()
A=make_character("Anaya",asset_root,(-.88,-.08,0))
B=make_character("Kabir",asset_root,(.89,.02,0))
N=make_character("Nani",asset_root,(0,.63,0))
for ch,yaw in [(A,math.radians(16)),(B,math.radians(-14)),(N,math.radians(3))]:
    r=ch["rig"];r.rotation_euler.z=yaw;key(r,"rotation_euler",0)
    for side,sign in [("l",1),("r",-1)]:
        aim_bone(r,"upperarm_"+side,(sign*.20,-.03,-1),1)
        aim_bone(r,"upperarm_"+side,(sign*.20,-.03,-1),S.frame_end)
    for t in range(0,31,3):
        h=r.pose.bones["head"];h.rotation_mode="XYZ";h.rotation_euler=(.025*sin(t*.8),.045*sin(t*.7),.026*cos(t));h.keyframe_insert(data_path="rotation_euler",frame=frame(t))
# Natural blinking, smile and jaw expression morphs, with timed dialogue cues.
for ch,intervals in [(A,[(0,5),(15,21)]),(B,[(5,10),(21,26)]),(N,[(10,15),(26,30)])]:
    for t in [0,6,12,18,24,29]:
        face_key(ch,{"eyeBlinkLeft":0,"eyeBlinkRight":0},frame(t))
        face_key(ch,{"eyeBlinkLeft":.85,"eyeBlinkRight":.85},frame(t+.14))
        face_key(ch,{"eyeBlinkLeft":0,"eyeBlinkRight":0},frame(t+.29))
    for t,v in [(0,.13),(14,.20),(22,.55),(27,.74),(30,.60)]:
        face_key(ch,{"mouthSmileLeft":v,"mouthSmileRight":v},frame(t))
    for st,en in intervals:
        for j in range(math.ceil((en-st)*3)):
            t=st+j/3
            if t<en:face_key(ch,{"jawOpen":.22 if j%2 else .04},frame(t))
        face_key(ch,{"jawOpen":0},frame(en))
# Nani steps forward, and all actors gesture using actual armature bones.
r=N["rig"];loc=tuple(r.location);pos(r,(loc[0],loc[1]+.72,loc[2]),0);pos(r,(loc[0],loc[1]+.72,loc[2]),8);pos(r,loc,11)
def gesture(ch,side,poses):
    for t,direction in poses:aim_bone(ch["rig"],"upperarm_"+side,direction,frame(t))
gesture(A,"l",[(0,(.20,-.03,-1)),(3,(.55,-.18,-.7)),(5,(.20,-.03,-1)),(14,(.20,-.03,-1)),(16,(.8,-.45,-.15)),(19,(.7,-.5,-.25)),(21,(.20,-.03,-1)),(27,(.55,-.2,-.48)),(30,(.20,-.03,-1))])
gesture(B,"r",[(0,(-.20,-.03,-1)),(5,(-.20,-.03,-1)),(7,(-.65,-.35,-.25)),(10,(-.20,-.03,-1)),(22,(-.75,-.30,.05)),(27,(-.45,-.20,-.50)),(30,(-.20,-.03,-1))])
gesture(N,"l",[(0,(.20,-.03,-1)),(10,(.20,-.03,-1)),(12,(.7,-.30,-.4)),(15,(.20,-.03,-1)),(26,(.30,-.18,-.85)),(30,(.20,-.03,-1))])
# Flower modelling: a smaller, believable foreground pot and stem.
px,py=.08,-.71
pot(px,py,.73)
plant=empty("Sunflower pivot",(px,py,.44))
stem=joint("Curved sunflower stalk",(px,py,.44),(px,py,1.03),.033,.02,leaf)
plantItems=[stem,oval_leaf("left leaf",(px,py,.65),(px-.33,py-.04,.76),.115,leaf2),oval_leaf("right leaf",(px,py,.80),(px+.32,py-.06,.89),.115,leaf)]
flower=empty("Sunflower head",(px,py,1.06))
center=ell("Textured sunflower seed disc",(px,py-.035,1.06),(.14,.075,.14),textured("Sunflower seed texture",(.08,.025,.01),(.29,.125,.025),55),24);parent(center,flower)
petals=[]
for j in range(17):
    ang=2*pi*j/17;x=px+.19*cos(ang);z=1.06+.19*sin(ang)
    pet=ell("Sunflower golden petal",(x,py-.025,z),(.057,.027,.15),yellow,16);pet.rotation_euler.y=pi/2-ang
    parent(pet,flower);petals.append((pet,tuple(pet.scale)))
group(plant,plantItems);parent(flower,plant)
for t,v in [(0,-42),(15,-42),(21,-38),(25,0),(30,0)]:rot(plant,(0,math.radians(v),0),t)
for pet,orig in petals:
    scale(pet,tuple(q*.32 for q in orig),0);scale(pet,tuple(q*.32 for q in orig),21);scale(pet,orig,25)
# Actual prop grip alignment to Anaya's hand during the pour.
can=empty("Watering can prop",(-1.32,-.90,.23))
canParts=[ell("Blue enamel can",(-1.32,-.90,.23),(.19,.15,.18),canmat),
          cyl("Can opening",(-1.32,-.90,.39),.105,.125,.045,canmat),
          joint("Spout",(-1.20,-.90,.26),(-.95,-.90,.38),.043,.025,canmat),
          ell("Spout rose",(-.935,-.90,.385),(.050,.05,.044),cream),
          torus("Grip",(-1.40,-.90,.35),.103,.026,canmat,(pi/2,0,0))]
tip=empty("Spout outlet",(-.935,-.90,.385));group(can,canParts+[tip])
pos(can,(-1.32,-.90,.23),0);pos(can,(-1.32,-.90,.23),14);rot(can,(0,0,0),0)
for t in [15.0,16,17,18,19,20.5]:
    S.frame_set(frame(t));bpy.context.view_layer.update()
    hand=A["rig"].matrix_world@A["rig"].pose.bones["hand_l"].head
    pos(can,(hand.x-.04,hand.y-.045,hand.z-.12),t);rot(can,(0,math.radians(36 if t>=17 else 0),0),t)
pos(can,(-1.32,-.90,.23),22);rot(can,(0,0,0),22);pos(can,(-1.32,-.90,.23),30)
# Each droplet starts at evaluated spout, ends in soil.
for i in range(26):
    t=17+i*.105
    S.frame_set(frame(t));bpy.context.view_layer.update();source=tip.matrix_world.translation.copy()
    d=ell("Falling water drop",source,(.014,.014,.045),water,12);shape=tuple(d.scale)
    scale(d,(0,0,0),0);scale(d,(0,0,0),max(0,t-.07));scale(d,shape,t);pos(d,source,t)
    pos(d,(px+rng.uniform(-.06,.06),py+rng.uniform(-.06,.06),.45),t+.55);scale(d,(0,0,0),t+.57)
# Butterfly with two wings and spots; natural path to bloom.
fly=empty("Sapphire butterfly",(-2.1,-1.15,1.9))
body=ell("Butterfly body",(-2.1,-1.15,1.9),(.023,.071,.024),wood,16);parent(body,fly)
wings=[]
for side in [-1,1]:
    wp=empty("Butterfly wing",(-2.1,-1.15,1.9))
    w=ell("Butterfly wing",(-2.1+side*.085,-1.15,1.9),(.10,.12,.02),butterfly,16)
    mark=ell("Butterfly golden detail",(-2.1+side*.11,-1.19,1.919),(.032,.04,.015),wingAccent,12)
    group(wp,[w,mark]);parent(wp,fly);wings.append((wp,side))
scale(fly,(0,0,0),0);scale(fly,(0,0,0),22);scale(fly,(1,1,1),22.2)
for t,xyz in [(22.2,(-2.1,-1.15,1.9)),(23.2,(-1.1,-.95,1.7)),(24.2,(-.5,-.9,1.5)),(25.4,(px-.08,py-.12,1.30)),(26.2,(px,py-.055,1.25)),(30,(px,py-.055,1.25))]:pos(fly,xyz,t)
for i in range(27):
    t=22.2+i*.15
    for wp,side in wings:rot(wp,(0,side*(.88 if i%2 else -.22),0),t)
# Rich daylight and complementary bounce; no washed out white faces.
def light(name,typ,loc,energy,target,size=4,color=(1,1,1)):
    bpy.ops.object.light_add(type=typ,location=loc);o=bpy.context.object;o.name=name;o.data.energy=energy;o.data.color=color
    if typ=="AREA":o.data.shape="DISK";o.data.size=size
    o.rotation_euler=(Vector(target)-o.location).to_track_quat("-Z","Y").to_euler();return o
sun=light("Golden sunlight","SUN",(-5,-3,8),1.7,(0,0,0),color=(1,.82,.58));sun.data.angle=math.radians(14)
light("Soft sky fill","AREA",(3,-5,5),190,(0,0,1),5,(.78,.88,1))
light("Warm rim","AREA",(-2,2,4),180,(0,0,1),3,(1,.76,.49))
# Camera: real individual head bounds, character eyelines and an uncluttered payoff.
def head_point(ch,t):
    S.frame_set(frame(t));bpy.context.view_layer.update();r=ch["rig"];b=r.pose.bones["head"]
    return r.matrix_world@((b.head+b.tail)/2)
def camera(name,loc,target,lens,focus=False):
    bpy.ops.object.camera_add(location=loc);c=bpy.context.object;c.name=name;c.data.lens=lens
    c.rotation_euler=(Vector(target)-c.location).to_track_quat("-Z","Y").to_euler()
    if focus:c.data.dof.use_dof=True;c.data.dof.focus_distance=(Vector(target)-c.location).length;c.data.dof.aperture_fstop=5.8
    return c
def shot(start,end,name,loc,target,lens,endloc=None,focus=False):
    c=camera(name,loc,target,lens,focus);key(c,"location",start);key(c,"rotation_euler",start)
    if endloc:
        c.location=endloc;c.rotation_euler=(Vector(target)-c.location).to_track_quat("-Z","Y").to_euler();key(c,"location",end);key(c,"rotation_euler",end)
    if start==0:S.camera=c
    S.timeline_markers.new(name,frame=frame(start)).camera=c
def portrait(start,end,ch,side,name):
    h=head_point(ch,start);target=(h.x,h.y,h.z-.06);loc=(h.x+side*.38,h.y-1.45,h.z+.06)
    shot(start,end,name,loc,target,48,(h.x+side*.23,h.y-1.37,h.z+.05),True)
shot(0,3,"01 Village morning",(2.8,-6.1,2.45),(0,.16,1.02),35,(2.5,-5.9,2.40))
portrait(3,5,A,-1,"02 Anaya concerned")
portrait(5,10,B,1,"03 Kabir notices dry soil")
portrait(10,15,N,.6,"04 Nani explains")
shot(15,21,"05 Watering the sunflower",(-2.1,-3.55,1.85),(-.20,-.42,.94),39,(-1.8,-3.25,1.72),True)
shot(21,26,"06 Pollinator arrives",(1.1,-2.75,1.42),(px,py,1.0),46,(.75,-2.55,1.4),True)
shot(26,30,"07 The family smiles",(1.95,-5.1,1.99),(0,-.05,1.06),37,(1.7,-4.8,1.92))
# Original dialogue timing; soundtrack intentionally absent until available.
dialogues=[
(0,5,"अनाया: कबीर, देखो! हमारा सूरजमुखी झुक गया है!"),(5,10,"कबीर: मिट्टी सूखी है। इसे थोड़ा पानी चाहिए।"),
(10,15,"नानी: धीरे-धीरे पानी दो, जड़ों तक पहुँचेगा।"),(15,21,"अनाया: लो प्यारे फूल, अब तुम फिर खिलना!"),
(21,26,"कबीर: देखो, फूल खिल गया! तितली भी आ गई!"),(26,30,"नानी: थोड़ी देखभाल, ढेर सारी खुशी।")]
def stamp(t):
    ms=round(t/30*a.seconds*1000)
    return f"{ms//3600000:02d}:{ms//60000%60:02d}:{ms//1000%60:02d},{ms%1000:03d}"
lines=[]
for i,(st,en,line) in enumerate(dialogues,1):lines.extend([str(i),stamp(st)+" --> "+stamp(en-.12),line,""])
(Path(a.out)/"dialogue.srt").write_text("\n".join(lines),encoding="utf-8")
S.frame_set(1);bpy.ops.render.render(animation=True)

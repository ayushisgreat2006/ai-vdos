"""Original 30-second silent village-animation pilot. Blender 4.5 LTS, CPU.
Use render.py; every shot is procedural 3D. Dialogue is supplied as SRT separately.
"""
import argparse, math, random, sys
from pathlib import Path
import bpy
from mathutils import Vector
from math import sin, cos, pi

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
bpy.ops.wm.read_factory_settings(use_empty=True)
S=bpy.context.scene
S.render.engine="CYCLES"; S.cycles.device="CPU"; S.cycles.samples=a.samples
S.cycles.use_denoising=True
S.cycles.max_bounces=3; S.cycles.diffuse_bounces=2; S.cycles.glossy_bounces=1
S.render.resolution_x=a.width; S.render.resolution_y=a.height; S.render.resolution_percentage=100
S.render.fps=a.fps; S.frame_start=1; S.frame_end=a.seconds*a.fps
S.render.image_settings.file_format="PNG"; S.render.image_settings.color_mode="RGB"
S.render.filepath=str(frames/"frame_")
S.render.film_transparent=False
S.world=bpy.data.worlds.new("Warm village sky")
S.world.use_nodes=True
bg=S.world.node_tree.nodes.get("Background"); bg.inputs[0].default_value=(.48,.67,.85,1); bg.inputs[1].default_value=.36
S.view_settings.view_transform="AgX"

def frame(t): return max(1,min(S.frame_end,round(t/30*(S.frame_end-1))+1))
def key(o,path,t): o.keyframe_insert(data_path=path,frame=frame(t))
def pos(o,xyz,t): o.location=xyz; key(o,"location",t)
def rot(o,xyz,t): o.rotation_euler=xyz; key(o,"rotation_euler",t)
def scale(o,xyz,t): o.scale=xyz; key(o,"scale",t)
def material(name,color,rough=.65,metal=0):
    m=bpy.data.materials.new(name); m.diffuse_color=(*color,1); m.use_nodes=True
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

earth=textured("Terracotta courtyard",(.28,.13,.065),(.57,.30,.13),8)
pathmat=textured("Sand path",(.65,.41,.22),(.86,.65,.4),12)
wall=textured("Warm limestone plaster",(.84,.56,.31),(.96,.78,.48),3)
roof=material("Terracotta roof",(.45,.13,.045));tile=material("Roof tiles",(.64,.23,.075))
teal=material("Turquoise painted wood",(.055,.38,.34));wood=material("Dark wood",(.095,.040,.022))
cream=material("Lime white",(.94,.83,.58));blue=material("Blue ceramic",(.04,.43,.65))
clay=material("Terracotta pot",(.62,.19,.075));soil=material("Potting soil",(.11,.052,.025))
leaf=material("Leaf green",(.12,.42,.055));leaf2=material("Bright leaf",(.28,.63,.075));bark=material("Tree bark",(.21,.09,.036))
grass=material("Lush shrub",(.11,.34,.085));yellow=material("Sunflower petals",(.99,.65,.025),.42);brown=material("Sunflower centre",(.19,.07,.025))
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
# Three distinct articulated characters, all facing camera (-Y).
def char(name,x,y,h,skin,hair,cloth,bottom,style):
    root=empty(name,(x,y,0)); parts=[]
    def E(sub,loc,sc,mat,seg=20):o=ell(name+" "+sub,(x+loc[0]*h,y+loc[1]*h,loc[2]*h),tuple(q*h for q in sc),mat,seg);parts.append(o);return o
    def C(sub,loc,r1,r2,d,mat):o=cyl(name+" "+sub,(x+loc[0]*h,y+loc[1]*h,loc[2]*h),r1*h,r2*h,d*h,mat);parts.append(o);return o
    # slippers, trousers or dress, tapered torso
    for side in [-1,1]:
        E("slipper",(side*.15,-.12,.085),(.16,.24,.084),wood)
        E("leg",(side*.145,0,.37),(.13,.135,.31),bottom)
    if style!="boy":C("skirt", (0,0,.61), .40,.25,.66,cloth)
    E("body",(0,0,1.03),(.31,.21,.40),cloth)
    E("collar",(0,-.18,1.25),(.21,.053,.085),gold if style!="nani" else sariBorder)
    C("neck",(0,0,1.41),.115,.12,.22,skin)
    head=empty(name+" facial rig",(x,y,1.69*h)); headparts=[]
    def HE(sub,l,sc,mat,seg=24):
        o=ell(name+" "+sub,(x+l[0]*h,y+l[1]*h,l[2]*h),tuple(q*h for q in sc),mat,seg);headparts.append(o);return o
    shape=(.36,.29,.40) if style=="girl" else ((.35,.27,.37) if style=="boy" else (.33,.29,.42))
    HE("head",(0,0,1.72),shape,skin)
    HE("hair cap",(0,.04,1.90),(.365,.29,.27),hair)
    if style=="girl":
        HE("left bun",(-.32,.06,1.92),(.16,.17,.17),hair);HE("right bun",(.32,.06,1.92),(.16,.17,.17),hair)
        HE("left ribbon",(-.32,-.08,2.00),(.10,.055,.055),gold);HE("right ribbon",(.32,-.08,2.00),(.10,.055,.055),gold)
    elif style=="boy":
        for j in range(4):HE("hair wave",(-.21+j*.13,-.11,2.01),(.13,.15,.13),hair)
    else:
        HE("silver bun",(0,.23,1.87),(.19,.18,.19),hair)
        HE("bindi",(0,-.274,1.91),(.034,.016,.034),coral)
    for side in [-1,1]:
        HE("ear",(side*.34,0,1.70),(.07,.075,.10),skin)
        HE("eye white",(side*.13,-.254,1.76),(.093,.044,.087),white)
        HE("pupil",(side*.13,-.291,1.76),(.045,.026,.058),black)
        HE("eye highlight",(side*.13-.014,-.314,1.783),(.014,.012,.016),white)
        brow=HE("eyebrow",(side*.13,-.259,1.88),(.092,.026,.024),hair);brow.rotation_euler.y=side*.13
        if style!="boy":HE("blush",(side*.20,-.237,1.66),(.067,.025,.044),rose)
        if style=="nani":
            lens=torus(name+" golden glasses",(x+side*.13*h,y-.318*h,1.76*h),.10*h,.012*h,gold,(pi/2,0,0));headparts.append(lens)
    HE("nose",(0,-.292,1.67),(.057,.077,.067),skin)
    mouth=HE("mouth smile",(0,-.276,1.54),(.092,.027,.033),wood)
    HE("smile highlight",(0,-.300,1.55),(.07,.014,.013),cream)
    group(head,headparts);parent(head,root)
    group(root,parts)
    arms=[]
    for side in [-1,1]:
        shoulder=(x+side*.27*h,y,1.29*h);elbow=(x+side*.43*h,y-.025*h,1.01*h);hand=(x+side*.48*h,y-.13*h,.82*h)
        pivot=empty(name+(" right" if side==1 else " left")+" arm",shoulder)
        upper=joint(name+" sleeve",shoulder,elbow,.125*h,.102*h,cloth)
        lower=joint(name+" forearm",elbow,hand,.093*h,.075*h,skin)
        palm=ell(name+" hand",hand,(.105*h,.082*h,.105*h),skin,16)
        group(pivot,[upper,lower,palm]);parent(pivot,root);arms.append(pivot)
    return root,head,arms,mouth

anaya,ha,aa,ma=char("Anaya",-0.9,-.12,1.03,skinA,hairA,coral,gold,"girl")
kabir,hb,ab,mb=char("Kabir",1.02,.05,.98,skinB,hairB,shirt,pants,"boy")
nani,hc,ac,mc=char("Nani",-.05,.85,1.12,skinC,hairC,sari,sariBorder,"nani")
# Move Nani into the courtyard. Facial expressions and arm gestures.
base=tuple(nani.location);pos(nani,(base[0],base[1]+.75,base[2]),0);pos(nani,(base[0],base[1]+.75,base[2]),8);pos(nani,base,11)
def arm(p,t,angle):r=p.rotation_euler.copy();r.y=math.radians(angle);rot(p,r,t)
for t,v in [(0,0),(2,-25),(5,0),(14,-18),(16,-63),(19,-70),(21,0),(27,-45),(30,-45)]:arm(aa[1],t,v)
for t,v in [(0,0),(5,0),(6,55),(9,18),(12,0),(23,55),(27,65),(30,10)]:arm(ab[0],t,v)
for t,v in [(0,0),(10,0),(12,-66),(15,0),(26,-22),(30,-22)]:arm(ac[1],t,v)
for head,intervals in [(ha,[(0,5),(15,21)]),(hb,[(5,10),(21,26)]),(hc,[(10,15),(26,30)])]:
    for start,end in intervals:
        rot(head,(0,0,0),start);rot(head,(.08,0,.055),start+(end-start)*.35);rot(head,(-.035,0,-.04),start+(end-start)*.7);rot(head,(0,0,0),end)
# Small mouth motion on talking slots: original visuals, timed to future dialogue.
for mouth,intervals in [(ma,[(0,5),(15,21)]),(mb,[(5,10),(21,26)]),(mc,[(10,15),(26,30)])]:
    base=tuple(mouth.scale)
    for start,end in intervals:
        i=0;t=start
        while t<end:
            scale(mouth,(base[0],base[1],base[2]*(1.65 if i%2 else .85)),t); t+=.42;i+=1
        scale(mouth,base,end)
# Central sunflower and watering can foreground.
px,py=.05,-.72
pot(px,py,1.10)
plant=empty("Sunflower pivot",(px,py,.66)); stem=joint("Sunflower stem",(px,py,.66),(px,py,1.69),.055,.032,leaf)
plantItems=[stem,oval_leaf("left leaf",(px,py,1.03),(px-.44,py-.04,1.23),.16,leaf2),
            oval_leaf("right leaf",(px,py,1.25),(px+.44,py-.04,1.43),.16,leaf)]
flower=empty("Flower head",(px,py,1.72));center=ell("Flower seed centre",(px,py-.07,1.72),(.21,.12,.21),brown,24);parent(center,flower)
petals=[]
for j in range(12):
    ang=2*pi*j/12; x=px+.28*cos(ang);z=1.72+.28*sin(ang)
    pet=ell("Golden petal",(x,py-.05,z),(.095,.043,.23),yellow,16)
    pet.rotation_euler.y=pi/2-ang;parent(pet,flower);petals.append((pet,tuple(pet.scale)))
group(plant,plantItems);parent(flower,plant)
for t,v in [(0,math.radians(-30)),(15,math.radians(-30)),(21,math.radians(-27)),(25,0),(30,0)]:rot(plant,(0,v,0),t)
for pet,orig in petals:
    scale(pet,tuple(q*.38 for q in orig),0);scale(pet,tuple(q*.38 for q in orig),20);scale(pet,orig,25)
# Can and spout, animated between foreground and plant.
can=empty("Watering can rig",(-1.3,-.95,.32))
canParts=[ell("Blue can",(-1.3,-.95,.32),(.28,.20,.24),canmat),cyl("Can top",(-1.3,-.95,.55),.15,.17,.09,canmat),
          joint("Watering spout",(-1.1,-.95,.36),(-.72,-.95,.54),.065,.042,canmat),
          ell("Spout rose",(-.70,-.95,.55),(.075,.075,.07),cream),
          torus("Can handle",(-1.5,-.95,.37),.135,.035,canmat,(pi/2,0,0))]
group(can,canParts)
for t,xyz,angle in [(0,(-1.3,-.95,.32),0),(14,(-1.3,-.95,.32),0),(16,(-.83,-.87,1.43),0),(18,(-.83,-.87,1.43),40),(20,(-.83,-.87,1.43),40),(21,(-1.3,-.95,.32),0),(30,(-1.3,-.95,.32),0)]:
    pos(can,xyz,t);rot(can,(0,math.radians(angle),0),t)
# Water drops: looped descent during pouring, hidden before/after.
for i in range(14):
    o=ell("Water droplet",(-.25,-.86,1.28),(.025,.025,.065),water,12);size=tuple(o.scale)
    scale(o,(0,0,0),0);scale(o,(0,0,0),16.9);scale(o,size,17+i*.04)
    start=17+i*.09
    for j in range(4):
        t=start+j*.60
        if t>20:break
        pos(o,(-.25+i*.008,-.86+(i%3)*.018,1.26),t);pos(o,(px-.08+i*.013,py-.06,.68),t+.55)
    scale(o,(0,0,0),20.8);scale(o,(0,0,0),30)
# Butterfly body and independent flapping wings.
fly=empty("Butterfly flight",(-2.6,-1.4,2.7))
body=ell("Butterfly body",(-2.6,-1.4,2.7),(.035,.13,.035),wood,16);parent(body,fly)
wings=[]
for side in [-1,1]:
    wp=empty("Butterfly wing pivot",(-2.6,-1.4,2.7))
    w=ell("Butterfly wing",(-2.6+side*.12,-1.4,2.7),(.14,.19,.025),butterfly,16)
    mark=ell("Butterfly golden wing spot",(-2.6+side*.16,-1.4-.04,2.728),(.042,.065,.012),wingAccent,12);group(wp,[w,mark]);parent(wp,fly);wings.append((wp,side))
scale(fly,(0,0,0),0);scale(fly,(0,0,0),22);scale(fly,(1,1,1),22.3)
for t,xyz in [(22.3,(-2.6,-1.4,2.7)),(23.2,(-1.6,-1.05,2.55)),(24.1,(-.9,-.95,2.2)),(25.2,(px-.12,py-.18,2.16)),(26.1,(px,py-.11,1.98)),(30,(px,py-.11,1.98))]:pos(fly,xyz,t)
for i in range(31):
    t=22.3+i*.12
    for wp,side in wings:rot(wp,(0,side*(.82 if i%2 else -.18),0),t)
# Warm, cinematic three-point lighting.
def light(name,typ,loc,energy,target,size=4):
    bpy.ops.object.light_add(type=typ,location=loc);o=bpy.context.object;o.name=name;o.data.energy=energy
    if typ=="AREA":o.data.shape="DISK";o.data.size=size
    o.rotation_euler=(Vector(target)-o.location).to_track_quat("-Z","Y").to_euler();return o
sun=light("Morning sun","SUN",(-5,-3,8),2.4,(0,0,0));sun.data.angle=math.radians(12);sun.data.color=(1.0,.79,.50)
light("Large soft fill","AREA",(3,-5,5),480,(0,0,1),5)
light("Sunlit rim","AREA",(-2,2,5),350,(0,0,1),3)
# Camera cuts: wide establishment, Kabir and Nani, action close-up, payoff.
def camera(name,loc,target,lens):
    bpy.ops.object.camera_add(location=loc);c=bpy.context.object;c.name=name;c.data.lens=lens
    c.rotation_euler=(Vector(target)-c.location).to_track_quat("-Z","Y").to_euler()
    return c
def animate_cam(c,t,loc,target):
    c.location=loc;c.rotation_euler=(Vector(target)-c.location).to_track_quat("-Z","Y").to_euler()
    key(c,"location",t);key(c,"rotation_euler",t)
shots=[
 (0,5,camera("01 Courtyard establishing",(3.8,-7.6,3.25),(0,.12,1.35),42),(3.5,-7.2,3.10),(0,.1,1.35)),
 (5,10,camera("02 Curious Kabir",(2.5,-5.2,2.25),(.62,-.1,1.20),43),(2.0,-5.0,2.15),(.55,-.05,1.24)),
 (10,15,camera("03 Nani teaches",(-1.8,-5.8,2.45),(0,.2,1.32),44),(-1.3,-5.4,2.36),(0,.1,1.28)),
 (15,21,camera("04 Water and flower",(-2.6,-4.5,2.30),(-.35,-.58,1.20),44),(-2.1,-4.1,2.13),(-.34,-.62,1.19)),
 (21,26,camera("05 Flower payoff",(1.25,-4.05,2.03),(px,py,1.55),55),(.8,-3.85,2.06),(px,py,1.58)),
 (26,30,camera("06 Family smiles",(2.75,-6.6,2.7),(0,.0,1.30),40),(2.5,-6.2,2.55),(0,.0,1.30))]
for start,end,c,endloc,endtarget in shots:
    animate_cam(c,start,tuple(c.location),tuple(c.location+(c.rotation_euler.to_matrix()@Vector((0,0,-5)))))
    # Retain exact initially aimed rotation at first frame; move toward specified target.
    animate_cam(c,end,endloc,endtarget)
    mark=S.timeline_markers.new(c.name,frame=frame(start));mark.camera=c
S.camera=shots[0][2]
S.frame_set(1)
# Scale subtitle times with the render duration for reproducible previews.
dialogues=[
(0,5,"अनाया: कबीर, देखो! हमारा सूरजमुखी झुक गया है!"),
(5,10,"कबीर: मिट्टी सूखी है। इसे थोड़ा पानी चाहिए।"),
(10,15,"नानी: धीरे-धीरे पानी दो, जड़ों तक पहुँचेगा।"),
(15,21,"अनाया: लो प्यारे फूल, अब तुम फिर खिलना!"),
(21,26,"कबीर: देखो, फूल खिल गया! तितली भी आ गई!"),
(26,30,"नानी: थोड़ी देखभाल, ढेर सारी खुशी।")]
def stamp(t):
    ms=round(t/30*a.seconds*1000)
    return f"{ms//3600000:02d}:{ms//60000%60:02d}:{ms//1000%60:02d},{ms%1000:03d}"
lines=[]
for i,(start,end,line) in enumerate(dialogues,1):
    lines.extend([str(i),stamp(start)+" --> "+stamp(end-.12),line,""])
(Path(a.out)/"dialogue.srt").write_text("\n".join(lines),encoding="utf-8")
bpy.ops.render.render(animation=True)

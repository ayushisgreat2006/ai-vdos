"""6-second real-human character look test, rendered only by GitHub Actions."""
import argparse,sys,math,json
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from characters import setup,make_character,aim_bone,face_key

p=argparse.ArgumentParser()
p.add_argument("--out",required=True);p.add_argument("--seconds",type=int,default=6)
p.add_argument("--fps",type=int,default=8);p.add_argument("--width",type=int,default=360)
p.add_argument("--height",type=int,default=640);p.add_argument("--samples",type=int,default=8)
p.add_argument("--seed",type=int,default=42)
a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
out=Path(a.out);frames=out/"frames";frames.mkdir(parents=True,exist_ok=True)
# Keep user preferences loaded (the enabled MPFB extension is in them).
bpy.ops.object.select_all(action="SELECT");bpy.ops.object.delete(use_global=False)
s=bpy.context.scene;s.render.engine="CYCLES";s.cycles.device="CPU";s.cycles.samples=a.samples
s.cycles.use_denoising=True;s.cycles.max_bounces=4;s.render.resolution_x=a.width;s.render.resolution_y=a.height
s.render.resolution_percentage=100;s.render.fps=a.fps;s.frame_end=a.seconds*a.fps;s.frame_start=1
s.render.image_settings.file_format="PNG";s.render.image_settings.color_mode="RGB";s.render.filepath=str(frames.resolve()/"frame_")
s.view_settings.view_transform="AgX"
s.world=bpy.data.worlds.new("Ambient warm environment");s.world.use_nodes=True
s.world.node_tree.nodes["Background"].inputs[0].default_value=(.47,.63,.72,1)
s.world.node_tree.nodes["Background"].inputs[1].default_value=.30

def mat(name,color,rough=.7):
    m=bpy.data.materials.new(name);m.use_nodes=True;n=m.node_tree.nodes["Principled BSDF"]
    n.inputs["Base Color"].default_value=(*color,1);n.inputs["Roughness"].default_value=rough;return m
bpy.ops.mesh.primitive_plane_add(size=40);bpy.context.object.data.materials.append(mat("Warm stone",(.25,.18,.13)))
# A rich but uncluttered portrait setting, studio shadows and gentle rim lighting.
def area(name,pos,target,power,size,color):
    bpy.ops.object.light_add(type="AREA",location=pos);o=bpy.context.object;o.name=name
    o.data.energy=power;o.data.shape="DISK";o.data.size=size;o.data.color=color
    o.rotation_euler=(Vector(target)-o.location).to_track_quat("-Z","Y").to_euler()
root=setup();cast=[];centers=[]
for i,name in enumerate(("Anaya","Kabir","Nani")):
    x=(i-1)*2.25;ch=make_character(name,root,(x,0,0));cast.append(ch)
    rig=ch["rig"];bone=rig.pose.bones
    for side,sign in [("l",1),("r",-1)]:
        aim_bone(rig,"upperarm_"+side,(sign*.20,-.12,-1),1)
        aim_bone(rig,"upperarm_"+side,(sign*.25,-.22,-1),s.frame_end)
    bpy.context.view_layer.update()
    head=bone["head"];center=rig.matrix_world@((head.head+head.tail)/2)
    centers.append(center)
    area(name+" key", (x-1.2,-2.1,center.z+1.2), center,250,2.0,(1.0,.86,.72))
    area(name+" fill",(x+1.2,-1.0,center.z+.15),center,110,1.8,(.76,.87,1))
    area(name+" rim",(x+.5,1.2,center.z+.7),center,170,1.5,(1.0,.75,.5))
# Three distinct closer portraits with natural expression changes, not a slideshow.
for i,ch in enumerate(cast):
    start=1+round(i*s.frame_end/3);end=min(s.frame_end,round((i+1)*s.frame_end/3))
    center=centers[i]
    target=Vector((center.x,center.y,center.z-.07))
    bpy.ops.object.camera_add(location=(center.x+.23,center.y-1.05,center.z+.06));cam=bpy.context.object
    cam.name="Portrait of "+("Anaya","Kabir","Nani")[i];cam.data.lens=58
    cam.rotation_euler=(target-cam.location).to_track_quat("-Z","Y").to_euler()
    cam.keyframe_insert(data_path="location",frame=start);cam.keyframe_insert(data_path="rotation_euler",frame=start)
    cam.location.x-=.18;cam.location.y+=.05;cam.rotation_euler=(target-cam.location).to_track_quat("-Z","Y").to_euler()
    cam.keyframe_insert(data_path="location",frame=end);cam.keyframe_insert(data_path="rotation_euler",frame=end)
    s.timeline_markers.new(cam.name,frame=start).camera=cam
    if i==0:s.camera=cam
    for fr,smile,blink in [(start,.20,0),(start+max(1,(end-start)//3),.55,.80),(start+max(2,(end-start)//3+1),.65,0),(end,.75,0)]:
        face_key(ch,{"mouthSmileLeft":smile,"mouthSmileRight":smile,"eyeBlinkLeft":blink,"eyeBlinkRight":blink},fr)
    head=ch["rig"].pose.bones["head"];head.rotation_mode="XYZ"
    for fr,angle in [(start,-.035),((start+end)//2,.04),(end,-.025)]:
        head.rotation_euler=(.025,angle,.025);head.keyframe_insert(data_path="rotation_euler",frame=fr)
# Pack model textures for later authorized reuse; export only rendered video for this test.
report={"characters":[{"name":ch["rig"].name,"mesh_vertices":len(ch["body"].data.vertices),"bones":len(ch["rig"].data.bones),"clothing_assets":len(ch["assets"])} for ch in cast],"renderer":"Cycles CPU","preview_only":True}
(out/"character-report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
print("CHARACTER QUALITY TEST:",json.dumps(report),flush=True)
s.frame_set(1);bpy.ops.render.render(animation=True)

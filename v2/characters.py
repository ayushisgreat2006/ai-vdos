"""Reusable detailed MPFB character factory. Requires MPFB 2.0.18 + CC0 packs.
No primitive face fallback: missing clothes, skin, hair or expressions fails clearly.
"""
import bpy, sys, importlib, os, zipfile
from pathlib import Path
from mathutils import Vector

def service(suffix, symbol):
    # MPFB is installed as a Blender extension, whose package prefix can vary.
    for name in tuple(sys.modules):
        if name.endswith(suffix):
            obj=importlib.import_module(name)
            if hasattr(obj,symbol): return getattr(obj,symbol)
    raise RuntimeError("MPFB extension must be installed and enabled: "+suffix)

def setup():
    L=service("mpfb.services.locationservice","LocationService")
    A=service("mpfb.services.assetservice","AssetService")
    dest=Path(L.get_user_data()).resolve(); dest.mkdir(parents=True,exist_ok=True)
    for env in ("MPFB_SYSTEM_PACK","MPFB_FACE_PACK"):
        path=Path(os.environ[env])
        with zipfile.ZipFile(path) as z:
            for entry in z.infolist():
                if not (dest/entry.filename).resolve().is_relative_to(dest):
                    raise RuntimeError("Unsafe asset archive path")
            z.extractall(dest)
    A.update_all_asset_lists()
    if not list(dest.rglob("young_asian_female.mhmat")):
        raise RuntimeError("System assets unavailable after installation")
    return dest

def locate(root, basename):
    hits=sorted(root.rglob(basename))
    if not hits: raise RuntimeError("Missing required licensed character asset "+basename)
    return str(hits[0])

# Values are MakeHuman phenotype morphs, not identity claims.
PROFILES = {
 "Anaya": dict(gender=0.12,age=0.31,weight=0.38,height=0.30,skin="young_asian_female.mhmat",hair="ponytail01.mhclo",clothes="female_casualsuit01.mhclo",outfit=(.80,.12,.18)),
 "Kabir": dict(gender=0.88,age=0.32,weight=0.48,height=0.33,skin="young_asian_male.mhmat",hair="short02.mhclo",clothes="male_casualsuit01.mhclo",outfit=(.09,.30,.58)),
 "Nani": dict(gender=0.06,age=0.88,weight=0.60,height=0.43,skin="old_asian_female.mhmat",hair="short03.mhclo",clothes="female_casualsuit02.mhclo",outfit=(.08,.40,.26)),
}

def tint_materials(obj,color,factor=.7,desaturate=False):
    for mat in obj.data.materials:
        if not mat or not mat.use_nodes: continue
        nt=mat.node_tree
        for bsdf in [n for n in nt.nodes if n.type=="BSDF_PRINCIPLED"]:
            base=bsdf.inputs["Base Color"]
            if base.is_linked:
                link=base.links[0]; old=link.from_socket; nt.links.remove(link)
                if desaturate:
                    bw=nt.nodes.new("ShaderNodeRGBToBW");nt.links.new(old,bw.inputs[0]);old=bw.outputs[0]
                mix=nt.nodes.new("ShaderNodeMixRGB");mix.blend_type="MULTIPLY";mix.inputs[0].default_value=factor
                nt.links.new(old,mix.inputs[1]);mix.inputs[2].default_value=(*color,1);nt.links.new(mix.outputs[0],base)
            else:base.default_value=(*color,1)
def fabric(name,color):
    m=bpy.data.materials.new(name);m.use_nodes=True;m.diffuse_color=(*color,1)
    nt=m.node_tree;n=nt.nodes.get("Principled BSDF")
    n.inputs["Base Color"].default_value=(*color,1);n.inputs["Roughness"].default_value=.78
    if "Sheen Weight" in n.inputs:n.inputs["Sheen Weight"].default_value=.19
    noise=nt.nodes.new("ShaderNodeTexNoise");noise.inputs["Scale"].default_value=85;noise.inputs["Detail"].default_value=2
    ramp=nt.nodes.new("ShaderNodeValToRGB");ramp.color_ramp.elements[0].color=tuple(x*.58 for x in color)+(1,);ramp.color_ramp.elements[1].color=tuple(min(1,x*1.18) for x in color)+(1,)
    nt.links.new(noise.outputs["Fac"],ramp.inputs[0]);nt.links.new(ramp.outputs["Color"],n.inputs["Base Color"])
    bump=nt.nodes.new("ShaderNodeBump");bump.inputs["Strength"].default_value=.20;bump.inputs["Distance"].default_value=.012
    nt.links.new(noise.outputs["Fac"],bump.inputs["Height"]);nt.links.new(bump.outputs["Normal"],n.inputs["Normal"])
    return m
def fit_palette(name,body,equipped,spec):
    skin_tints={"Anaya":(.72,.48,.30),"Kabir":(.58,.35,.22),"Nani":(.70,.44,.29)}
    tint_materials(body,skin_tints.get(name,(.7,.44,.28)),.80)
    hair=equipped[spec["hair"]]
    tint_materials(hair,(.08,.045,.025) if name!="Nani" else (.68,.70,.72),.90,True)
    for asset in ("eyebrow001.mhclo","eyelashes01.mhclo"):
        tint_materials(equipped[asset],(.13,.075,.04) if name!="Nani" else (.35,.36,.38),.78)
    outfit=equipped[spec["clothes"]]
    top=fabric(name+" woven tunic",spec["outfit"])
    lower=fabric(name+" coordinated lower garment",{"Anaya":(.91,.54,.08),"Kabir":(.055,.14,.31),"Nani":(.20,.095,.15)}.get(name,(.11,.13,.16)))
    outfit.data.materials.clear();outfit.data.materials.append(top);outfit.data.materials.append(lower)
    zs=[v.co.z for v in outfit.data.vertices];split=min(zs)+(max(zs)-min(zs))*.54
    for poly in outfit.data.polygons:
        poly.material_index=0 if poly.center.z>split else 1

def make_character(name,root,position=(0,0,0),profile=None):
    H=service("mpfb.services.humanservice","HumanService")
    T=service("mpfb.services.targetservice","TargetService")
    F=service("mpfb.services.faceservice","FaceService")
    spec=profile or PROFILES[name]
    m=T.get_default_macro_info_dict()
    for k in ("gender","age","weight","height"): m[k]=spec[k]
    m["race"]={"asian":.55,"african":.30,"caucasian":.15}
    body=H.create_human(macro_detail_dict=m)
    body.name=name+".body"
    H.set_character_skin(locate(root,spec["skin"]),body,skin_type="MAKESKIN")
    rig=H.add_builtin_rig(body,"game_engine")
    if rig is None or rig.type!="ARMATURE" or len(rig.pose.bones)<30:
        raise RuntimeError("Human rig creation failed")
    rig.name=name+".rig"
    assets=[("high-poly.mhclo","Eyes"),("eyebrow001.mhclo","Eyebrows"),
            ("eyelashes01.mhclo","Eyelashes"),("tongue01.mhclo","Tongue"),
            ("teeth_base.mhclo","Teeth"),(spec["hair"],"Hair"),
            (spec["clothes"],"Clothes"),("shoes01.mhclo","Clothes")]
    equipped={}
    for filename,kind in assets:
        obj=H.add_mhclo_asset(locate(root,filename),body,asset_type=kind,material_type="MAKESKIN",
                             subdiv_levels=1 if kind in ("Hair","Clothes") else 0)
        if obj is None:raise RuntimeError("Required asset did not attach: "+filename)
        equipped[filename]=obj
    # Retain a textured wardrobe, Tint existing garment with a cloth material only
    # when no texture is present, to avoid erasing baked detail or alpha masks.
    outfit=equipped[spec["clothes"]]
    for mat in outfit.data.materials:
        if mat and mat.use_nodes:
            for node in mat.node_tree.nodes:
                if node.type=="BSDF_PRINCIPLED":
                    node.inputs["Roughness"].default_value=.72
                    if not node.inputs["Base Color"].is_linked:
                        node.inputs["Base Color"].default_value=(*spec["outfit"],1)
    fit_palette(name,body,equipped,spec)
    sub=body.modifiers.new("Smooth human surface","SUBSURF");sub.levels=1;sub.render_levels=1
    # Actual ARKit facial morphs, not spheres that simulate a moving mouth.
    F.set_expression(body,{"mouthSmileLeft":.65,"mouthSmileRight":.65,"browInnerUp":.18,"eyeBlinkLeft":.15,"eyeBlinkRight":.15,"jawOpen":.10})
    if not body.data.shape_keys or not any("mouthSmileLeft" in k.name for k in body.data.shape_keys.key_blocks):
        raise RuntimeError("Face-unit pack did not produce smile morph")
    rig.location=position
    bpy.context.view_layer.update()
    return {"rig":rig,"body":body,"assets":equipped,"face":F}
def aim_bone(rig,bone_name,direction,frame):
    """Aim a bone relative to its rest orientation, creating a keyframe."""
    bone=rig.pose.bones[bone_name]
    rest=bone.bone.matrix_local.to_quaternion()
    orig=bone.bone.tail_local-bone.bone.head_local
    world_delta=orig.normalized().rotation_difference(Vector(direction).normalized())
    bone.rotation_mode="QUATERNION"
    bone.rotation_quaternion=rest.inverted() @ world_delta @ rest
    bone.keyframe_insert(data_path="rotation_quaternion",frame=frame)
def face_key(char,values,frame):
    char["face"].set_expression(char["body"],values)
    for block in char["body"].data.shape_keys.key_blocks:
        if any(name in block.name for name in values):
            block.keyframe_insert(data_path="value",frame=frame)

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
 "Anaya": dict(gender=0.12,age=0.31,weight=0.38,height=0.30,skin="young_asian_female.mhmat",hair="braid01.mhclo",clothes="female_casualsuit01.mhclo",outfit=(.80,.12,.18)),
 "Kabir": dict(gender=0.88,age=0.32,weight=0.48,height=0.33,skin="young_asian_male.mhmat",hair="short02.mhclo",clothes="male_casualsuit01.mhclo",outfit=(.09,.30,.58)),
 "Nani": dict(gender=0.06,age=0.88,weight=0.60,height=0.43,skin="old_asian_female.mhmat",hair="bob01.mhclo",clothes="female_casualsuit02.mhclo",outfit=(.08,.40,.26)),
}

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

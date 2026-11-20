"""RATAZANA — roupas dos ratos novos (Tools/Blender/garment_new.py): SK_GarmentNew_<Item>_<Rato>.

Duas execuções: RAT_GN_STEP vazio (texturas + malhas, esqueleto dos ratos novos) e RAT_GN_STEP=materials.
"""
import os
import unreal

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
SA = r"C:\Users\Chris\Documents\GitHub\ratucho\SourceArt"
DST = "/Game/Ratucho/Characters/RatNew/Garments"
TEX = DST + "/Textures"


def log(m):
    unreal.log("[GarmentNew] " + m)


def import_all():
    src = os.path.join(SA, "Textures", "Characters", "RatNew", "Garments")
    tasks = []
    for f in sorted(os.listdir(src)):
        if f.lower().endswith(".png"):
            t = unreal.AssetImportTask(); t.filename = os.path.join(src, f); t.destination_path = TEX
            t.destination_name = os.path.splitext(f)[0]; t.replace_existing = True; t.automated = True; t.save = True
            tasks.append(t)
    AT.import_asset_tasks(tasks)
    for t in tasks:
        tx = unreal.load_asset(TEX + "/" + t.destination_name)
        if tx:
            tx.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_CHARACTER)
            tx.set_editor_property("max_texture_size", 2048)
            EAL.save_loaded_asset(tx)
    skel = unreal.load_asset("/Game/Ratucho/Characters/RatNew/SK_RatNew_Pedrinho").get_editor_property("skeleton")
    fdir = os.path.join(SA, "Export", "FBX", "Characters", "RatNew", "Garments")
    mt = []
    for f in sorted(os.listdir(fdir)):
        if not f.lower().endswith(".fbx"):
            continue
        ui = unreal.FbxImportUI()
        ui.set_editor_property("import_mesh", True); ui.set_editor_property("import_materials", False)
        ui.set_editor_property("import_textures", False); ui.set_editor_property("import_animations", False)
        ui.set_editor_property("import_as_skeletal", True)
        ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_SKELETAL_MESH)
        ui.set_editor_property("create_physics_asset", False); ui.set_editor_property("skeleton", skel)
        sk = ui.get_editor_property("skeletal_mesh_import_data")
        sk.set_editor_property("import_morph_targets", False); sk.set_editor_property("convert_scene", True)
        t = unreal.AssetImportTask(); t.filename = os.path.join(fdir, f); t.destination_path = DST
        t.destination_name = os.path.splitext(f)[0]; t.replace_existing = True; t.automated = True; t.save = True; t.options = ui
        mt.append(t)
    AT.import_asset_tasks(mt)
    log("texturas %d, roupas %d" % (len(tasks), len(mt)))


def materials():
    parent = unreal.load_asset("/Game/Ratucho/Materials/Master/M_TripoPBR")
    n = 0
    for a in EAL.list_assets(DST, recursive=False):
        name = a.split(".")[0].split("/")[-1]
        if not name.startswith("SK_GarmentNew_"):
            continue
        item = name[len("SK_GarmentNew_"):].rsplit("_", 1)[0]
        mpath = DST + "/MI_GarmentNew_" + item
        mi = unreal.load_asset(mpath) if EAL.does_asset_exist(mpath) else AT.create_asset("MI_GarmentNew_" + item, DST, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(mi, parent)
        MEL.set_material_instance_texture_parameter_value(mi, "BaseColor", unreal.load_asset("%s/T_GarmentNew_%s_D" % (TEX, item)))
        MEL.set_material_instance_scalar_parameter_value(mi, "RoughnessScale", 1.0)
        EAL.save_loaded_asset(mi)
        m = unreal.load_asset(DST + "/" + name)
        m.set_editor_property("materials", [unreal.SkeletalMaterial(material_interface=mi, material_slot_name=s.get_editor_property("material_slot_name")) for s in m.get_editor_property("materials")])
        EAL.save_loaded_asset(m, only_if_is_dirty=False); n += 1
    log("materiais em %d roupas" % n)


if os.environ.get("RAT_GN_STEP") == "materials":
    materials()
else:
    import_all()
log("RAT_GN_DONE")

"""RATAZANA — importa os ratos novos (Tools/Blender/rat_model.py): SK_RatNew_<Nome> + texturas + MI.

Rodar em duas execuções (a importação da Interchange termina depois):
  RAT_NEW_STEP vazio      -> texturas + malhas (esqueleto compartilhado: o do primeiro rato)
  RAT_NEW_STEP=materials  -> MI_RatNew_<Nome> (pai M_RatSkin) nas malhas
"""
import os
import unreal

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
SA = r"C:\Users\Chris\Documents\GitHub\ratucho\SourceArt"
DST = "/Game/Ratucho/Characters/RatNew"
TEX = DST + "/Textures"
NAMES = ("Pedrinho", "Nina", "Juno")


def log(m):
    unreal.log("[RatNew] " + m)


def import_textures():
    src = os.path.join(SA, "Textures", "Characters", "RatNew")
    tasks = []
    for f in sorted(os.listdir(src)):
        if f.lower().endswith(".png"):
            t = unreal.AssetImportTask()
            t.filename = os.path.join(src, f); t.destination_path = TEX; t.destination_name = os.path.splitext(f)[0].replace("T_", "T_RatNew_", 1)
            t.replace_existing = True; t.automated = True; t.save = True
            tasks.append(t)
    AT.import_asset_tasks(tasks)
    for t in tasks:
        tx = unreal.load_asset(TEX + "/" + t.destination_name)
        if not tx:
            continue
        if t.destination_name.endswith("_N"):
            tx.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP); tx.set_editor_property("srgb", False)
        elif t.destination_name.endswith("_RM"):
            tx.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS); tx.set_editor_property("srgb", False)
        tx.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_CHARACTER)
        tx.set_editor_property("max_texture_size", 2048)
        EAL.save_loaded_asset(tx)
    log("texturas %d" % len(tasks))


def import_meshes():
    skel = None
    for n in NAMES:
        ui = unreal.FbxImportUI()
        ui.set_editor_property("import_mesh", True); ui.set_editor_property("import_materials", False)
        ui.set_editor_property("import_textures", False); ui.set_editor_property("import_animations", False)
        ui.set_editor_property("import_as_skeletal", True)
        ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_SKELETAL_MESH)
        ui.set_editor_property("create_physics_asset", False)
        if skel:
            ui.set_editor_property("skeleton", skel)
        sk = ui.get_editor_property("skeletal_mesh_import_data")
        sk.set_editor_property("import_morph_targets", False); sk.set_editor_property("convert_scene", True)
        t = unreal.AssetImportTask()
        t.filename = os.path.join(SA, "Export", "FBX", "Characters", "RatNew", "SK_RatNew_%s.fbx" % n)
        t.destination_path = DST; t.destination_name = "SK_RatNew_" + n
        t.replace_existing = True; t.automated = True; t.save = True; t.options = ui
        AT.import_asset_tasks([t])
        m = unreal.load_asset(DST + "/SK_RatNew_" + n)
        if m and not skel:
            skel = m.get_editor_property("skeleton")
        log("SK_RatNew_%s %s (esqueleto %s)" % (n, "ok" if m else "FALHOU", skel.get_name() if skel else "-"))


def materials():
    parent = unreal.load_asset("/Game/Ratucho/Materials/Master/M_RatSkin")
    for n in NAMES:
        path = DST + "/MI_RatNew_" + n
        mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else AT.create_asset("MI_RatNew_" + n, DST, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(mi, parent)
        for p, suf in (("BaseColor", "D"), ("Normal", "N"), ("RM", "RM")):
            MEL.set_material_instance_texture_parameter_value(mi, p, unreal.load_asset("%s/T_RatNew_%s_%s" % (TEX, n, suf)))
        EAL.save_loaded_asset(mi)
        m = unreal.load_asset(DST + "/SK_RatNew_" + n)
        mats = [unreal.SkeletalMaterial(material_interface=mi, material_slot_name=s.get_editor_property("material_slot_name")) for s in m.get_editor_property("materials")]
        m.set_editor_property("materials", mats)
        EAL.save_loaded_asset(m, only_if_is_dirty=False)
        log("MI_RatNew_%s ligado (%d slots)" % (n, len(mats)))


if os.environ.get("RAT_NEW_STEP") == "materials":
    materials()
else:
    import_textures()
    import_meshes()
log("RAT_NEW_DONE")

"""RATAZANA — ratos finais (Tools/Blender/rat_tripo.py): SK_RatHQ_<Nome> + texturas 2K + MI.

Duas execuções (a importação termina depois):
  RAT_HQ_STEP vazio      -> texturas + malhas (esqueleto compartilhado: o do Pedrinho)
  RAT_HQ_STEP=materials  -> MI_RatHQ_<Nome> (pai M_RatSkin) nas malhas
"""
import os
import unreal

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
SA = r"C:\Users\Chris\Documents\GitHub\ratucho\SourceArt"
DST = "/Game/Ratucho/Characters/RatHQ"
TEX = DST + "/Textures"
NAMES = ("Pedrinho", "Nina", "Juno")
TINT = {"Pedrinho": unreal.LinearColor(0.78, 0.72, 0.7, 1), "Nina": unreal.LinearColor(0.8, 0.76, 0.72, 1), "Juno": unreal.LinearColor(0.68, 0.66, 0.66, 1)}


def log(m):
    unreal.log("[RatHQ] " + m)


def import_textures():
    src = os.path.join(SA, "Textures", "Characters", "RatHQ")
    tasks = []
    for f in sorted(os.listdir(src)):
        if f.lower().endswith(".png") and f.startswith("T_RatHQ_"):
            t = unreal.AssetImportTask()
            t.filename = os.path.join(src, f); t.destination_path = TEX; t.destination_name = os.path.splitext(f)[0]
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
        t.filename = os.path.join(SA, "Export", "FBX", "Characters", "RatHQ", "SK_RatHQ_%s.fbx" % n)
        t.destination_path = DST; t.destination_name = "SK_RatHQ_" + n
        t.replace_existing = True; t.automated = True; t.save = True; t.options = ui
        AT.import_asset_tasks([t])
        m = unreal.load_asset(DST + "/SK_RatHQ_" + n)
        if m and not skel:
            skel = m.get_editor_property("skeleton")
        log("SK_RatHQ_%s %s (esqueleto %s)" % (n, "ok" if m else "FALHOU", skel.get_name() if skel else "-"))


def materials():
    parent = unreal.load_asset("/Game/Ratucho/Materials/Master/M_RatSkin")
    for n in NAMES:
        path = DST + "/MI_RatHQ_" + n
        mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else AT.create_asset("MI_RatHQ_" + n, DST, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(mi, parent)
        for p, suf in (("BaseColor", "D"), ("Normal", "N"), ("RM", "RM")):
            MEL.set_material_instance_texture_parameter_value(mi, p, unreal.load_asset("%s/T_RatHQ_%s_%s" % (TEX, n, suf)))
        # o albedo do Tripo é bem claro: com a luz do jogo o laranja "estourava" para amarelo
        MEL.set_material_instance_vector_parameter_value(mi, "Tint", TINT.get(n, unreal.LinearColor(0.8, 0.8, 0.8, 1)))
        EAL.save_loaded_asset(mi)
        m = unreal.load_asset(DST + "/SK_RatHQ_" + n)
        mats = [unreal.SkeletalMaterial(material_interface=mi, material_slot_name=s.get_editor_property("material_slot_name")) for s in m.get_editor_property("materials")]
        m.set_editor_property("materials", mats)
        EAL.save_loaded_asset(m, only_if_is_dirty=False)
        log("MI_RatHQ_%s ligado (%d slots)" % (n, len(mats)))


if os.environ.get("RAT_HQ_STEP") == "materials":
    materials()
else:
    import_textures()
    import_meshes()
log("RAT_HQ_DONE")

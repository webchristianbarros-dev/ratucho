"""RATAZANA — roupas de corpo pintadas na textura do rato: importa T_Cloth_<Item>_<Rato> e cria o material
M_RatSkin (cópia do M_TripoPBR com duas camadas por cima do pelo: BottomTex e depois TopTex, alfa = onde cobre).
Os MI dos 3 ratos passam a usar o M_RatSkin; no jogo o RatCharacter troca TopTex/BottomTex conforme a roupa."""
import os
import unreal

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
SRC = r"C:\Users\Chris\Documents\GitHub\ratucho\SourceArt\Textures\Ratazana\Clothes"
DST = "/Game/Ratucho/Characters/Ratazana/Clothes"
MASTER = "/Game/Ratucho/Materials/Master"


def log(m):
    unreal.log("[RatuchoCloth] " + m)


def import_textures():
    tasks = []
    for f in sorted(os.listdir(SRC)):
        if not f.lower().endswith(".png") or f.endswith("_D.png"):
            continue
        t = unreal.AssetImportTask()
        t.filename = os.path.join(SRC, f); t.destination_path = DST; t.destination_name = os.path.splitext(f)[0]
        t.replace_existing = True; t.automated = True; t.save = False
        tasks.append(t)
    AT.import_asset_tasks(tasks)
    n = 0
    for t in tasks:
        tex = unreal.load_asset(DST + "/" + t.destination_name)
        if tex:
            tex.set_editor_property("srgb", True)
            tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_DEFAULT)
            tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_CHARACTER)
            EAL.save_loaded_asset(tex); n += 1
    log("texturas %d" % n)


def make_master():
    path = MASTER + "/M_RatSkin"
    if not EAL.does_asset_exist(path):
        EAL.duplicate_asset(MASTER + "/M_TripoPBR", path)
    mat = unreal.load_asset(path)
    if MEL.get_material_property_input_node(mat, unreal.MaterialProperty.MP_BASE_COLOR).get_class().get_name() == "MaterialExpressionLinearInterpolate":
        log("M_RatSkin já tem as camadas")
        return mat
    base = MEL.get_material_property_input_node(mat, unreal.MaterialProperty.MP_BASE_COLOR)
    none = unreal.load_asset(DST + "/T_Cloth_None")
    def tex_param(name, y):
        n = MEL.create_material_expression(mat, unreal.MaterialExpressionTextureSampleParameter2D, -700, y)
        n.set_editor_property("parameter_name", name); n.set_editor_property("texture", none)
        n.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
        return n
    bot = tex_param("BottomTex", 500); top = tex_param("TopTex", 750)
    l1 = MEL.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -350, 450)
    MEL.connect_material_expressions(base, "", l1, "A"); MEL.connect_material_expressions(bot, "RGB", l1, "B"); MEL.connect_material_expressions(bot, "A", l1, "Alpha")
    l2 = MEL.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -200, 600)
    MEL.connect_material_expressions(l1, "", l2, "A"); MEL.connect_material_expressions(top, "RGB", l2, "B"); MEL.connect_material_expressions(top, "A", l2, "Alpha")
    MEL.connect_material_property(l2, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    log("M_RatSkin criado")
    return mat


def reparent(mat):
    for n in ("Pedrinho", "Nina", "Juno"):
        mi = unreal.load_asset("/Game/Ratucho/Materials/Tripo/MI_%s" % n)
        if mi:
            MEL.set_material_instance_parent(mi, mat)
            EAL.save_loaded_asset(mi, only_if_is_dirty=False)
            log("MI_%s -> M_RatSkin" % n)


import_textures()
reparent(make_master())
log("RATAZANA_CLOTH_DONE")

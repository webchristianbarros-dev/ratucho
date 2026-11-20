"""RATAZANA — roupas de corpo. Rodar em 2 execuções: RAT_CLOTH_STEP vazio (importa), depois RAT_CLOTH_STEP=materials. Reimportar por cima de uma roupa 3D mantém os dados antigos: para refazer, importe com outro nome.
Antes: roupas pintadas na textura do rato: importa T_Cloth_<Item>_<Rato> e cria o material
M_RatSkin (cópia do M_TripoPBR com duas camadas por cima do pelo: BottomTex e depois TopTex, alfa = onde cobre).
Os MI dos 3 ratos passam a usar o M_RatSkin; no jogo o RatCharacter troca TopTex/BottomTex conforme a roupa."""
import os
import unreal

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
SRC = r"C:\Users\Chris\Documents\GitHub\ratucho\SourceArt\Textures\Ratazana\Clothes"
DST = "/Game/Ratucho/Characters/Ratazana/Clothes"
GDST = "/Game/Ratucho/Characters/Ratazana/Garments"   # roupas 3D (SK_Garment_<Item>_<Rato>)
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


def import_meshes():
    """Roupas 3D vestidas (SK_Cloth_<Item>_<Rato>.fbx, do cloth_ratazana.build_fitted): esqueleto compartilhado dos
    ratos e o material da folha de roupas (MI_Roupas)."""
    fdir = os.path.normpath(os.path.join(SRC, "..", "..", "..", "Export", "FBX", "Ratazana", "Clothes"))
    skel = unreal.load_asset("/Game/Ratucho/Characters/Ratazana/SK_Pedrinho").get_editor_property("skeleton")
    mi = unreal.load_asset("/Game/Ratucho/Materials/Tripo/MI_Roupas")
    tasks = []
    for f in sorted(os.listdir(fdir)):
        if not (f.startswith("SK_Cloth_") and f.lower().endswith(".fbx")):
            continue
        ui = unreal.FbxImportUI()
        ui.set_editor_property("import_mesh", True); ui.set_editor_property("import_materials", False)
        ui.set_editor_property("import_textures", False); ui.set_editor_property("import_animations", False)
        ui.set_editor_property("import_as_skeletal", True)
        ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_SKELETAL_MESH)
        ui.set_editor_property("create_physics_asset", False)
        ui.set_editor_property("skeleton", skel)
        sk = ui.get_editor_property("skeletal_mesh_import_data")
        sk.set_editor_property("import_morph_targets", False); sk.set_editor_property("convert_scene", True)
        t = unreal.AssetImportTask()
        t.filename = os.path.join(fdir, f); t.destination_path = GDST; t.destination_name = os.path.splitext(f)[0].replace("SK_Cloth_", "SK_Garment_")
        t.replace_existing = True; t.automated = True; t.save = True; t.options = ui
        tasks.append(t)
    AT.import_asset_tasks(tasks)
    log("roupas 3D importadas: %d (o material vai numa segunda execução: set_cloth_materials)" % len(tasks))


def set_cloth_materials(names=None, mi=None):
    """Material da folha nas roupas 3D (rodar depois da importação: a Interchange termina a importação depois)."""
    mi = mi or unreal.load_asset("/Game/Ratucho/Materials/Tripo/MI_Roupas")
    if names is None:
        names = [a.split(".")[0].split("/")[-1] for a in EAL.list_assets(GDST, recursive=False) if "/SK_Garment_" in a]
    n = 0
    for name in names:
        m = unreal.load_asset(GDST + "/" + name)
        if not m:
            log("FALHOU " + name)
            continue
        if mi:
            old = m.get_editor_property("materials")
            mats = []
            for s in old:
                mats.append(unreal.SkeletalMaterial(material_interface=mi, material_slot_name=s.get_editor_property("material_slot_name")))
            m.modify()
            m.set_editor_property("materials", mats)
        EAL.save_loaded_asset(m, only_if_is_dirty=False); n += 1
    log("roupas 3D %d (material %s)" % (n, mi.get_name() if mi else "-"))


import os as _os
if _os.environ.get("RAT_CLOTH_STEP") == "materials":
    set_cloth_materials()
elif _os.environ.get("RAT_CLOTH_STEP") == "textures":
    import_textures()
else:
    import_textures()
    reparent(make_master())
    import_meshes()
log("RATAZANA_CLOTH_DONE")

"""RATAZANA — texturas de superfície da cozinha (geradas por Tools/Blender/surfaces_ratazana.py).

1. M_RatWorld ganha "RoughTex" (G = rugosidade) multiplicando o "Roughness" — o padrão é branco, então os
   materiais que já existem ficam iguais.
2. Importa T_RZ_FloorTile2_D/_N/_RM e liga no MI_RZ_FloorTile (piso da cozinha).
3. Reimporta os T_RZ_<Peça>_RM dos móveis (antes eram uma cor lisa) por cima dos que já existem.
"""
import os
import unreal

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
SRC = r"C:\Users\Chris\Documents\GitHub\ratucho\SourceArt\Textures\Ratazana\Kitchen"
TEX = "/Game/Ratucho/Assets/Ratazana/Kitchen/Textures"


def log(m):
    unreal.log("[RatSurf] " + m)


def add_rough_tex():
    m = unreal.load_asset("/Game/Ratucho/Materials/Master/M_RatWorld")
    rough = MEL.get_material_property_input_node(m, unreal.MaterialProperty.MP_ROUGHNESS)
    if rough and rough.get_class().get_name() == "MaterialExpressionMultiply":
        log("M_RatWorld já tem RoughTex")
        return
    base = MEL.get_material_property_input_node(m, unreal.MaterialProperty.MP_BASE_COLOR)   # Multiply(BaseTex, Tint)
    # acha a amostra BaseTex para reaproveitar as mesmas UVs (projeção pelo mundo)
    tex_base = None
    for e in MEL.get_inputs_for_material_expression(m, base):
        if e and e.get_class().get_name() == "MaterialExpressionTextureSampleParameter2D":
            tex_base = e
    uv = MEL.get_inputs_for_material_expression(m, tex_base)[0] if tex_base else None
    white = unreal.load_asset("/Engine/EngineResources/WhiteSquareTexture")
    rt = MEL.create_material_expression(m, unreal.MaterialExpressionTextureSampleParameter2D, -450, 700)
    rt.set_editor_property("parameter_name", "RoughTex")
    rt.set_editor_property("texture", white)
    rt.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
    if uv:
        MEL.connect_material_expressions(uv, "", rt, "UVs")
    mul = MEL.create_material_expression(m, unreal.MaterialExpressionMultiply, -150, 700)
    MEL.connect_material_expressions(rt, "G", mul, "A")
    MEL.connect_material_expressions(rough, "", mul, "B")
    MEL.connect_material_property(mul, "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    log("M_RatWorld: RoughTex ligado (uv=%s)" % (uv.get_class().get_name() if uv else None))


def import_tex(files):
    tasks = []
    for f in files:
        t = unreal.AssetImportTask()
        t.filename = os.path.join(SRC, f); t.destination_path = TEX; t.destination_name = os.path.splitext(f)[0]
        t.replace_existing = True; t.automated = True; t.save = True
        tasks.append(t)
    AT.import_asset_tasks(tasks)
    n = 0
    for f in files:
        name = os.path.splitext(f)[0]
        tx = unreal.load_asset(TEX + "/" + name)
        if not tx:
            log("faltou " + name); continue
        if name.endswith("_N"):
            tx.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP); tx.set_editor_property("srgb", False)
        elif name.endswith("_RM"):
            tx.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS); tx.set_editor_property("srgb", False)
        tx.set_editor_property("max_texture_size", 2048 if "FloorTile2" in name else 1024)
        EAL.save_loaded_asset(tx); n += 1
    log("texturas %d" % n)


def floor():
    import_tex(["T_RZ_FloorTile2_D.png", "T_RZ_FloorTile2_N.png", "T_RZ_FloorTile2_RM.png"])
    mi = unreal.load_asset("/Game/Ratucho/Materials/Instances/MI_RZ_FloorTile")
    MEL.set_material_instance_texture_parameter_value(mi, "BaseTex", unreal.load_asset(TEX + "/T_RZ_FloorTile2_D"))
    MEL.set_material_instance_texture_parameter_value(mi, "NormalTex", unreal.load_asset(TEX + "/T_RZ_FloorTile2_N"))
    MEL.set_material_instance_texture_parameter_value(mi, "RoughTex", unreal.load_asset(TEX + "/T_RZ_FloorTile2_RM"))
    MEL.set_material_instance_scalar_parameter_value(mi, "Roughness", 1.0)
    MEL.set_material_instance_scalar_parameter_value(mi, "Specular", 0.5)
    EAL.save_loaded_asset(mi)
    log("piso novo no MI_RZ_FloorTile")


def props_rm():
    files = [f for f in sorted(os.listdir(SRC)) if f.endswith("_RM.png") and "FloorTile2" not in f]
    import_tex(files)


step = os.environ.get("RAT_SURF_STEP", "all")
if step in ("all", "material"):
    add_rough_tex()
if step in ("all", "floor"):
    floor()
if step in ("all", "props"):
    props_rm()
log("RAT_SURF_DONE")

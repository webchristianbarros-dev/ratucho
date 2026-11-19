"""Importa as texturas de interface (retratos, logo) e cria o material do facho de luz do queijo."""
import os
import unreal

ROOT = r"C:\Users\Chris\Documents\GitHub\ratucho"
SRC = os.path.join(ROOT, "SourceArt", "Textures", "UI")
DST = "/Game/Ratucho/UI/Textures"
FX = "/Game/Ratucho/Materials/FX"
EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()


def log(m):
    unreal.log("[RatuchoUI] " + m)


def import_textures():
    tasks = []
    for f in sorted(os.listdir(SRC)):
        if f.lower().endswith(".png") and not f.startswith("_"):
            t = unreal.AssetImportTask()
            t.filename = os.path.join(SRC, f)
            t.destination_path = DST
            t.destination_name = os.path.splitext(f)[0]
            t.replace_existing = True
            t.automated = True
            t.save = False
            tasks.append(t)
    AT.import_asset_tasks(tasks)
    for t in tasks:
        tex = unreal.load_asset(DST + "/" + t.destination_name)
        if not tex:
            log("falhou " + t.filename)
            continue
        big = t.destination_name.startswith(("T_M_Background", "T_M_Layer_", "T_M_Rat_", "T_M_Grid", "T_M_Board", "T_M_Pedestal"))
        # imagens grandes do menu comprimidas (com alfa); ícones e HUD sem compressão (nitidez)
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_DEFAULT if big else unreal.TextureCompressionSettings.TC_EDITOR_ICON)
        tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
        tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
        tex.set_editor_property("srgb", True)
        EAL.save_loaded_asset(tex)
        log("textura " + t.destination_name)


def make_beam():
    """Facho vertical aditivo: cor * intensidade * (1 - V)^2 * borda suave (fresnel invertido)."""
    path = FX + "/M_CheeseBeam"
    if EAL.does_asset_exist(path):
        log("M_CheeseBeam já existe")
        return
    mat = AT.create_asset("M_CheeseBeam", FX, unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    col = MEL.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, -900, -200)
    col.set_editor_property("parameter_name", "Color")
    col.set_editor_property("default_value", unreal.LinearColor(1.0, 0.7, 0.1, 1))
    inten = MEL.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -900, 0)
    inten.set_editor_property("parameter_name", "Intensity")
    inten.set_editor_property("default_value", 3.0)
    uv = MEL.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -1100, 200)
    v = MEL.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -950, 200)
    v.set_editor_property("r", False); v.set_editor_property("g", True)
    MEL.connect_material_expressions(uv, "", v, "")
    inv = MEL.create_material_expression(mat, unreal.MaterialExpressionOneMinus, -800, 200)
    MEL.connect_material_expressions(v, "", inv, "")
    # o cilindro da engine tem V=0 em cima; queremos forte embaixo -> usa V direto
    sq = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -650, 200)
    MEL.connect_material_expressions(v, "", sq, "A"); MEL.connect_material_expressions(v, "", sq, "B")
    fres = MEL.create_material_expression(mat, unreal.MaterialExpressionFresnel, -800, 380)
    fres.set_editor_property("exponent", 1.6)
    soft = MEL.create_material_expression(mat, unreal.MaterialExpressionOneMinus, -650, 380)
    MEL.connect_material_expressions(fres, "", soft, "")
    m1 = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -500, 250)
    MEL.connect_material_expressions(sq, "", m1, "A"); MEL.connect_material_expressions(soft, "", m1, "B")
    m2 = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -500, 0)
    MEL.connect_material_expressions(col, "", m2, "A"); MEL.connect_material_expressions(inten, "", m2, "B")
    m3 = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -300, 100)
    MEL.connect_material_expressions(m2, "", m3, "A"); MEL.connect_material_expressions(m1, "", m3, "B")
    MEL.connect_material_property(m3, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    log("M_CheeseBeam criado")


def make_beam2():
    """v2: degradê pela altura no mundo (forte embaixo, some em cima), independente das UVs do cilindro."""
    path = FX + "/M_CheeseBeam2"
    if EAL.does_asset_exist(path):
        log("M_CheeseBeam2 já existe")
        return
    mat = AT.create_asset("M_CheeseBeam2", FX, unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    E = unreal
    def node(cls, x, y):
        return MEL.create_material_expression(mat, cls, x, y)
    col = node(E.MaterialExpressionVectorParameter, -900, -250)
    col.set_editor_property("parameter_name", "Color"); col.set_editor_property("default_value", unreal.LinearColor(1.0, 0.72, 0.1, 1))
    inten = node(E.MaterialExpressionScalarParameter, -900, -80)
    inten.set_editor_property("parameter_name", "Intensity"); inten.set_editor_property("default_value", 6.0)
    wp = node(E.MaterialExpressionWorldPosition, -1300, 150)
    op = node(E.MaterialExpressionObjectPositionWS, -1300, 260)
    dz = node(E.MaterialExpressionSubtract, -1100, 200)
    MEL.connect_material_expressions(wp, "", dz, "A"); MEL.connect_material_expressions(op, "", dz, "B")
    dzb = node(E.MaterialExpressionComponentMask, -980, 200)
    dzb.set_editor_property("r", False); dzb.set_editor_property("g", False); dzb.set_editor_property("b", True)
    MEL.connect_material_expressions(dz, "", dzb, "")
    ob = node(E.MaterialExpressionObjectBounds, -1300, 380)
    obz = node(E.MaterialExpressionComponentMask, -1100, 380)
    obz.set_editor_property("r", False); obz.set_editor_property("g", False); obz.set_editor_property("b", True)
    MEL.connect_material_expressions(ob, "", obz, "")
    div = node(E.MaterialExpressionDivide, -850, 260)
    MEL.connect_material_expressions(dzb, "", div, "A"); MEL.connect_material_expressions(obz, "", div, "B")
    # t = 0,5 - dz/altura  -> 1 na base, 0 no topo
    sub = node(E.MaterialExpressionOneMinus, -720, 260)
    MEL.connect_material_expressions(div, "", sub, "")
    half = node(E.MaterialExpressionSubtract, -600, 260)
    MEL.connect_material_expressions(sub, "", half, "A"); half.set_editor_property("const_b", 0.5)
    sat = node(E.MaterialExpressionSaturate, -480, 260)
    MEL.connect_material_expressions(half, "", sat, "")
    pw = node(E.MaterialExpressionPower, -360, 260)
    MEL.connect_material_expressions(sat, "", pw, "Base"); pw.set_editor_property("const_exponent", 2.2)
    fres = node(E.MaterialExpressionFresnel, -600, 420)
    fres.set_editor_property("exponent", 1.4)
    soft = node(E.MaterialExpressionOneMinus, -480, 420)
    MEL.connect_material_expressions(fres, "", soft, "")
    m1 = node(E.MaterialExpressionMultiply, -240, 330)
    MEL.connect_material_expressions(pw, "", m1, "A"); MEL.connect_material_expressions(soft, "", m1, "B")
    m2 = node(E.MaterialExpressionMultiply, -500, -150)
    MEL.connect_material_expressions(col, "", m2, "A"); MEL.connect_material_expressions(inten, "", m2, "B")
    m3 = node(E.MaterialExpressionMultiply, -100, 100)
    MEL.connect_material_expressions(m2, "", m3, "A"); MEL.connect_material_expressions(m1, "", m3, "B")
    MEL.connect_material_property(m3, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    log("M_CheeseBeam2 criado")


import_textures()
make_beam()
make_beam2()
log("RATUCHO_UI_DONE")

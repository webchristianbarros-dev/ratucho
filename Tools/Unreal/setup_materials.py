"""
Ratucho — cria materiais-mestre, instâncias e aplica nos assets importados.

Uso: UnrealEditor-Cmd.exe Ratucho.uproject -run=pythonscript -script="Tools/Unreal/setup_materials.py"
Idempotente: recria os mestres só se não existirem; instâncias são atualizadas.
"""
import unreal

ATOOLS = unreal.AssetToolsHelpers.get_asset_tools()
EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
MASTER = "/Game/Ratucho/Materials/Master"
INST = "/Game/Ratucho/Materials/Instances"
TEX = "/Game/Ratucho/Assets/Textures/"
WHITE = unreal.load_asset("/Engine/EngineResources/WhiteSquareTexture.WhiteSquareTexture")
FLAT_N = unreal.load_asset("/Engine/EngineMaterials/FlatNormal.FlatNormal")


def log(m):
    unreal.log("[RatuchoMat] " + m)


def expr(mat, cls, x, y):
    return MEL.create_material_expression(mat, cls, x, y)


def scalar(mat, name, val, x, y):
    e = expr(mat, unreal.MaterialExpressionScalarParameter, x, y)
    e.set_editor_property("parameter_name", name); e.set_editor_property("default_value", val)
    return e


def vector(mat, name, val, x, y):
    e = expr(mat, unreal.MaterialExpressionVectorParameter, x, y)
    e.set_editor_property("parameter_name", name); e.set_editor_property("default_value", unreal.LinearColor(*val))
    return e


def texparam(mat, name, tex, x, y, normal=False):
    e = expr(mat, unreal.MaterialExpressionTextureSampleParameter2D, x, y)
    e.set_editor_property("parameter_name", name); e.set_editor_property("texture", tex)
    if normal:
        e.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    return e


def new_master(name):
    path = MASTER + "/" + name
    if EAL.does_asset_exist(path):
        EAL.delete_asset(path)
    return ATOOLS.create_asset(name, MASTER, unreal.Material, unreal.MaterialFactoryNew())


def build_surface(name, world):
    """BaseTex*Tint, NormalTex, Roughness, Metallic, Emissive. UV por malha (UVScale) ou por mundo (TileSize)."""
    m = new_master(name)
    if world:
        wp = expr(m, unreal.MaterialExpressionWorldPosition, -1600, 0)
        tile = scalar(m, "TileSize", 400.0, -1600, 200)
        div = expr(m, unreal.MaterialExpressionDivide, -1400, 0)
        MEL.connect_material_expressions(wp, "", div, "A"); MEL.connect_material_expressions(tile, "", div, "B")
        def mask(r, g, b, x, y):
            c = expr(m, unreal.MaterialExpressionComponentMask, x, y)
            c.set_editor_property("r", r); c.set_editor_property("g", g); c.set_editor_property("b", b); c.set_editor_property("a", False)
            MEL.connect_material_expressions(div, "", c, "")
            return c
        xy, xz, yz = mask(True, True, False, -1200, -200), mask(True, False, True, -1200, 0), mask(False, True, True, -1200, 200)
        nrm = expr(m, unreal.MaterialExpressionVertexNormalWS, -1400, 400)
        ab = expr(m, unreal.MaterialExpressionAbs, -1250, 400)
        MEL.connect_material_expressions(nrm, "", ab, "")
        nx = expr(m, unreal.MaterialExpressionComponentMask, -1100, 350); nx.set_editor_property("r", True); nx.set_editor_property("g", False); nx.set_editor_property("b", False)
        nz = expr(m, unreal.MaterialExpressionComponentMask, -1100, 450); nz.set_editor_property("r", False); nz.set_editor_property("g", False); nz.set_editor_property("b", True)
        MEL.connect_material_expressions(ab, "", nx, ""); MEL.connect_material_expressions(ab, "", nz, "")
        rx = expr(m, unreal.MaterialExpressionRound, -950, 350); rz = expr(m, unreal.MaterialExpressionRound, -950, 450)
        MEL.connect_material_expressions(nx, "", rx, ""); MEL.connect_material_expressions(nz, "", rz, "")
        l1 = expr(m, unreal.MaterialExpressionLinearInterpolate, -800, 100)
        MEL.connect_material_expressions(xz, "", l1, "A"); MEL.connect_material_expressions(yz, "", l1, "B"); MEL.connect_material_expressions(rx, "", l1, "Alpha")
        uv = expr(m, unreal.MaterialExpressionLinearInterpolate, -650, 0)
        MEL.connect_material_expressions(l1, "", uv, "A"); MEL.connect_material_expressions(xy, "", uv, "B"); MEL.connect_material_expressions(rz, "", uv, "Alpha")
    else:
        tc = expr(m, unreal.MaterialExpressionTextureCoordinate, -900, 0)
        sc = scalar(m, "UVScale", 1.0, -900, 150)
        uv = expr(m, unreal.MaterialExpressionMultiply, -700, 0)
        MEL.connect_material_expressions(tc, "", uv, "A"); MEL.connect_material_expressions(sc, "", uv, "B")

    base = texparam(m, "BaseTex", WHITE, -450, -200)
    nt = texparam(m, "NormalTex", FLAT_N, -450, 250, normal=True)
    MEL.connect_material_expressions(uv, "", base, "UVs"); MEL.connect_material_expressions(uv, "", nt, "UVs")
    tint = vector(m, "Tint", (1, 1, 1, 1), -450, 50)
    col = expr(m, unreal.MaterialExpressionMultiply, -200, -100)
    MEL.connect_material_expressions(base, "RGB", col, "A"); MEL.connect_material_expressions(tint, "", col, "B")
    MEL.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(nt, "RGB", unreal.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(scalar(m, "Roughness", 0.5, -200, 300), "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(scalar(m, "Metallic", 0.0, -200, 400), "", unreal.MaterialProperty.MP_METALLIC)
    MEL.connect_material_property(scalar(m, "Specular", 0.5, -200, 500), "", unreal.MaterialProperty.MP_SPECULAR)
    em = scalar(m, "Emissive", 0.0, -200, 600)
    emul = expr(m, unreal.MaterialExpressionMultiply, 0, 600)
    MEL.connect_material_expressions(col, "", emul, "A"); MEL.connect_material_expressions(em, "", emul, "B")
    MEL.connect_material_property(emul, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.recompile_material(m); EAL.save_loaded_asset(m)
    log("master " + name)
    return m


def build_fur():
    """Pelo: cor por rato (Color) + barriga clara (cor de vértice R) + brilho de borda (fresnel)."""
    m = new_master("M_RatFur")
    col = vector(m, "Color", (0.42, 0.28, 0.19, 1), -900, -200)
    belly = vector(m, "BellyColor", (0.93, 0.82, 0.7, 1), -900, 0)
    vc = expr(m, unreal.MaterialExpressionVertexColor, -900, 200)
    lerp = expr(m, unreal.MaterialExpressionLinearInterpolate, -600, 0)
    MEL.connect_material_expressions(col, "", lerp, "A"); MEL.connect_material_expressions(belly, "", lerp, "B"); MEL.connect_material_expressions(vc, "R", lerp, "Alpha")
    MEL.connect_material_property(lerp, "", unreal.MaterialProperty.MP_BASE_COLOR)
    fr = expr(m, unreal.MaterialExpressionFresnel, -600, 300)
    fr.set_editor_property("exponent", 2.5)
    sheen = scalar(m, "Sheen", 0.45, -600, 450)
    f1 = expr(m, unreal.MaterialExpressionMultiply, -350, 300)
    MEL.connect_material_expressions(fr, "", f1, "A"); MEL.connect_material_expressions(lerp, "", f1, "B")
    f2 = expr(m, unreal.MaterialExpressionMultiply, -150, 350)
    MEL.connect_material_expressions(f1, "", f2, "A"); MEL.connect_material_expressions(sheen, "", f2, "B")
    flash = vector(m, "Flash", (0, 0, 0, 1), -350, 550)   # flash de dano (C++)
    add = expr(m, unreal.MaterialExpressionAdd, 0, 400)
    MEL.connect_material_expressions(f2, "", add, "A"); MEL.connect_material_expressions(flash, "", add, "B")
    MEL.connect_material_property(add, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.connect_material_property(scalar(m, "Roughness", 0.85, -150, 150), "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(scalar(m, "Specular", 0.3, -150, 250), "", unreal.MaterialProperty.MP_SPECULAR)
    MEL.recompile_material(m); EAL.save_loaded_asset(m)
    log("master M_RatFur")
    return m


def mi(name, parent, tint=(1, 1, 1), tex=None, ntex=None, rough=0.5, metal=0.0, emis=0.0, scale=None, tile=None, spec=None):
    path = INST + "/" + name
    inst = unreal.load_asset(path) if EAL.does_asset_exist(path) else ATOOLS.create_asset(name, INST, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(inst, parent)
    MEL.clear_all_material_instance_parameters(inst)
    MEL.set_material_instance_vector_parameter_value(inst, "Tint", unreal.LinearColor(tint[0], tint[1], tint[2], 1))
    if tex:
        MEL.set_material_instance_texture_parameter_value(inst, "BaseTex", unreal.load_asset(TEX + tex))
    if ntex:
        MEL.set_material_instance_texture_parameter_value(inst, "NormalTex", unreal.load_asset(TEX + ntex))
    MEL.set_material_instance_scalar_parameter_value(inst, "Roughness", rough)
    MEL.set_material_instance_scalar_parameter_value(inst, "Metallic", metal)
    MEL.set_material_instance_scalar_parameter_value(inst, "Emissive", emis)
    if spec is not None:
        MEL.set_material_instance_scalar_parameter_value(inst, "Specular", spec)
    if scale is not None:
        MEL.set_material_instance_scalar_parameter_value(inst, "UVScale", scale)
    if tile is not None:
        MEL.set_material_instance_scalar_parameter_value(inst, "TileSize", tile)
    EAL.save_loaded_asset(inst)
    return inst


def main():
    prop = build_surface("M_RatProp", world=False)
    world = build_surface("M_RatWorld", world=True)
    fur = build_fur()

    # ---- Superfícies do mapa (projeção por mundo) ----
    lib = {
        "MI_W_FloorTile": mi("MI_W_FloorTile", world, (1, 1, 1), "T_FloorTile_D", "T_FloorTile_N", rough=0.1, tile=230.0, spec=0.85),
        "MI_W_Plaster": mi("MI_W_Plaster", world, (1, 1, 1), "T_Plaster_D", None, rough=0.85, tile=500.0),
        "MI_W_Marble": mi("MI_W_Marble", world, (1, 1, 1), "T_Marble_D", None, rough=0.2, tile=700.0),
    }
    # ---- Props (UV da malha) — nomes = materiais do Blender ----
    K = {
        "M_CabinetPaint": dict(tint=(0.42, 0.7, 0.68), rough=0.4), "M_Marble": dict(tint=(1, 1, 1), tex="T_Marble_D", rough=0.2, scale=0.6),
        "M_Subway": dict(tint=(1, 1, 1), tex="T_Subway_D", ntex="T_Subway_N", rough=0.15, scale=2.0, spec=0.7),
        "M_BrushedMetal": dict(tint=(0.8, 0.8, 0.83), rough=0.28, metal=1.0), "M_Brass": dict(tint=(0.9, 0.68, 0.32), rough=0.3, metal=1.0),
        "M_FridgeWhite": dict(tint=(0.95, 0.95, 0.96), rough=0.18, spec=0.7), "M_DarkRubber": dict(tint=(0.07, 0.07, 0.08), rough=0.6),
        "M_Wood": dict(tint=(1, 1, 1), tex="T_Wood_D", ntex="T_Wood_N", rough=0.4, scale=1.6), "M_WoodLight": dict(tint=(1.35, 1.3, 1.25), tex="T_Wood_D", ntex="T_Wood_N", rough=0.45, scale=1.6),
        "M_ChairPaint": dict(tint=(0.8, 0.45, 0.26), rough=0.45), "M_Cardboard": dict(tint=(1, 1, 1), tex="T_Cardboard_D", rough=0.9),
        "M_CanLabel": dict(tint=(1, 1, 1), tex="T_CanLabel_D", rough=0.35), "M_Cereal": dict(tint=(1, 1, 1), tex="T_Cereal_D", rough=0.6),
        "M_Glass": dict(tint=(0.7, 0.88, 0.85), rough=0.05, spec=0.9), "M_GreenGlass": dict(tint=(0.18, 0.55, 0.25), rough=0.06, spec=0.9),
        "M_Ceramic": dict(tint=(0.97, 0.96, 0.93), rough=0.12, spec=0.7), "M_RedCeramic": dict(tint=(0.85, 0.2, 0.15), rough=0.18),
        "M_Tomato": dict(tint=(0.92, 0.16, 0.07), rough=0.2), "M_Leaf": dict(tint=(0.25, 0.58, 0.2), rough=0.5),
        "M_Terracotta": dict(tint=(0.78, 0.38, 0.22), rough=0.75), "M_Book": dict(tint=(0.2, 0.45, 0.35), rough=0.6),
        "M_WindowFrame": dict(tint=(0.96, 0.94, 0.9), rough=0.35), "M_WindowGlow": dict(tint=(1.0, 0.95, 0.85), rough=0.5, emis=12.0),
        "M_Pan": dict(tint=(0.12, 0.12, 0.13), rough=0.3, metal=0.8), "M_CopperPan": dict(tint=(0.9, 0.48, 0.28), rough=0.22, metal=1.0),
        "M_LampShade": dict(tint=(0.98, 0.86, 0.6), rough=0.5, emis=1.2), "M_Crumb": dict(tint=(0.86, 0.62, 0.3), rough=0.85),
        # rato e equipamentos
        "M_RatSkin": dict(tint=(0.95, 0.58, 0.6), rough=0.5), "M_RatEye": dict(tint=(0.02, 0.015, 0.015), rough=0.05, spec=1.0),
        "M_RatWhite": dict(tint=(0.97, 0.95, 0.9), rough=0.25), "M_RatGear": dict(tint=(0.38, 0.44, 0.24), rough=0.75),
        "M_RatGearDark": dict(tint=(0.22, 0.14, 0.08), rough=0.6), "M_RatMetal": dict(tint=(0.88, 0.7, 0.32), rough=0.3, metal=1.0),
        "M_BlasterGreen": dict(tint=(0.38, 0.98, 0.18), rough=0.22, emis=0.6), "M_BlasterDark": dict(tint=(0.1, 0.16, 0.12), rough=0.4),
        "M_BlasterOrange": dict(tint=(1.0, 0.45, 0.05), rough=0.3), "M_SlingWood": dict(tint=(1.2, 1.1, 1.0), tex="T_Wood_D", rough=0.6, scale=0.3),
        "M_SlingRubber": dict(tint=(0.8, 0.12, 0.1), rough=0.45), "M_SlingLeather": dict(tint=(0.35, 0.2, 0.1), rough=0.8),
        "M_Cheese": dict(tint=(1.0, 0.75, 0.15), rough=0.4, emis=0.25), "M_Cork": dict(tint=(0.75, 0.55, 0.32), rough=0.9),
        "M_BottleCap": dict(tint=(0.85, 0.15, 0.12), rough=0.3, metal=0.6),
        "M_FloorRug": dict(tint=(1, 1, 1), tex="T_Rug_D", rough=0.95), "M_Baseboard": dict(tint=(0.98, 0.97, 0.95), rough=0.25, spec=0.6),
    }
    for src, kw in K.items():
        lib[src] = mi("MI_" + src[2:], prop, **kw)
    lib["M_RatFur"] = fur

    # ---- Aplica nos meshes importados (por nome do slot) ----
    folders = ["/Game/Ratucho/Assets/Environment", "/Game/Ratucho/Assets/Weapons", "/Game/Ratucho/Assets/Props", "/Game/Ratucho/Characters/Rat"]
    for folder in folders:
        for p in EAL.list_assets(folder, recursive=False):
            a = unreal.load_asset(p)
            if isinstance(a, unreal.StaticMesh):
                mats = a.get_editor_property("static_materials")
                for i, sm in enumerate(mats):
                    slot = str(sm.get_editor_property("material_slot_name"))
                    if slot in lib:
                        a.set_material(i, lib[slot])
                EAL.save_loaded_asset(a)
            elif isinstance(a, unreal.SkeletalMesh):
                mats = a.get_editor_property("materials")
                for sm in mats:
                    slot = str(sm.get_editor_property("material_slot_name"))
                    if slot in lib:
                        sm.set_editor_property("material_interface", lib[slot])
                a.set_editor_property("materials", mats)
                EAL.save_loaded_asset(a)
    log("RATUCHO_MAT_DONE")


main()

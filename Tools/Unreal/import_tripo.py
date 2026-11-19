"""
Ratucho — importa os assets do Tripo já preparados no Blender.

  SourceArt/Export/FBX/Kitchen/SM_KK_*.fbx   -> /Game/Ratucho/Assets/Kitchen   (colisão = malha, "complex as simple")
  SourceArt/Export/FBX/Props/SM_*.fbx        -> /Game/Ratucho/Assets/Props
  SourceArt/Export/FBX/SK_Rat_Pip.fbx        -> /Game/Ratucho/Characters/RatTripo/SK_RatTripo
  SourceArt/Textures/Tripo, Characters/Rat   -> texturas (cor sRGB; normal; RM = máscara linear G=rugosidade B=metal)

Materiais:
  M_TripoPBR   : BaseColor + Normal + RM + Tint + Flash (props e ratos)
  M_TripoPaint : BaseColor + "tinta" (PaintColor/PaintAmount recolore só as partes pintadas claras) + Flash (cozinha)

Uso: UnrealEditor-Cmd.exe Ratucho.uproject -run=pythonscript -script="Tools/Unreal/import_tripo.py"
"""
import json
import os
import unreal

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SA = os.path.join(ROOT, "SourceArt")
ATOOLS = unreal.AssetToolsHelpers.get_asset_tools()
EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
TEX_DST = "/Game/Ratucho/Assets/Textures/Tripo"
RAT_TEX_DST = "/Game/Ratucho/Characters/RatTripo/Textures"
MAT_DST = "/Game/Ratucho/Materials/Tripo"
MASTER_DIR = "/Game/Ratucho/Materials/Master"


def log(m):
    unreal.log("[RatuchoTripo] " + m)


# ---------------------------------------------------------------------------
def import_textures(src_dir, dst, max_size=1024, big=("KitchenKit", "Rat")):
    files = [f for f in sorted(os.listdir(src_dir)) if f.lower().endswith(".png") and not f.startswith("_")]
    tasks = []
    for f in files:
        t = unreal.AssetImportTask()
        t.set_editor_property("filename", os.path.join(src_dir, f))
        t.set_editor_property("destination_path", dst)
        t.set_editor_property("replace_existing", True)
        t.set_editor_property("automated", True)
        t.set_editor_property("save", True)
        tasks.append(t)
    ATOOLS.import_asset_tasks(tasks)
    for f in files:
        name = os.path.splitext(f)[0]
        tex = unreal.load_asset(dst + "/" + name)
        if not tex:
            log("textura faltando: " + name); continue
        if name.endswith("_N"):
            tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
            tex.set_editor_property("srgb", False)
        elif name.endswith("_RM"):
            tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
            tex.set_editor_property("srgb", False)
        size = 2048 if any(b in name for b in big) and name.endswith("_D") else max_size
        tex.set_editor_property("max_texture_size", size)
        EAL.save_loaded_asset(tex)
    log("%d texturas em %s" % (len(files), dst))


def tex(path):
    return unreal.load_asset(path)


# ---------------------------------------------------------------------------
def _param_tex(mat, name, x, y, sampler, default):
    e = MEL.create_material_expression(mat, unreal.MaterialExpressionTextureSampleParameter2D, x, y)
    e.set_editor_property("parameter_name", name)
    e.set_editor_property("sampler_type", sampler)
    e.set_editor_property("texture", default)
    return e


def _scalar(mat, name, v, x, y):
    e = MEL.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, x, y)
    e.set_editor_property("parameter_name", name); e.set_editor_property("default_value", v)
    return e


def _vector(mat, name, c, x, y):
    e = MEL.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, x, y)
    e.set_editor_property("parameter_name", name); e.set_editor_property("default_value", unreal.LinearColor(*c))
    return e


def _flash(mat, x, y):
    """Emissivo vermelho controlado por 'Flash' (dano)."""
    f = _scalar(mat, "Flash", 0.0, x, y)
    c = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, x, y + 120)
    c.set_editor_property("constant", unreal.LinearColor(6.0, 0.6, 0.3, 1.0))
    m = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, x + 220, y + 40)
    MEL.connect_material_expressions(f, "", m, "A"); MEL.connect_material_expressions(c, "", m, "B")
    MEL.connect_material_property(m, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)


def ensure_pbr_master(def_d, def_n, def_rm):
    path = MASTER_DIR + "/M_TripoPBR"
    if EAL.does_asset_exist(path):
        EAL.delete_asset(path)
    mat = ATOOLS.create_asset("M_TripoPBR", MASTER_DIR, unreal.Material, unreal.MaterialFactoryNew())
    d = _param_tex(mat, "BaseColor", -900, -200, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, def_d)
    n = _param_tex(mat, "Normal", -900, 100, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, def_n)
    rm = _param_tex(mat, "RM", -900, 400, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, def_rm)
    tint = _vector(mat, "Tint", (1, 1, 1, 1), -900, -420)
    mul = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -500, -250)
    MEL.connect_material_expressions(d, "RGB", mul, "A"); MEL.connect_material_expressions(tint, "", mul, "B")
    MEL.connect_material_property(mul, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(n, "RGB", unreal.MaterialProperty.MP_NORMAL)
    rough_k = _scalar(mat, "RoughnessScale", 1.0, -700, 650)
    rmul = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -450, 450)
    MEL.connect_material_expressions(rm, "G", rmul, "A"); MEL.connect_material_expressions(rough_k, "", rmul, "B")
    MEL.connect_material_property(rmul, "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(rm, "B", unreal.MaterialProperty.MP_METALLIC)
    _flash(mat, -700, 800)
    # usado em personagem animado: sem esta flag o jogo troca pelo material padrão (cinza)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    MEL.recompile_material(mat); EAL.save_loaded_asset(mat)
    return mat


def ensure_paint_master(def_d):
    """Cor base com 'tinta': recolore as áreas claras e pouco saturadas (madeira pintada) preservando o desgaste."""
    # v2: máscara por saturação relativa (a v1, M_TripoPaint, quase não pintava o creme). Não apaga a v1.
    name = "M_TripoPaint2"
    path = MASTER_DIR + "/" + name
    if EAL.does_asset_exist(path):
        return unreal.load_asset(path)
    mat = ATOOLS.create_asset(name, MASTER_DIR, unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("used_with_skeletal_mesh", True)
    d = _param_tex(mat, "BaseColor", -1400, 0, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, def_d)
    paint = _vector(mat, "PaintColor", (0.78, 0.72, 0.6, 1), -1400, 300)
    amount = _scalar(mat, "PaintAmount", 0.0, -1400, 450)
    lumw = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -1400, -200)
    lumw.set_editor_property("constant", unreal.LinearColor(0.3, 0.59, 0.11, 1))
    lum = MEL.create_material_expression(mat, unreal.MaterialExpressionDotProduct, -1150, -150)
    MEL.connect_material_expressions(d, "RGB", lum, "A"); MEL.connect_material_expressions(lumw, "", lum, "B")
    # distância ao cinza = saturação aproximada
    sat = MEL.create_material_expression(mat, unreal.MaterialExpressionDistance, -950, -50)
    MEL.connect_material_expressions(d, "RGB", sat, "A"); MEL.connect_material_expressions(lum, "", sat, "B")
    # máscara: claro (lum linear > 0,2) e pouco saturado em relação ao brilho (creme pintado sim, madeira não)
    c035 = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, -950, -250); c035.set_editor_property("r", 0.2)
    sub = MEL.create_material_expression(mat, unreal.MaterialExpressionSubtract, -800, -250)
    MEL.connect_material_expressions(lum, "", sub, "A"); MEL.connect_material_expressions(c035, "", sub, "B")
    k6 = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, -800, -150); k6.set_editor_property("r", 6.0)
    m1 = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -650, -250)
    MEL.connect_material_expressions(sub, "", m1, "A"); MEL.connect_material_expressions(k6, "", m1, "B")
    s1 = MEL.create_material_expression(mat, unreal.MaterialExpressionSaturate, -520, -250)
    MEL.connect_material_expressions(m1, "", s1, "")
    lmax = MEL.create_material_expression(mat, unreal.MaterialExpressionMax, -950, 50)
    MEL.connect_material_expressions(lum, "", lmax, "A"); lmax.set_editor_property("const_b", 0.02)
    rel = MEL.create_material_expression(mat, unreal.MaterialExpressionDivide, -850, 0)
    MEL.connect_material_expressions(sat, "", rel, "A"); MEL.connect_material_expressions(lmax, "", rel, "B")
    relsub = MEL.create_material_expression(mat, unreal.MaterialExpressionSubtract, -780, 0)
    MEL.connect_material_expressions(rel, "", relsub, "A"); relsub.set_editor_property("const_b", 0.5)
    k5 = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, -800, 80); k5.set_editor_property("r", 2.5)
    m2 = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -650, -50)
    MEL.connect_material_expressions(relsub, "", m2, "A"); MEL.connect_material_expressions(k5, "", m2, "B")
    inv = MEL.create_material_expression(mat, unreal.MaterialExpressionOneMinus, -520, -50)
    MEL.connect_material_expressions(m2, "", inv, "")
    s2 = MEL.create_material_expression(mat, unreal.MaterialExpressionSaturate, -400, -50)
    MEL.connect_material_expressions(inv, "", s2, "")
    mask = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -300, -150)
    MEL.connect_material_expressions(s1, "", mask, "A"); MEL.connect_material_expressions(s2, "", mask, "B")
    mask2 = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -180, -150)
    MEL.connect_material_expressions(mask, "", mask2, "A"); MEL.connect_material_expressions(amount, "", mask2, "B")
    # tinta mantém o desgaste: PaintColor * (lum / 0,72)
    k72 = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, -800, 200); k72.set_editor_property("r", 1.0 / 0.72)
    lr = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -650, 150)
    MEL.connect_material_expressions(lum, "", lr, "A"); MEL.connect_material_expressions(k72, "", lr, "B")
    painted = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -450, 250)
    MEL.connect_material_expressions(paint, "", painted, "A"); MEL.connect_material_expressions(lr, "", painted, "B")
    lerp = MEL.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -50, 0)
    MEL.connect_material_expressions(d, "RGB", lerp, "A"); MEL.connect_material_expressions(painted, "", lerp, "B")
    MEL.connect_material_expressions(mask2, "", lerp, "Alpha")
    tint = _vector(mat, "Tint", (1, 1, 1, 1), -50, -250)
    tm = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, 120, -50)
    MEL.connect_material_expressions(lerp, "", tm, "A"); MEL.connect_material_expressions(tint, "", tm, "B")
    MEL.connect_material_property(tm, "", unreal.MaterialProperty.MP_BASE_COLOR)
    rough = _scalar(mat, "Roughness", 0.72, -50, 400)
    MEL.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    _flash(mat, -50, 550)
    MEL.recompile_material(mat); EAL.save_loaded_asset(mat)
    return mat


def make_mi(name, parent, textures=None, vectors=None, scalars=None):
    path = MAT_DST + "/" + name
    mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else \
        ATOOLS.create_asset(name, MAT_DST, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, parent)
    for k, t in (textures or {}).items():
        if t:
            MEL.set_material_instance_texture_parameter_value(mi, k, t)
    for k, v in (vectors or {}).items():
        MEL.set_material_instance_vector_parameter_value(mi, k, unreal.LinearColor(*v))
    for k, v in (scalars or {}).items():
        MEL.set_material_instance_scalar_parameter_value(mi, k, v)
    EAL.save_loaded_asset(mi)
    return mi


# ---------------------------------------------------------------------------
def import_fbx(path, dst, name, skeletal=False):
    ui = unreal.FbxImportUI()
    ui.set_editor_property("import_mesh", True)
    ui.set_editor_property("import_materials", False)
    ui.set_editor_property("import_textures", False)
    ui.set_editor_property("import_animations", False)
    ui.set_editor_property("import_as_skeletal", skeletal)
    ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_SKELETAL_MESH if skeletal else unreal.FBXImportType.FBXIT_STATIC_MESH)
    ui.set_editor_property("create_physics_asset", False)
    if skeletal:
        sk = ui.get_editor_property("skeletal_mesh_import_data")
        sk.set_editor_property("import_morph_targets", False)
        sk.set_editor_property("convert_scene", True)
    else:
        sm = ui.get_editor_property("static_mesh_import_data")
        sm.set_editor_property("auto_generate_collision", False)
        sm.set_editor_property("combine_meshes", True)
        sm.set_editor_property("generate_lightmap_u_vs", True)
        sm.set_editor_property("convert_scene", True)
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", path)
    task.set_editor_property("destination_path", dst)
    task.set_editor_property("destination_name", name)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("automated", True)
    task.set_editor_property("save", True)
    task.set_editor_property("options", ui)
    ATOOLS.import_asset_tasks([task])
    return unreal.load_asset(dst + "/" + name)


def setup_static(mesh, mats):
    for i, m in enumerate(mats):
        if m and i < len(mesh.get_editor_property("static_materials")):
            mesh.set_material(i, m)
    bs = mesh.get_editor_property("body_setup")
    if bs:
        bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    EAL.save_loaded_asset(mesh)
    b = mesh.get_bounding_box()
    log("%s  bounds %s .. %s" % (mesh.get_name(), b.min, b.max))


def main():
    import_textures(os.path.join(SA, "Textures", "Tripo"), TEX_DST)
    import_textures(os.path.join(SA, "Textures", "Characters", "Rat"), RAT_TEX_DST, max_size=2048)
    pbr = ensure_pbr_master(tex(TEX_DST + "/T_AviatorHelmet_D"), tex(TEX_DST + "/T_AviatorHelmet_N"), tex(TEX_DST + "/T_AviatorHelmet_RM"))
    paint = ensure_paint_master(tex(TEX_DST + "/T_KitchenKit_D"))

    # cozinha: uma instância com tinta (cor configurável)
    kit_mi = make_mi("MI_KitchenKit", paint, {"BaseColor": tex(TEX_DST + "/T_KitchenKit_D")},
                     {"PaintColor": (0.47, 0.6, 0.52, 1)}, {"PaintAmount": 0.85, "Roughness": 0.7})
    kdir = os.path.join(SA, "Export", "FBX", "Kitchen")
    for f in sorted(os.listdir(kdir)):
        if f.lower().endswith(".fbx"):
            name = os.path.splitext(f)[0]
            m = import_fbx(os.path.join(kdir, f), "/Game/Ratucho/Assets/Kitchen", name)
            if m:
                setup_static(m, [kit_mi])

    mmap = json.load(open(os.path.join(SA, "Textures", "Tripo", "material_map.json")))
    pdir = os.path.join(SA, "Export", "FBX", "Props")
    for f in sorted(os.listdir(pdir)):
        if not f.lower().endswith(".fbx"):
            continue
        name = os.path.splitext(f)[0]
        mats = []
        for i, slot in enumerate(mmap.get(name, [])):
            if slot.get("N"):
                mats.append(make_mi("MI_%s_%d" % (name[3:], i), pbr, {"BaseColor": tex(TEX_DST + "/" + slot["D"]),
                                    "Normal": tex(TEX_DST + "/" + slot["N"]), "RM": tex(TEX_DST + "/" + slot["RM"])}))
            else:
                mats.append(make_mi("MI_%s_%d" % (name[3:], i), paint, {"BaseColor": tex(TEX_DST + "/" + slot["D"])},
                                    scalars={"PaintAmount": 0.0, "Roughness": 0.55}))
        m = import_fbx(os.path.join(pdir, f), "/Game/Ratucho/Assets/Props", name)
        if m:
            setup_static(m, mats)

    # rato do Tripo (esqueleto nosso) + 3 instâncias de pelagem
    sk = import_fbx(os.path.join(SA, "Export", "FBX", "SK_Rat_Pip.fbx"), "/Game/Ratucho/Characters/RatTripo", "SK_RatTripo", skeletal=True)
    rat_mis = {}
    for v in ("Pip", "Neve", "Vovo"):
        rat_mis[v] = make_mi("MI_Rat%s" % v, pbr, {"BaseColor": tex(RAT_TEX_DST + "/T_Rat%s_D" % v),
                             "Normal": tex(RAT_TEX_DST + "/T_RatPip_N"), "RM": tex(RAT_TEX_DST + "/T_RatPip_RM")})
    if sk:
        mats = sk.get_editor_property("materials")
        new = []
        for m in mats:
            m.set_editor_property("material_interface", rat_mis["Pip"])
            new.append(m)
        sk.set_editor_property("materials", new)
        EAL.save_loaded_asset(sk)
        b = sk.get_bounds()
        log("SK_RatTripo bounds origin=%s extent=%s, %d slots" % (b.origin, b.box_extent, len(new)))
    log("RATUCHO_TRIPO_DONE")


if not globals().get("RATUCHO_NO_MAIN"):
    main()

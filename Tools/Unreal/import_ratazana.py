"""RATAZANA — importa os 3 ratos próprios (Pedrinho, Nina, Juno) com um esqueleto compartilhado.

  SourceArt/Export/FBX/Characters/SK_<Nome>.fbx  -> /Game/Ratucho/Characters/Ratazana/SK_<Nome>
  SourceArt/Textures/Characters/Ratazana/T_<Nome>_D/N/RM.png -> .../Ratazana/Textures
  Materiais MI_<Nome> (pai M_TripoPBR, que já tem a flag de skeletal mesh).
"""
import os
import unreal

_src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "import_tripo.py")
_g = {"RATUCHO_NO_MAIN": True, "__file__": _src, "__name__": "import_tripo"}
exec(compile(open(_src, encoding="utf-8").read(), _src, "exec"), _g)
import_textures, tex, make_mi, log = _g["import_textures"], _g["tex"], _g["make_mi"], _g["log"]
ATOOLS, EAL, SA = _g["ATOOLS"], _g["EAL"], _g["SA"]

DST = "/Game/Ratucho/Characters/Ratazana"
TEX_DST = DST + "/Textures"
NAMES = ("Pedrinho", "Nina", "Juno")


def import_sk(path, name, skeleton=None):
    ui = unreal.FbxImportUI()
    ui.set_editor_property("import_mesh", True)
    ui.set_editor_property("import_materials", False)
    ui.set_editor_property("import_textures", False)
    ui.set_editor_property("import_animations", False)
    ui.set_editor_property("import_as_skeletal", True)
    ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_SKELETAL_MESH)
    ui.set_editor_property("create_physics_asset", False)
    if skeleton:
        ui.set_editor_property("skeleton", skeleton)
    sk = ui.get_editor_property("skeletal_mesh_import_data")
    sk.set_editor_property("import_morph_targets", False)
    sk.set_editor_property("convert_scene", True)
    t = unreal.AssetImportTask()
    t.set_editor_property("filename", path)
    t.set_editor_property("destination_path", DST)
    t.set_editor_property("destination_name", "SK_" + name)
    t.set_editor_property("replace_existing", True)
    t.set_editor_property("automated", True)
    t.set_editor_property("save", True)
    t.set_editor_property("options", ui)
    ATOOLS.import_asset_tasks([t])
    return unreal.load_asset(DST + "/SK_" + name)


def main():
    import_textures(os.path.join(SA, "Textures", "Characters", "Ratazana"), TEX_DST, max_size=2048)
    pbr = unreal.load_asset("/Game/Ratucho/Materials/Master/M_TripoPBR")
    skeleton = None
    for n in NAMES:
        mi = make_mi("MI_" + n, pbr, {"BaseColor": tex(TEX_DST + "/T_%s_D" % n), "Normal": tex(TEX_DST + "/T_%s_N" % n),
                                       "RM": tex(TEX_DST + "/T_%s_RM" % n)}, scalars={"RoughnessScale": 1.0})
        sk = import_sk(os.path.join(SA, "Export", "FBX", "Characters", "SK_%s.fbx" % n), n, skeleton)
        if not sk:
            log("FALHOU " + n)
            continue
        if skeleton is None:
            skeleton = sk.get_editor_property("skeleton")
        mats = sk.get_editor_property("materials")
        for m in mats:
            m.set_editor_property("material_interface", mi)
        sk.set_editor_property("materials", mats)
        EAL.save_loaded_asset(sk)
        b = sk.get_bounds()
        log("SK_%s origin=%s extent=%s esqueleto=%s" % (n, b.origin, b.box_extent, sk.get_editor_property("skeleton").get_name()))
    log("RATAZANA_IMPORT_DONE")


main()

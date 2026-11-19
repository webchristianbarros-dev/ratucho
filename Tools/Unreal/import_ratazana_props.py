"""RATAZANA — importa os objetos únicos (gorgonzola e armas) de SourceArt/Export/FBX/Ratazana."""
import os
import unreal

_src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "import_tripo.py")
_g = {"RATUCHO_NO_MAIN": True, "__file__": _src, "__name__": "import_tripo"}
exec(compile(open(_src, encoding="utf-8").read(), _src, "exec"), _g)
import_textures, tex, make_mi, log, import_fbx, SA, EAL = (_g[k] for k in ("import_textures", "tex", "make_mi", "log", "import_fbx", "SA", "EAL"))

DST = "/Game/Ratucho/Assets/Ratazana"
TEX_DST = DST + "/Textures"


def main():
    import_textures(os.path.join(SA, "Textures", "Ratazana"), TEX_DST, max_size=2048)
    pbr = unreal.load_asset("/Game/Ratucho/Materials/Master/M_TripoPBR")
    fdir = os.path.join(SA, "Export", "FBX", "Ratazana")
    for f in sorted(os.listdir(fdir)):
        if not f.lower().endswith(".fbx"):
            continue
        name = os.path.splitext(f)[0]          # SM_<Nome>
        short = name[3:]
        texname = "Projeteis_4" if short.startswith("Proj_") else short   # projéteis usam a textura da folha
        mi = make_mi("MI_" + short, pbr, {"BaseColor": tex(TEX_DST + "/T_%s_D" % texname), "Normal": tex(TEX_DST + "/T_%s_N" % texname),
                                           "RM": tex(TEX_DST + "/T_%s_RM" % texname)})
        m = import_fbx(os.path.join(fdir, f), DST, name)
        if not m:
            log("FALHOU " + name)
            continue
        for i in range(len(m.get_editor_property("static_materials"))):
            m.set_material(i, mi)
        EAL.save_loaded_asset(m, only_if_is_dirty=False)
        b = m.get_bounding_box()
        log("%s bounds %s .. %s" % (name, b.min, b.max))
    log("RATAZANA_PROPS_DONE")


main()

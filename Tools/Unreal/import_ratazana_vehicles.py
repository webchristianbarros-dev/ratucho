"""RATAZANA — importa os veículos (SM_Veh_<Nome>) de SourceArt/Export/FBX/Ratazana/Vehicles.
A colisão do veículo é uma caixa no ator (C++); a malha só desenha."""
import os
import unreal

_src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "import_tripo.py")
_g = {"RATUCHO_NO_MAIN": True, "__file__": _src, "__name__": "import_tripo"}
exec(compile(open(_src, encoding="utf-8").read(), _src, "exec"), _g)
import_textures, tex, make_mi, log, import_fbx, setup_static, SA, EAL = (_g[k] for k in ("import_textures", "tex", "make_mi", "log", "import_fbx", "setup_static", "SA", "EAL"))

DST = "/Game/Ratucho/Assets/Ratazana/Vehicles"
TEX_DST = DST + "/Textures"


def main():
    import_textures(os.path.join(SA, "Textures", "Ratazana", "Vehicles"), TEX_DST, max_size=2048)
    pbr = unreal.load_asset("/Game/Ratucho/Materials/Master/M_TripoPBR")
    fdir = os.path.join(SA, "Export", "FBX", "Ratazana", "Vehicles")
    n = 0
    for f in sorted(os.listdir(fdir)):
        if not f.lower().endswith(".fbx"):
            continue
        name = os.path.splitext(f)[0]            # SM_Veh_<Nome>
        short = name[3:]                         # Veh_<Nome>
        mi = make_mi("MI_" + short, pbr, {"BaseColor": tex(TEX_DST + "/T_%s_D" % short), "Normal": tex(TEX_DST + "/T_%s_N" % short),
                                           "RM": tex(TEX_DST + "/T_%s_RM" % short)})
        m = import_fbx(os.path.join(fdir, f), DST, name)
        if m:
            for i in range(len(m.get_editor_property("static_materials"))):
                m.set_material(i, mi)
            EAL.save_loaded_asset(m, only_if_is_dirty=False)
            n += 1
    log("RATAZANA_VEH_DONE %d" % n)


main()

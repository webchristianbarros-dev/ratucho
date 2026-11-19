"""RATAZANA — importa os acessórios (36 = 12 itens x 3 ratos) e as texturas de interface do menu."""
import os
import unreal

_src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "import_tripo.py")
_g = {"RATUCHO_NO_MAIN": True, "__file__": _src, "__name__": "import_tripo"}
exec(compile(open(_src, encoding="utf-8").read(), _src, "exec"), _g)
import_textures, tex, make_mi, log, import_fbx, SA, EAL = (_g[k] for k in ("import_textures", "tex", "make_mi", "log", "import_fbx", "SA", "EAL"))
DST = "/Game/Ratucho/Characters/Ratazana/Accessories"


def main():
    # textura da folha de roupas (já está em Textures/Ratazana, importada pelo script de props)
    TEXD = "/Game/Ratucho/Assets/Ratazana/Textures"
    import_textures(os.path.join(SA, "Textures", "Ratazana"), TEXD, max_size=2048)
    pbr = unreal.load_asset("/Game/Ratucho/Materials/Master/M_TripoPBR")
    mi = make_mi("MI_Roupas", pbr, {"BaseColor": tex(TEXD + "/T_Roupas_D"), "Normal": tex(TEXD + "/T_Roupas_N"), "RM": tex(TEXD + "/T_Roupas_RM")})
    fdir = os.path.join(SA, "Export", "FBX", "Ratazana", "Accessories")
    n = 0
    for f in sorted(os.listdir(fdir)):
        if not f.lower().endswith(".fbx"):
            continue
        name = os.path.splitext(f)[0]
        m = import_fbx(os.path.join(fdir, f), DST, name)
        if m:
            for i in range(len(m.get_editor_property("static_materials"))):
                m.set_material(i, mi)
            EAL.save_loaded_asset(m, only_if_is_dirty=False)
            n += 1
    log("RATAZANA_ACC_DONE %d" % n)


main()

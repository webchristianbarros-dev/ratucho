"""RATAZANA — móveis novos da cozinha (Tools/Blender/kitchen_props.py): SourceArt/Export/FBX/Kitchen/SM_K_*.fbx
-> /Game/Ratucho/Assets/Kitchen (texturas T_K_*, MI_K_* com M_TripoPBR, colisão = a própria malha, para escalar)."""
import os
import unreal

_src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "import_tripo.py")
_g = {"RATUCHO_NO_MAIN": True, "__file__": _src, "__name__": "import_tripo"}
exec(compile(open(_src, encoding="utf-8").read(), _src, "exec"), _g)
import_textures, tex, make_mi, log, import_fbx, setup_static, SA, EAL = (_g[k] for k in ("import_textures", "tex", "make_mi", "log", "import_fbx", "setup_static", "SA", "EAL"))

DST = "/Game/Ratucho/Assets/Kitchen"
TEXD = DST + "/Textures"
SOLID = {"Fridge", "Stove", "SinkCounter", "Island", "Cart", "Microwave", "Hood", "WallCabinet", "WallShelf", "PanRail", "PetBowl", "PlantPot"}


def main():
    import_textures(os.path.join(SA, "Textures", "Kitchen"), TEXD, max_size=2048)
    pbr = unreal.load_asset("/Game/Ratucho/Materials/Master/M_TripoPBR")
    fdir = os.path.join(SA, "Export", "FBX", "Kitchen")
    only = [s for s in os.environ.get("RAT_K_ONLY", "").split(",") if s]
    n = 0
    for f in sorted(os.listdir(fdir)):
        if not (f.startswith("SM_K_") and f.lower().endswith(".fbx")):
            continue
        name = os.path.splitext(f)[0]
        if only and name[5:] not in only:
            continue
        m = import_fbx(os.path.join(fdir, f), DST, name)
        if not m:
            log("FALHOU " + name); continue
        mats = []
        for sm in m.get_editor_property("static_materials"):
            slot = str(sm.get_editor_property("material_slot_name"))
            tag = slot[4:] if slot.startswith("M_K_") else name[5:]
            tag = tag.split(".")[0]
            mats.append(make_mi("MI_K_" + tag, pbr, {"BaseColor": tex(TEXD + "/T_K_%s_D" % tag), "Normal": tex(TEXD + "/T_K_%s_N" % tag),
                                                    "RM": tex(TEXD + "/T_K_%s_RM" % tag)}))
        setup_static(m, mats)
        if name[5:] in SOLID:
            # colisão = colunas de caixas (UCX) feitas no Blender: sem vãos nem beirais, faces retas para escalar
            bs = m.get_editor_property("body_setup")
            if bs:
                bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_DEFAULT)
            EAL.save_loaded_asset(m, only_if_is_dirty=False)
        n += 1
    log("RATAZANA_KITCHEN_DONE %d" % n)


main()

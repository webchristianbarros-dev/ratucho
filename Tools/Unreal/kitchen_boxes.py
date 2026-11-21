"""RATAZANA — aplica nas malhas SM_K_* as caixas de colisão de escalada (SourceArt/Export/FBX/Kitchen/K_collision_boxes.json)."""
import json, os
import unreal

J = r"C:\Users\Chris\Documents\GitHub\ratucho\SourceArt\Export\FBX\Kitchen\K_collision_boxes.json"
data = json.load(open(J))
for name, boxes in data.items():
    m = unreal.load_asset("/Game/Ratucho/Assets/Kitchen/SM_K_%s" % name)
    if not m:
        continue
    bs = m.get_editor_property("body_setup")
    ag = bs.get_editor_property("agg_geom")
    elems = []
    for cx, cy, cz, sx, sy, sz in boxes:
        e = unreal.KBoxElem()
        e.set_editor_property("center", unreal.Vector(cx, cy, cz))
        e.set_editor_property("x", sx); e.set_editor_property("y", sy); e.set_editor_property("z", sz)
        elems.append(e)
    ag.set_editor_property("box_elems", elems)
    ag.set_editor_property("convex_elems", [])
    bs.set_editor_property("agg_geom", ag)
    bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_DEFAULT)
    m.set_editor_property("body_setup", bs)
    unreal.EditorAssetLibrary.save_loaded_asset(m, only_if_is_dirty=False)
    m2 = unreal.load_asset("/Game/Ratucho/Assets/Kitchen/SM_K_%s" % name)
    n = len(m2.get_editor_property("body_setup").get_editor_property("agg_geom").get_editor_property("box_elems"))
    unreal.log("[Box] %s caixas=%d" % (name, n))
unreal.log("[Box] RATAZANA_BOX_DONE")

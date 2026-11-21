"""RATAZANA — colisão dos móveis novos para a escalada.

Móveis "sólidos" (eletrodomésticos, balcões, armários): colisão por blocos convexos (fecha os vãos dos pezinhos e
alisa puxadores/frestas, como os blocos da cozinha antiga, onde a escalada funcionava). Mesa, cadeiras e banquinhos
seguem com a própria malha (sobe pelas pernas e travessas).
"""
import unreal

SOLID = {"Fridge": 10, "Stove": 12, "SinkCounter": 12, "Island": 12, "Cart": 10, "Microwave": 6, "Hood": 6,
         "WallCabinet": 10, "WallShelf": 6, "PanRail": 4, "PetBowl": 4, "PlantPot": 4}
ESL = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
n = 0
for name, hulls in SOLID.items():
    m = unreal.load_asset("/Game/Ratucho/Assets/Kitchen/SM_K_%s" % name)
    if not m:
        continue
    ESL.remove_collisions(m)
    ok = ESL.set_convex_decomposition_collisions(m, hulls, 24, 300000)
    bs = m.get_editor_property("body_setup")
    if bs:
        bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
    unreal.EditorAssetLibrary.save_loaded_asset(m, only_if_is_dirty=False)
    unreal.log("[Col] %s convexos=%s ok=%s" % (name, ESL.get_convex_collision_count(m), ok))
    n += 1
unreal.log("[Col] RATAZANA_COL_DONE %d" % n)

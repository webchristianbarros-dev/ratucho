"""RATAZANA — troca os móveis antigos (SM_RZ_*) do mapa da cozinha pelos novos (SM_K_*), no mesmo lugar.

Encaixe: gira 90° se o móvel antigo era comprido no outro eixo; escala uniforme pela altura (sem passar muito da
largura antiga); móveis de parede encostam as costas onde estavam as do antigo, os soltos ficam centralizados.
O armário de parede comprido é repetido lado a lado para preencher o espaço. Os atores antigos são guardados
(escondidos, sem colisão) com a etiqueta "RZ_Old" — nada é apagado.
"""
import unreal

MAP = "/Game/Ratucho/Maps/Levels/L_CozinhaRatazana"
SWAP = {"Stool": "Stool", "PlantPot": "PlantPot", "Hood": "Hood", "WallCabinet": "WallCabinet", "Island": "Island",
        "SinkCounter": "SinkCounter", "Cart": "Cart", "PanRail": "PanRail", "PetBowl": "PetBowl", "DoorRed": "DoorRed",
        "WallShelf": "WallShelf", "Microwave": "Microwave", "Fridge": "Fridge", "Stove": "Stove", "WindowRound": "WindowRound",
        "DiningSet": "DiningSet"}
FREE = {"Stool", "PlantPot", "Island", "Cart", "PetBowl", "DiningSet"}     # soltos no meio: centralizados
TILE = {"WallCabinet"}


def log(m):
    unreal.log("[Swap] " + m)


def corners(b):
    return [unreal.Vector(x, y, z) for x in (b.min.x, b.max.x) for y in (b.min.y, b.max.y) for z in (b.min.z, b.max.z)]


def main():
    unreal.EditorLoadingAndSavingUtils.load_map(MAP)
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    acts = sub.get_all_level_actors()
    done = 0
    for a in acts:
        if not isinstance(a, unreal.StaticMeshActor) or "RZ_Old" in [str(t) for t in a.tags]:
            continue
        comp = a.static_mesh_component
        old = comp.static_mesh
        if not old or not old.get_name().startswith("SM_RZ_"):
            continue
        key = old.get_name()[6:]
        if key not in SWAP:
            continue
        new = unreal.load_asset("/Game/Ratucho/Assets/Kitchen/SM_K_%s.SM_K_%s" % (SWAP[key], SWAP[key]))
        if not new:
            log("sem malha nova para " + key); continue
        ob = old.get_bounding_box(); nb = new.get_bounding_box()
        od = ob.max - ob.min; nd = nb.max - nb.min
        yaw = 0.0
        if (od.x > od.y * 1.3 and nd.y > nd.x * 1.1) or (od.y > od.x * 1.3 and nd.x > nd.y * 1.1):
            yaw = 90.0
        rot = unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw)
        pts = [unreal.Vector(-c.y, c.x, c.z) if yaw else c for c in corners(nb)]     # giro de 90° em Z (x,y) -> (-y,x)
        rmin = unreal.Vector(min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))
        rmax = unreal.Vector(max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts))
        rd = rmax - rmin
        f = min(od.z / rd.z, 1.15 * od.x / rd.x, 1.25 * od.y / rd.y)
        if key in TILE:
            f = min(od.z / rd.z, 1.25 * od.y / rd.y)
        # deslocamento (no espaço do ator antigo)
        cx_new = (rmin.x + rmax.x) / 2 * f
        off = unreal.Vector((ob.min.x + ob.max.x) / 2 - cx_new, 0.0, ob.min.z - rmin.z * f)
        if key in FREE:
            off.y = (ob.min.y + ob.max.y) / 2 - (rmin.y + rmax.y) / 2 * f
        else:
            off.y = ob.min.y - rmin.y * f          # costas (-Y) encostadas onde estavam as do antigo
        n = 1
        if key in TILE:
            n = max(1, int(round(od.x / (rd.x * f))))
        xf = a.get_actor_transform()
        base_rot = a.get_actor_rotation()
        for i in range(n):
            o = unreal.Vector(off.x + (i - (n - 1) / 2.0) * rd.x * f, off.y, off.z)
            loc = xf.transform_location(o)
            r = unreal.MathLibrary.compose_rotators(rot, base_rot)
            na = sub.spawn_actor_from_class(unreal.StaticMeshActor, loc, r)
            if not na:
                na = unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.StaticMeshActor, loc, r)
            na.static_mesh_component.set_static_mesh(new)
            na.set_actor_scale3d(unreal.Vector(f, f, f))
            na.set_actor_label("K_%s%s" % (key, "" if n == 1 else "_%d" % i))
            na.static_mesh_component.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
        # o antigo fica guardado e desligado
        a.tags = list(a.tags) + [unreal.Name("RZ_Old")]
        a.set_actor_hidden_in_game(True)
        a.set_is_temporarily_hidden_in_editor(True)
        a.set_actor_enable_collision(False)
        comp.set_editor_property("visible", False)
        done += 1
        log("%s: escala %.2f, giro %d, copias %d" % (key, f, yaw, n))
    unreal.EditorLoadingAndSavingUtils.save_current_level()
    log("RATAZANA_SWAP_DONE %d" % done)


main()

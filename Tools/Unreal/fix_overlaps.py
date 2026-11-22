"""RATAZANA — tira os móveis de dentro das paredes e de dentro uns dos outros (L_CozinhaRatazana).

O build antigo supunha paredes com 300 cm de relevo (WALL_IN); a face real fica ~150-185 cm antes, então quase
todo móvel encostado estava enterrado na parede. Aqui cada móvel de parede é "encostado" pela geometria real
(vértices do móvel x perfil de vértices da parede, por faixa de altura), os conflitos que aparecem depois são
resolvidos à mão, e os objetos de cima (torradeira, liquidificador, micro-ondas) vão para o tampo de verdade.
Túneis, pontos de escalada, luzes e pontos de queijo que dependem de um móvel andam junto com ele.
Nada é apagado. Conferir depois com Tools/Unreal/audit_overlaps.py.
"""
import unreal

MAP = "/Game/Ratucho/Maps/Levels/L_CozinhaRatazana"
BAND = 50.0
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
OUT = {"N": unreal.Vector(-1, 0, 0), "S": unreal.Vector(1, 0, 0), "E": unreal.Vector(0, -1, 0), "W": unreal.Vector(0, 1, 0)}
WALL_YAW = {"N": 90.0, "S": -90.0, "E": 180.0, "W": 0.0}


def log(m):
    unreal.log("[FixOverlap] " + m)


def verts(a):
    m = a.static_mesh_component.static_mesh
    xf = a.get_actor_transform()
    out = []
    for s in range(m.get_num_sections(0)):
        out += [xf.transform_location(v) for v in unreal.ProceduralMeshLibrary.get_section_from_static_mesh(m, 0, s)[0]]
    return out


def inward(wall, w):
    return {"N": -w.x, "S": w.x, "E": -w.y, "W": w.y}[wall]


ACTS = []
PROF = {}


def load():
    unreal.EditorLoadingAndSavingUtils.load_map(MAP)
    ACTS[:] = EAS.get_all_level_actors()
    for a in ACTS:
        lab = a.get_actor_label()
        if lab.startswith("Wall_") and isinstance(a, unreal.StaticMeshActor):
            wall = lab.split("_")[1]
            for w in verts(a):
                b = int(w.z // BAND)
                v = inward(wall, w)
                if v > PROF.setdefault(wall, {}).get(b, -1e9):
                    PROF[wall][b] = v


def find(label, pred=None):
    for a in ACTS:
        if a.get_actor_label() == label and "RZ_Old" not in [str(t) for t in a.tags] and (pred is None or pred(a)):
            return a
    raise RuntimeError("não achei " + label)


def move(a, d):
    a.set_actor_location(a.get_actor_location() + d, False, False)


def snap(a, wall, gap=3.0):
    """Encosta o móvel na parede: a parte mais funda fica a `gap` cm da face (gap negativo = embutido)."""
    p = PROF[wall]
    dmin = min(inward(wall, w) - p[int(w.z // BAND)] for w in verts(a) if int(w.z // BAND) in p)
    delta = OUT[wall] * (gap - dmin)
    move(a, delta)
    return delta


def bounds(a):
    o, e = a.get_actor_bounds(False)
    return o - e, o + e


def top_at(a, x, y, r=45.0):
    zs = [w.z for w in verts(a) if (w.x - x) ** 2 + (w.y - y) ** 2 <= r * r]
    return max(zs) if zs else bounds(a)[1].z


def set_on(obj, base, x, y, yaw=None):
    """Põe `obj` apoiado no tampo de `base`, centrado em (x, y)."""
    if yaw is not None:
        obj.set_actor_rotation(unreal.Rotator(0, 0, yaw), False)
    mn, mx = bounds(obj)
    c = (mn + mx) * 0.5
    z = top_at(base, x, y, 0.5 * min(mx.x - mn.x, mx.y - mn.y))
    move(obj, unreal.Vector(x - c.x, y - c.y, z + 1.0 - mn.z))


def main():
    load()
    lab = lambda a: a.get_actor_label()
    fridge, stove, hood, sink = find("K_Fridge"), find("K_Stove"), find("K_Hood"), find("K_SinkCounter")
    cab0, cab1, rail = find("K_WallCabinet_0"), find("K_WallCabinet_1"), find("K_PanRail")
    shelf, shelf_w = find("LowShelf"), find("K_WallShelf", lambda a: a.get_actor_location().y < 0)
    shelf_e = find("K_WallShelf", lambda a: a.get_actor_location().y > 0)
    cart, bowl, trash, micro = find("K_Cart"), find("K_PetBowl"), find("TrashCan"), find("K_Microwave")
    barrel, crate, bag = find("BarrelCrate"), find("Crate"), find("PaperBag")
    plant1 = find("K_PlantPot", lambda a: a.get_actor_location().x > 1500)       # canto nordeste
    plant2 = find("K_PlantPot", lambda a: a.get_actor_location().x <= 1500)      # o outro (idempotente: já pode estar em x=900)
    stool_s, island, dining = find("StoolSmall"), find("K_Island"), find("K_DiningSet")
    toaster, blender = find("Toaster"), find("Blender")
    dep = {lab(a): a for a in ACTS if lab(a).startswith(("Tunnel_", "Climb_", "CheeseSpawn_", "RatSpawn_", "WindowSun_", "UnderCabinet"))}

    # ---- parede norte (geladeira, fogão, coifa, pia, armários)
    d = snap(fridge, "N"); d += snap(fridge, "W")
    for k in ("Tunnel_Geladeira", "Climb_Geladeira"):
        move(dep[k], d)
    d = snap(sink, "N")
    for k in ("Tunnel_Pia", "Climb_Pia", "UnderCabinet"):
        move(dep[k], d)
    for a in (stove, hood, cab0, cab1):
        snap(a, "N")
    # fogão + coifa: depois da geladeira, com folga
    fmx = bounds(fridge)[1].y
    smn = bounds(stove)[0].y
    if smn < fmx + 15:
        dy = unreal.Vector(0, fmx + 15 - smn, 0)
        move(stove, dy); move(hood, dy)
    # trilho de panelas: atravessava a parede leste; vai para a parede oeste, acima do carrinho
    rail.set_actor_rotation(unreal.Rotator(0, 0, WALL_YAW["W"]), False)
    mn, mx = bounds(rail)
    move(rail, unreal.Vector(-450 - (mn.x + mx.x) * 0.5, 0, 0))
    snap(rail, "W")

    # ---- parede sul (barril, lixeira, caixote, saco, porta vermelha, janela redonda)
    d = snap(barrel, "S"); d += snap(barrel, "W")
    move(dep["Tunnel_Barril"], d)
    snap(crate, "S"); snap(bag, "S")
    mn, mx = bounds(bag)                                       # abre espaço para a porta vermelha
    move(bag, unreal.Vector(0, 760 - (mn.y + mx.y) * 0.5, 0))
    snap(find("K_WindowRound"), "S", -15)
    door = find("K_DoorRed")
    snap(door, "S", -15)
    snap(door, "E", 10)          # a porta entrava 3 m na parede leste: desliza para longe do canto
    # lixeira: estava dentro da geladeira; vai para a parede sul, entre o barril e o caixote
    trash.set_actor_rotation(unreal.Rotator(0, 0, WALL_YAW["S"]), False)
    mn, mx = bounds(trash)
    move(trash, unreal.Vector(0, -380 - (mn.y + mx.y) * 0.5, 0))
    snap(trash, "S")

    # ---- parede oeste (estante, carrinho, tigela, porta de madeira, prateleira)
    d = snap(shelf, "W")
    bmx = bounds(barrel)[1].x
    smn = bounds(shelf)[0].x
    if smn < bmx + 15:          # o barril (canto sul) agora ocupa o começo da parede: estante anda para o norte
        d += unreal.Vector(bmx + 15 - smn, 0, 0)
        move(shelf, unreal.Vector(bmx + 15 - smn, 0, 0))
    for k in ("Tunnel_Estante", "Climb_Estante"):
        move(dep[k], d)
    move(shelf_w, unreal.Vector(d.x, 0, 0)); snap(shelf_w, "W")
    snap(cart, "W")
    # a frente da estante é aberta (nichos): a escalada é pela lateral maciça, então o carrinho fica a 2 m dela
    cmn = bounds(cart)[0].x
    smx = bounds(shelf)[1].x
    move(cart, unreal.Vector(smx + 200 - cmn, 0, 0))
    mn, mx = bounds(shelf)
    ce = dep["Climb_Estante"]
    ce.set_actor_location(unreal.Vector(mx.x + 30, (mn.y + mx.y) * 0.5, ce.get_actor_location().z), False, False)
    ce.set_actor_rotation(unreal.Rotator(0, 0, 0), False)
    bx = ce.get_editor_property("box")
    ext = bx.get_unscaled_box_extent()
    bx.set_box_extent(unreal.Vector(ext.x, (mx.y - mn.y) * 0.4, ext.z))
    snap(bowl, "W")
    snap(find("Door_Wood"), "W", -15)
    mn, mx = bounds(shelf)
    set_on(micro, shelf, (mn.x + mx.x) * 0.5, (mn.y + mx.y) * 0.5)

    # ---- parede leste (janelas, prateleira, vasos)
    for w in ("Window_Curtain", "Window_Flowers"):
        snap(find(w), "E", -15)
    win2 = find("Window_Flowers_2")
    mn, mx = bounds(win2)
    dx = unreal.Vector(-1700 - (mn.x + mx.x) * 0.5, 0, 0)     # saía de cima da porta vermelha
    move(win2, dx); move(dep["WindowSun_2"], dx)
    snap(win2, "E", -15)
    mn, mx = bounds(shelf_e)                                   # a prateleira atravessava a janela da cortina
    move(shelf_e, unreal.Vector(560 - (mn.x + mx.x) * 0.5, 0, 0))
    snap(shelf_e, "E")
    snap(plant1, "E")
    mn, mx = bounds(plant2)                                    # vaso 2 entrava na porta vermelha
    move(plant2, unreal.Vector(900 - (mn.x + mx.x) * 0.5, 0, 0))
    snap(plant2, "E")
    snap(stool_s, "E", 30)

    # ---- objetos de cima: no tampo de verdade (o traço do build falhou e eles ficaram no chão, dentro do móvel)
    set_on(toaster, island, 1150, -150, yaw=0.0)    # a cuba da pia ocupa quase todo o balcão: torradeira vai para a ilha
    set_on(blender, island, 900, -650)

    # ---- pontos de queijo sobre os móveis e spawns encostados
    def cheese(k, base, x, y):
        z = top_at(base, x, y, 40.0)
        dep[k].set_actor_location(unreal.Vector(x, y, z + 5), False, False)
    cheese("CheeseSpawn_01", dining, -1250, 1150)
    cheese("CheeseSpawn_02", island, 900, 200)
    mn, mx = bounds(sink)
    # pia: o ponto fica acima do tampo; o queijo desce por traço no jogo e para na superfície (borda ou cuba)
    dep["CheeseSpawn_03"].set_actor_location(unreal.Vector(mn.x + 120, 250, mx.z + 10), False, False)
    mn, mx = bounds(shelf)
    cheese("CheeseSpawn_04", shelf, mx.x - 80, (mn.y + mx.y) * 0.5)      # ao lado do micro-ondas, não dentro dele
    # pontos de nascimento que ficaram dentro de móvel depois do ajuste
    for k, (x, y, z) in {"RatSpawn_00": (-1700, -1100, 30), "RatSpawn_02": (-2060, 1500, 30), "RatSpawn_03": (-800, -1250, 30),
                         "RatSpawn_05": (300, 1400, 30), "RatSpawn_06": (1300, -1250, 30), "RatSpawn_07": (1700, 400, 30),
                         "RatSpawn_10": (-1800, 470, 30), "CheeseSpawn_05": (-1950, -1180, 0), "CheeseSpawn_06": (2000, 1350, 0),
                         "CheeseSpawn_07": (1600, -1250, 0)}.items():
        dep[k].set_actor_location(unreal.Vector(x, y, z), False, False)

    # NavLink dos bots: sempre 60 cm à frente do volume de escalada, no chão (como no build)
    for a in ACTS:
        l = lab(a)
        if l.startswith("NavLink_Climb_") and l[8:] in dep:
            cv = dep[l[8:]]
            yaw = cv.get_actor_rotation().yaw
            n = unreal.Vector(unreal.MathLibrary.cos(unreal.MathLibrary.degrees_to_radians(yaw)), unreal.MathLibrary.sin(unreal.MathLibrary.degrees_to_radians(yaw)), 0)
            c = cv.get_actor_location()
            a.set_actor_location(unreal.Vector(c.x + n.x * 60, c.y + n.y * 60, 5), False, False)
            links = a.get_editor_property("point_links")
            for k in links:     # ponta de cima: 180 cm para dentro do móvel, na altura do topo
                r = k.get_editor_property("right")
                k.set_editor_property("right", unreal.Vector(-n.x * 180, -n.y * 180, r.z))
            a.set_editor_property("point_links", links)
            log("%s -> %s" % (l, a.get_actor_location()))
    log("geladeira agora em %s" % fridge.get_actor_location())
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    ok = unreal.EditorLoadingAndSavingUtils.save_map(world, MAP)
    log("RATAZANA_FIX_DONE salvo=%s" % ok)


main()

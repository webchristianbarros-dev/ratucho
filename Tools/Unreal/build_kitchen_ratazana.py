"""
RATAZANA — monta a cozinha GRANDE com os modelos próprios (SM_RZ_*), num mapa novo:
  /Game/Ratucho/Maps/Levels/L_CozinhaRatazana   (o mapa antigo L_Cozinha fica intacto até a troca ser aprovada)

Sala 60 x 44 m (meia-largura RX=3000, RY=2200), pé-direito 22 m. Escala do mundo 8x a real.
Piso de lajotas (xadrez, tábuas na área da mesa), paredes do kit (reboco, azulejo, tijolo), janelas e portas,
móveis encostados + ilha e mesa no centro, buracos de rato (túneis), spawns, queijo, luzes e navegação.
Objetos em cima de móveis são apoiados por traço de colisão (não flutuam).

Uso: UnrealEditor-Cmd.exe Ratucho.uproject -run=pythonscript -script="Tools/Unreal/build_kitchen_ratazana.py"
"""
import math
import os
import unreal

_src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "build_kitchen_tripo.py")
_code = open(_src, encoding="utf-8").read()
_code = _code[:_code.rfind("\nbuild()")]           # só as funções auxiliares
_g = {"__file__": _src, "__name__": "kitchen_helpers"}
exec(compile(_code, _src, "exec"), _g)
LES, EAS, EAL, box, solid_mi, climb, tunnel, spawn_point, cheese_point, rgb, log = (_g[k] for k in (
    "LES", "EAS", "EAL", "box", "solid_mi", "climb", "tunnel", "spawn_point", "cheese_point", "rgb", "log"))

MAP = "/Game/Ratucho/Maps/Levels/L_CozinhaRatazana"
RZ = "/Game/Ratucho/Assets/Ratazana/Kitchen/"
RX, RY, RH = 3000.0, 2200.0, 2200.0


def asset(name):
    return unreal.load_asset(RZ + name)


def size_of(name):
    b = asset(name).get_bounding_box()
    return (b.max.x - b.min.x, b.max.y - b.min.y, b.max.z - b.min.z)


def place(name, label, loc, yaw=0.0, scale=(1.0, 1.0, 1.0), folder="Kitchen", collision=True):
    m = asset(name)
    if not m:
        log("faltando " + name); return None
    a = EAS.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(*loc), unreal.Rotator(0, 0, yaw))
    a.set_actor_label(label); a.set_folder_path(folder)
    a.set_actor_scale3d(unreal.Vector(*scale))
    a.static_mesh_component.set_static_mesh(m)
    if not collision:
        a.static_mesh_component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    return a


def world():
    return unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()


def trace(a, b, ignore=None):
    hit = unreal.SystemLibrary.line_trace_single(world(), unreal.Vector(*a), unreal.Vector(*b), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
                                                 True, ignore or [], unreal.DrawDebugTrace.NONE, True)
    if hit is None:
        return None
    t = hit.to_tuple()
    blocking = t[0]
    if not blocking:
        return None
    return t[4]  # impact point


def top_z(x, y, start=4000.0):
    p = trace((x, y, start), (x, y, -200.0))
    return p.z if p else 0.0


# frente do móvel = +Y local. yaw para encostar em cada parede (a frente olha para dentro da sala)
WALL_YAW = {"N": 90.0, "S": -90.0, "E": 180.0, "W": 0.0}


def against(name, wall, t, z=0.0, gap=10.0, label=None, extra_yaw=0.0, folder="Kitchen"):
    """Encosta o móvel na parede (lado de dentro das paredes, que têm WALL_IN de espessura)."""
    w, d, h = size_of(name)
    if extra_yaw % 180 != 0:
        w, d = d, w
    off = WALL_IN + gap + d / 2
    if wall == "N":   loc = (RX - off, t, z)
    elif wall == "S": loc = (-RX + off, t, z)
    elif wall == "E": loc = (t, RY - off, z)
    else:             loc = (t, -RY + off, z)
    a = place(name, label or name.replace("SM_RZ_", ""), loc, WALL_YAW[wall] + extra_yaw, folder=folder)
    return a, loc, w, d, h


WALL_IN = 300.0    # quanto as paredes do kit (com rodapé/moldura) avançam para dentro


def build_shell():
    # piso: um único bloco contínuo com a lajota xadrez do kit em textura repetida (2x2 lajotas = 6 m)
    world_m = unreal.load_asset("/Game/Ratucho/Materials/Master/M_RatWorld")
    fpath = "/Game/Ratucho/Materials/Instances/MI_RZ_FloorTile"
    floor_m = unreal.load_asset(fpath) if EAL.does_asset_exist(fpath) else unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        "MI_RZ_FloorTile", "/Game/Ratucho/Materials/Instances", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL = unreal.MaterialEditingLibrary
    MEL.set_material_instance_parent(floor_m, world_m)
    MEL.set_material_instance_texture_parameter_value(floor_m, "BaseTex", unreal.load_asset(RZ + "Textures/T_RZ_FloorTile_D"))
    MEL.set_material_instance_texture_parameter_value(floor_m, "NormalTex", unreal.load_asset("/Engine/EngineMaterials/DefaultNormal"))
    MEL.set_material_instance_vector_parameter_value(floor_m, "Tint", unreal.LinearColor(1.0, 1.0, 1.0, 1.0))
    MEL.set_material_instance_scalar_parameter_value(floor_m, "TileSize", 600.0)
    MEL.set_material_instance_scalar_parameter_value(floor_m, "Roughness", 0.32)
    MEL.set_material_instance_scalar_parameter_value(floor_m, "Specular", 0.6)
    EAL.save_loaded_asset(floor_m)
    box("Floor", (0, 0, -50), (RX * 2 + 400, RY * 2 + 400, 100), floor_m)    # paredes: painel do kit repetido e esticado para fechar cada lado exatamente
    for wall, name in (("N", "SM_RZ_WallTile"), ("S", "SM_RZ_WallBrick"), ("E", "SM_RZ_WallPlaster"), ("W", "SM_RZ_WallPlaster")):
        w, d, h = size_of(name)
        L = (RY if wall in ("N", "S") else RX) * 2
        n = max(1, int(round(L / w)))
        sx = L / (n * w); sz = RH / h
        for i in range(n):
            t = -L / 2 + (i + 0.5) * L / n
            if wall == "N":   loc = (RX - d / 2, t, 0)
            elif wall == "S": loc = (-RX + d / 2, t, 0)
            elif wall == "E": loc = (t, RY - d / 2, 0)
            else:             loc = (t, -RY + d / 2, 0)
            place(name, "Wall_%s_%d" % (wall, i), loc, WALL_YAW[wall], (sx, 1.0, sz), folder="Room/Walls")
    # paredes "de fora" (cubos) para fechar frestas nos cantos e garantir colisão
    out_m = solid_mi("MI_RZ_WallOut", (0.85, 0.75, 0.6), rough=0.9)
    box("Out_N", (RX + 60, 0, RH / 2), (120, RY * 2 + 400, RH), out_m)
    box("Out_S", (-RX - 60, 0, RH / 2), (120, RY * 2 + 400, RH), out_m)
    box("Out_E", (0, RY + 60, RH / 2), (RX * 2 + 400, 120, RH), out_m)
    box("Out_W", (0, -RY - 60, RH / 2), (RX * 2 + 400, 120, RH), out_m)
    ceil_m = solid_mi("MI_RZ_Ceiling", (0.9, 0.84, 0.74), rough=0.9)
    box("Ceiling", (0, 0, RH + 40), (RX * 2 + 400, RY * 2 + 400, 80), ceil_m)


def on_wall(name, wall, t, z, label):
    """Janela/porta encostada na superfície real da parede (achada por traço horizontal)."""
    w, d, h = size_of(name)
    if wall == "E":
        p = trace((t, 0, z + h / 2), (t, RY + 200, z + h / 2)); s = (p.y if p else RY - WALL_IN) - d / 2 + 20
        loc = (t, s, z)
    elif wall == "W":
        p = trace((t, 0, z + h / 2), (t, -RY - 200, z + h / 2)); s = (p.y if p else -RY + WALL_IN) + d / 2 - 20
        loc = (t, s, z)
    elif wall == "N":
        p = trace((0, t, z + h / 2), (RX + 200, t, z + h / 2)); s = (p.x if p else RX - WALL_IN) - d / 2 + 20
        loc = (s, t, z)
    else:
        p = trace((0, t, z + h / 2), (-RX - 200, t, z + h / 2)); s = (p.x if p else -RX + WALL_IN) + d / 2 - 20
        loc = (s, t, z)
    return place(name, label, loc, WALL_YAW[wall], folder="Room/WindowsDoors", collision=(z < 10))


def on_top(name, x, y, yaw, label, lift=2.0):
    z = top_z(x, y)
    return place(name, label, (x, y, z + lift), yaw, folder="Kitchen/Decor")


def build():
    if not EAL.does_asset_exist(MAP):
        LES.new_level(MAP)
    if not LES.load_level(MAP):
        raise RuntimeError("não abriu " + MAP)
    doomed = [a for a in EAS.get_all_level_actors() if not isinstance(a, (unreal.WorldSettings, unreal.Brush)) or isinstance(a, unreal.NavMeshBoundsVolume)]
    EAS.destroy_actors(doomed)
    ws = world().get_world_settings()
    try:
        ws.set_editor_property("default_game_mode", unreal.load_class(None, "/Script/Ratucho.RatuchoGameMode"))
    except Exception as e:
        log("game mode: %s" % e)

    build_shell()

    # ---- parede norte (fundo): geladeira, fogão com coifa, pia longa com armário em cima, trilho de panelas
    fr, frl, frw, _, frh = against("SM_RZ_Fridge", "N", -1500)
    st, stl, stw, _, sth = against("SM_RZ_Stove", "N", -1500 + frw / 2 + 60 + size_of("SM_RZ_Stove")[0] / 2)
    hood_w, hood_d, hood_h = size_of("SM_RZ_Hood")
    against("SM_RZ_Hood", "N", stl[1], z=sth + 520, label="Hood")
    sk, skl, skw, _, skh = against("SM_RZ_SinkCounter", "N", stl[1] + stw / 2 + 60 + size_of("SM_RZ_SinkCounter")[0] / 2)
    against("SM_RZ_WallCabinet", "N", skl[1], z=1250, label="WallCabinet")
    against("SM_RZ_PanRail", "N", skl[1] + skw / 2 + 650, z=950, label="PanRail")
    # ---- parede oeste: estante baixa, carrinho, lixeira e tigela do pet
    ls, lsl, lsw, _, lsh = against("SM_RZ_LowShelf", "W", -1800)
    against("SM_RZ_Cart", "W", lsl[0] + lsw / 2 + 400)
    against("SM_RZ_TrashCan", "W", 2300)
    against("SM_RZ_PetBowl", "W", 1500)
    against("SM_RZ_WallShelf", "W", -1800, z=1150, label="WallShelf_W")
    # ---- parede sul: porta vermelha, barril com caixote, caixote, saco de papel
    against("SM_RZ_BarrelCrate", "S", -1300)
    against("SM_RZ_Crate", "S", 300)
    against("SM_RZ_PaperBag", "S", 800)
    # ---- parede leste (janelas): prateleira e vaso
    against("SM_RZ_WallShelf", "E", 0, z=1150, label="WallShelf_E")
    against("SM_RZ_PlantPot", "E", 2300)
    against("SM_RZ_PlantPot", "E", -2300, label="PlantPot_2")
    # ---- centro: mesa de jantar (piso de tábuas) e ilha com banquetas
    place("SM_RZ_DiningSet", "DiningSet", (-1250, 1150, 0), 180)
    place("SM_RZ_Island", "Island", (900, -200, 0), 0)
    iw = size_of("SM_RZ_Island")
    place("SM_RZ_Stool", "Stool_1", (900 - iw[0] / 2 - 300, -700, 0), 0)
    place("SM_RZ_Stool", "Stool_2", (900 - iw[0] / 2 - 300, 300, 0), 0)
    place("SM_RZ_StoolSmall", "StoolSmall", (-200, 1700, 0), 20)

    # ---- janelas e portas (na superfície real das paredes)
    on_wall("SM_RZ_WindowCurtain", "E", -500, 900, "Window_Curtain")
    on_wall("SM_RZ_WindowFlowers", "E", 1500, 950, "Window_Flowers")
    on_wall("SM_RZ_WindowFlowers", "E", -2100, 950, "Window_Flowers_2")
    on_wall("SM_RZ_WindowRound", "S", -300, 1250, "Window_Round")
    on_wall("SM_RZ_DoorRed", "S", 1600, 0, "Door_Red")
    on_wall("SM_RZ_DoorWood", "W", 700, 0, "Door_Wood")

    # ---- objetos em cima dos móveis (apoiados por traço)
    on_top("SM_RZ_Microwave", lsl[0], lsl[1], 0, "Microwave")
    on_top("SM_RZ_Toaster", skl[0], skl[1] + 500, 90, "Toaster")
    on_top("SM_RZ_Blender", 900, -700, 0, "Blender")

    # ---- buracos de rato (túneis ligados por dentro dos móveis)
    hole_mi = solid_mi("MI_TunnelHole", (0.02, 0.015, 0.01), rough=1.0)
    holes = [("Tunnel_Pia", "Pia", (skl[0] - size_of("SM_RZ_SinkCounter")[1] / 2 - 30, skl[1] - 300), 180),
             ("Tunnel_Estante", "Estante", (lsl[0], lsl[1] + size_of("SM_RZ_LowShelf")[1] / 2 + 30), 90),
             ("Tunnel_Ilha", "Ilha", (900 - iw[0] / 2 - 30, -200), 180),
             ("Tunnel_Barril", "Barril", (-RX + WALL_IN + 520, -1300), 0),
             ("Tunnel_Geladeira", "Geladeira", (frl[0] - size_of("SM_RZ_Fridge")[1] / 2 - 30, frl[1]), 180)]
    for i, (lab, disp, (x, y), yaw) in enumerate(holes):
        tunnel(lab, disp, (x, y), yaw, i, hole_mi)

    # ---- spawns e queijo
    spots = [(-2200, -1500), (-2200, 0), (-2200, 1500), (-800, -1600), (0, 0), (0, 1500), (1500, -1500), (2000, 400),
             (1700, 1700), (-500, -400), (-1800, 600), (600, 1300)]
    for i, (x, y) in enumerate(spots):
        spawn_point("RatSpawn_%02d" % i, (x, y, 30))
    cheese = [(0, 0, 0), (-1250, 1150, top_z(-1250, 1150)), (900, 200, top_z(900, 200)), (skl[0], skl[1] - 600, top_z(skl[0], skl[1] - 600)),
              (lsl[0] + 200, lsl[1], top_z(lsl[0] + 200, lsl[1])), (-2000, -1200, 0), (2200, 1600, 0), (1500, -1600, 0), (-600, 1800, 0)]
    for i, c in enumerate(cheese):
        cheese_point("CheeseSpawn_%02d" % i, c)
    ps = EAS.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(0, -400, 100), unreal.Rotator(0, 0, 0)); ps.set_folder_path("Gameplay")
    # escalada (bots) nas faces maiores
    for lab, a, n_yaw, w, h in (("Climb_Pia", skl, 180, skw, skh), ("Climb_Geladeira", frl, 180, frw, frh), ("Climb_Estante", lsl, 90, lsw, lsh)):
        d = size_of({"Climb_Pia": "SM_RZ_SinkCounter", "Climb_Geladeira": "SM_RZ_Fridge", "Climb_Estante": "SM_RZ_LowShelf"}[lab])[1]
        nx, ny = math.cos(math.radians(n_yaw)), math.sin(math.radians(n_yaw))
        climb(lab, (a[0] + nx * d / 2, a[1] + ny * d / 2), n_yaw, w * 0.8, h)
    nav = EAS.spawn_actor_from_class(unreal.NavMeshBoundsVolume, unreal.Vector(0, 0, RH / 2), unreal.Rotator(0, 0, 0))
    nav.set_actor_label("NavMeshBounds"); nav.set_folder_path("Gameplay")
    nav.set_actor_scale3d(unreal.Vector((RX * 2 + 100) / 200.0, (RY * 2 + 100) / 200.0, RH / 200.0))

    build_lights(skl, stl)
    LES.save_current_level()
    log("RATAZANA_KITCHEN_DONE")


def build_lights(skl, stl):
    sky = EAS.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, RH), unreal.Rotator(0, 0, 0))
    sky.set_actor_label("SkyLight"); sky.set_folder_path("Lighting")
    skc = sky.get_component_by_class(unreal.SkyLightComponent)
    skc.set_mobility(unreal.ComponentMobility.MOVABLE); skc.set_editor_property("real_time_capture", False)
    skc.set_editor_property("source_type", unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    skc.set_editor_property("cubemap", unreal.load_asset("/Engine/EngineMaterials/DefaultCubemap.DefaultCubemap"))
    skc.set_editor_property("intensity", 2.4); skc.set_editor_property("light_color", rgb(205, 222, 255))
    # luz principal do teto + preenchimentos quentes
    for i, (x, y, inten) in enumerate(((0, 0, 220000.0), (-1300, 1100, 120000.0), (1500, -800, 120000.0))):
        s = EAS.spawn_actor_from_class(unreal.SpotLight, unreal.Vector(x, y, RH - 80), unreal.Rotator(0, -90, 0))
        s.set_actor_label("CeilingLamp_%d" % i); s.set_folder_path("Lighting")
        c = s.get_component_by_class(unreal.SpotLightComponent)
        c.set_mobility(unreal.ComponentMobility.MOVABLE); c.set_editor_property("intensity", inten)
        c.set_editor_property("attenuation_radius", 6500.0); c.set_editor_property("outer_cone_angle", 70.0)
        c.set_editor_property("inner_cone_angle", 35.0); c.set_editor_property("light_color", rgb(255, 236, 214))
        c.set_editor_property("cast_shadows", i == 0); c.set_editor_property("source_radius", 80.0)
    for i, (x, y) in enumerate(((-2000, -1400), (2000, -1400), (-2000, 1400), (2000, 1400))):
        p = EAS.spawn_actor_from_class(unreal.PointLight, unreal.Vector(x, y, RH - 600), unreal.Rotator(0, 0, 0))
        p.set_actor_label("WarmFill_%d" % i); p.set_folder_path("Lighting")
        c = p.get_component_by_class(unreal.PointLightComponent)
        c.set_mobility(unreal.ComponentMobility.MOVABLE); c.set_editor_property("intensity", 4000.0)
        c.set_editor_property("attenuation_radius", 3600.0); c.set_editor_property("cast_shadows", False)
        c.set_editor_property("light_color", rgb(255, 222, 195))
    # "sol" entrando pelas janelas pintadas da parede leste: luz retangular diante de cada janela
    for i, (x, z) in enumerate(((-500, 1300), (1500, 1300), (-2100, 1300))):
        r = EAS.spawn_actor_from_class(unreal.RectLight, unreal.Vector(x, RY - WALL_IN - 150, z), unreal.Rotator(0, -35, -90))
        r.set_actor_label("WindowSun_%d" % i); r.set_folder_path("Lighting")
        c = r.get_component_by_class(unreal.RectLightComponent)
        c.set_mobility(unreal.ComponentMobility.MOVABLE); c.set_editor_property("intensity", 26000.0)
        c.set_editor_property("attenuation_radius", 5000.0); c.set_editor_property("source_width", 900.0)
        c.set_editor_property("source_height", 800.0); c.set_editor_property("barn_door_angle", 55.0)
        c.set_editor_property("light_color", rgb(255, 228, 185)); c.set_editor_property("cast_shadows", i == 0)
    # luz quente sob o armário da pia
    u = EAS.spawn_actor_from_class(unreal.RectLight, unreal.Vector(skl[0] - 100, skl[1], 1200), unreal.Rotator(0, -90, 0))
    u.set_actor_label("UnderCabinet"); u.set_folder_path("Lighting")
    c = u.get_component_by_class(unreal.RectLightComponent)
    c.set_mobility(unreal.ComponentMobility.MOVABLE); c.set_editor_property("intensity", 12000.0)
    c.set_editor_property("attenuation_radius", 1500.0); c.set_editor_property("source_width", 1400.0)
    c.set_editor_property("source_height", 200.0); c.set_editor_property("light_color", rgb(255, 210, 160)); c.set_editor_property("cast_shadows", False)
    fog = EAS.spawn_actor_from_class(unreal.ExponentialHeightFog, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
    fog.set_actor_label("KitchenHaze"); fog.set_folder_path("Lighting")
    fc = fog.get_component_by_class(unreal.ExponentialHeightFogComponent)
    for k, v in (("fog_density", 0.004), ("fog_height_falloff", 0.05), ("fog_inscattering_luminance", unreal.LinearColor(0.2, 0.22, 0.26, 1.0)), ("start_distance", 400.0)):
        try:
            fc.set_editor_property(k, v)
        except Exception as e:
            log("névoa %s: %s" % (k, e))
    for i, (loc, radius) in enumerate((((0, 0, 600), 5000.0), ((2000, -1400, 900), 2500.0), ((-2000, 1300, 900), 2500.0))):
        rc = EAS.spawn_actor_from_class(unreal.SphereReflectionCapture, unreal.Vector(*loc), unreal.Rotator(0, 0, 0))
        rc.set_actor_label("ReflectionCapture_%d" % i); rc.set_folder_path("Lighting")
        rc.get_component_by_class(unreal.SphereReflectionCaptureComponent).set_editor_property("influence_radius", radius)
    ppv = EAS.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(0, 0, 500), unreal.Rotator(0, 0, 0))
    ppv.set_actor_label("PostProcess_Global"); ppv.set_folder_path("Lighting"); ppv.set_editor_property("unbound", True)
    s = ppv.get_editor_property("settings")
    for k, v in (("auto_exposure_bias", 0.9), ("bloom_intensity", 0.7), ("bloom_threshold", 1.2), ("vignette_intensity", 0.4),
                 ("ambient_occlusion_intensity", 0.85), ("ambient_occlusion_radius", 200.0), ("white_temp", 6700.0)):
        try:
            s.set_editor_property("override_" + k, True); s.set_editor_property(k, v)
        except Exception as e:
            log("ppv %s: %s" % (k, e))
    for k, v in (("color_saturation", (1.1, 1.1, 1.1, 1.0)), ("color_contrast", (1.08, 1.08, 1.08, 1.0))):
        s.set_editor_property("override_" + k, True); s.set_editor_property(k, unreal.Vector4(*v))
    ppv.set_editor_property("settings", s)


build()

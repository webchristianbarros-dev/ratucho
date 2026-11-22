"""RATAZANA — auditoria de móveis que entram um no outro (ou na parede) no mapa da cozinha.

1) Pares de móveis cujas caixas (AABB, mundo) se interpenetram mais que TOL cm nos três eixos.
2) Parede: pelos vértices reais de cada móvel, quanto ele afunda além da face interna da parede
   (perfil lido dos vértices dos Wall_*, por faixa de 50 cm de altura).
Também lista túneis, pontos de escalada e de queijo (atores que dependem da posição dos móveis).
Saída: Saved/overlap_audit.json. (Traço de colisão não funciona no commandlet.)
UnrealEditor-Cmd.exe Ratucho.uproject -run=pythonscript -script=Tools/Unreal/audit_overlaps.py
"""
import json
import os
import unreal

MAP = "/Game/Ratucho/Maps/Levels/L_CozinhaRatazana"
TOL = 4.0
BAND = 50.0
SKIP_PREFIX = ("Floor", "Ceiling", "Out_", "NavMesh", "PostProcess", "Wall_")


def verts_of(a):
    m = a.static_mesh_component.static_mesh
    xf = a.get_actor_transform()
    out = []
    for s in range(m.get_num_sections(0)):
        sec = unreal.ProceduralMeshLibrary.get_section_from_static_mesh(m, 0, s)
        out += [xf.transform_location(v) for v in sec[0]]
    return out


def inward(wall, w):
    return {"N": -w.x, "S": w.x, "E": -w.y, "W": w.y}[wall]


def main():
    unreal.EditorLoadingAndSavingUtils.load_map(MAP)
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    acts = sub.get_all_level_actors()
    # perfil das paredes
    prof = {}
    for a in acts:
        lab = a.get_actor_label()
        if lab.startswith("Wall_") and isinstance(a, unreal.StaticMeshActor):
            wall = lab.split("_")[1]
            for w in verts_of(a):
                b = int(w.z // BAND)
                v = inward(wall, w)
                if v > prof.setdefault(wall, {}).get(b, -1e9):
                    prof[wall][b] = v
    items, others = [], []
    for a in acts:
        lab = a.get_actor_label()
        if lab.startswith(("Tunnel", "Climb", "CheeseSpawn", "RatSpawn", "WindowSun", "UnderCabinet")):
            l = a.get_actor_location()
            others.append({"label": lab, "loc": [round(l.x), round(l.y), round(l.z)], "yaw": round(a.get_actor_rotation().yaw)})
        if not isinstance(a, unreal.StaticMeshActor):
            continue
        if "RZ_Old" in [str(t) for t in a.tags] or a.get_editor_property("hidden"):
            continue
        comp = a.static_mesh_component
        m = comp.static_mesh
        if not m or not comp.is_visible() or lab.startswith(SKIP_PREFIX):
            continue
        o, e = a.get_actor_bounds(False)
        pen = {}
        for w in verts_of(a):
            b = int(w.z // BAND)
            for wall, p in prof.items():
                if b in p:
                    d = inward(wall, w) - p[b]   # < 0: vértice além da face da parede
                    if d < pen.get(wall, 0.0):
                        pen[wall] = d
        items.append({"label": lab, "path": a.get_path_name(), "mesh": m.get_name(), "min": [o.x - e.x, o.y - e.y, o.z - e.z], "max": [o.x + e.x, o.y + e.y, o.z + e.z],
                      "loc": [a.get_actor_location().x, a.get_actor_location().y, a.get_actor_location().z],
                      "yaw": a.get_actor_rotation().yaw, "scale": a.get_actor_scale3d().x,
                      "wallpen": {k: round(-v, 1) for k, v in pen.items() if v < -TOL}})
    pairs = []
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            A, B = items[i], items[j]
            pen = [min(A["max"][k], B["max"][k]) - max(A["min"][k], B["min"][k]) for k in range(3)]
            if min(pen) > TOL:
                pairs.append({"a": A["label"], "b": B["label"], "pen": [round(p, 1) for p in pen]})
    # pontos de nascimento dentro de móvel (caixa de rato ~ 80 x 80 x 100)
    for o in others:
        if o["label"].startswith(("RatSpawn", "CheeseSpawn")):
            x, y, z = o["loc"]
            for A in items:
                pen = [min(A["max"][0], x + 40) - max(A["min"][0], x - 40), min(A["max"][1], y + 40) - max(A["min"][1], y - 40),
                       min(A["max"][2], z + 100) - max(A["min"][2], z)]
                if min(pen) > TOL:
                    pairs.append({"a": o["label"], "b": A["label"], "pen": [round(p, 1) for p in pen]})
    face = {w: {str(int(b * BAND)): round(v, 1) for b, v in sorted(p.items())} for w, p in prof.items()}
    out = os.path.join(unreal.Paths.project_saved_dir(), "overlap_audit.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"items": items, "pairs": pairs, "others": others, "wallface": face}, f, indent=1, ensure_ascii=False)
    unreal.log("RATAZANA_OVERLAP_DONE %d itens, %d pares, %d na parede" % (len(items), len(pairs), sum(1 for i in items if i["wallpen"])))


main()

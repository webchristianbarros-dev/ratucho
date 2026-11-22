"""RATAZANA — perfil real das paredes da cozinha (rodapé, lambri, moldura), lido dos vértices das malhas Wall_*.

Para cada parede, em faixas de altura de 50 cm, grava quanto a superfície avança para dentro da sala (a coordenada
mais interna dos vértices). Saída: Saved/wall_profile.json. (Traço de colisão não funciona no commandlet.)
"""
import json
import os
import unreal

MAP = "/Game/Ratucho/Maps/Levels/L_CozinhaRatazana"
BAND = 50.0


def main():
    unreal.EditorLoadingAndSavingUtils.load_map(MAP)
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    prof = {}
    for a in sub.get_all_level_actors():
        lab = a.get_actor_label()
        if not lab.startswith("Wall_") or not isinstance(a, unreal.StaticMeshActor):
            continue
        wall = lab.split("_")[1]
        m = a.static_mesh_component.static_mesh
        xf = a.get_actor_transform()
        for s in range(m.get_num_sections(0)):
            sec = unreal.ProceduralMeshLibrary.get_section_from_static_mesh(m, 0, s)
            verts = sec[0]
            for v in verts:
                w = xf.transform_location(v)
                band = str(int(w.z // BAND))
                inward = {"N": -w.x, "S": w.x, "E": -w.y, "W": w.y}[wall]   # maior = mais para dentro
                key = wall
                prof.setdefault(key, {})
                if band not in prof[key] or inward > prof[key][band]:
                    prof[key][band] = round(inward, 1)
    out = os.path.join(unreal.Paths.project_saved_dir(), "wall_profile.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(prof, f, indent=1)
    unreal.log("RATAZANA_WALLS_DONE")


main()

"""Marca os materiais-mestre usados em personagens com a flag de Skeletal Mesh (senão o jogo usa o material padrão)."""
import unreal
MEL = unreal.MaterialEditingLibrary
for path in ("/Game/Ratucho/Materials/Master/M_TripoPBR", "/Game/Ratucho/Materials/Master/M_TripoPaint"):
    m = unreal.load_asset(path)
    if m:
        m.set_editor_property("used_with_skeletal_mesh", True)
        MEL.recompile_material(m)
        unreal.EditorAssetLibrary.save_loaded_asset(m)
        unreal.log("[RatuchoFix] usage SkeletalMesh em " + path)

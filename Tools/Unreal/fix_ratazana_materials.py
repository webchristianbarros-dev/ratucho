"""Aplica MI_<Nome> nos slots de SK_Pedrinho/Nina/Juno (a atribuição na importação não persistiu)."""
import unreal
DST = "/Game/Ratucho/Characters/Ratazana"
for n in ("Pedrinho", "Nina", "Juno"):
    sk = unreal.load_asset("%s/SK_%s" % (DST, n))
    mi = unreal.load_asset("/Game/Ratucho/Materials/Tripo/MI_%s" % n)
    if not sk or not mi:
        unreal.log_warning("[RatFix] faltando %s %s %s" % (n, sk, mi))
        continue
    sk.modify()
    new = []
    for m in sk.get_editor_property("materials"):
        m.set_editor_property("material_interface", mi)
        new.append(m)
    sk.set_editor_property("materials", new)
    unreal.EditorAssetLibrary.save_loaded_asset(sk, only_if_is_dirty=False)
    got = [m.get_editor_property("material_interface").get_name() for m in sk.get_editor_property("materials")]
    unreal.log("[RatFix] %s -> %s" % (n, got))

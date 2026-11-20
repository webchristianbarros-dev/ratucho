"""RATAZANA — acerto de cor/luz da cozinha (L_CozinhaRatazana), sem remontar o mapa.

Antes: balanço de branco quente (6700 K) + saturação 1,1 + exposição +0,9 e luzes todas alaranjadas -> tudo
"laranja", móveis sem forma e o chão estourado. Agora: branco neutro, saturação natural, mais contraste e
oclusão de ambiente (os volumes dos móveis aparecem) e um pouco menos de exposição.
"""
import unreal

MAP = "/Game/Ratucho/Maps/Levels/L_CozinhaRatazana"
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def log(m):
    unreal.log("[RatLook] " + m)


LES.load_level(MAP)
actors = {a.get_actor_label(): a for a in EAS.get_all_level_actors()}
ppv = actors.get("PostProcess_Global")
s = ppv.get_editor_property("settings")
for k, v in (("auto_exposure_bias", 0.55), ("bloom_intensity", 0.45), ("bloom_threshold", 1.6), ("vignette_intensity", 0.35),
             ("ambient_occlusion_intensity", 1.0), ("ambient_occlusion_radius", 260.0), ("white_temp", 6100.0),
             ("film_slope", 0.9), ("film_toe", 0.58), ("film_shoulder", 0.3)):
    try:
        s.set_editor_property("override_" + k, True); s.set_editor_property(k, v)
    except Exception as e:
        log("ppv %s: %s" % (k, e))
for k, v in (("color_saturation", (1.0, 1.0, 1.0, 1.0)), ("color_contrast", (1.12, 1.12, 1.12, 1.0)),
             ("color_gamma", (1.0, 1.0, 1.0, 1.0))):
    s.set_editor_property("override_" + k, True); s.set_editor_property(k, unreal.Vector4(*v))
ppv.set_editor_property("settings", s)

# luzes de preenchimento menos alaranjadas (a quentura fica nas lâmpadas do teto e no sol da janela)
for label, a in actors.items():
    if label.startswith("WarmFill_"):
        a.get_component_by_class(unreal.PointLightComponent).set_editor_property("light_color", unreal.Color(r=255, g=238, b=222, a=255))
    if label == "SkyLight":
        c = a.get_component_by_class(unreal.SkyLightComponent)
        c.set_editor_property("intensity", 2.0)
        c.set_editor_property("light_color", unreal.Color(r=215, g=228, b=255, a=255))
        c.recapture_sky()
LES.save_current_level()
log("RAT_LOOK_DONE")

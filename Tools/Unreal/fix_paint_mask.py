"""Refaz só o grafo do M_TripoPaint (máscara de tinta nova) sem reimportar nada."""
import os
import unreal

_src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "import_tripo.py")
_g = {"RATUCHO_NO_MAIN": True, "__file__": _src, "__name__": "import_tripo"}
exec(compile(open(_src, encoding="utf-8").read(), _src, "exec"), _g)
m = _g["ensure_paint_master"](_g["tex"](_g["TEX_DST"] + "/T_KitchenKit_D"))
unreal.log("[RatuchoFix] M_TripoPaint refeito: %s" % m.get_path_name())

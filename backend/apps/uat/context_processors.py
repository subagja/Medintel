from .mode import ai_mode, uat_copy, uat_enabled
from .visits import active as visits_active


def uat_mode(request):
    """Tampilkan pita 'Mode UAT' di semua halaman saat data beku aktif."""
    enabled = uat_enabled()
    return {
        "UAT_MODE": enabled,
        "UAT_AI_MODE": ai_mode() if enabled else "",
        "UAT_COPY": uat_copy() if enabled else "",
        "UAT_VISIT_LOG": visits_active() if enabled else False,
    }

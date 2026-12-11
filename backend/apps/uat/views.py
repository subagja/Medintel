from django.http import Http404, HttpResponse
from django.views.decorators.http import require_POST

from . import visits


@require_POST
def visit_event(request):
    """Terima kejadian klik/tab/filter dari browser (mode multi-salinan saja)."""
    if not visits.active():
        raise Http404
    if not request.user.is_authenticated:
        return HttpResponse(status=403)
    event = visits.client_event(request)
    if event is None:
        return HttpResponse(status=400)
    visits.record(event)
    return HttpResponse(status=204)

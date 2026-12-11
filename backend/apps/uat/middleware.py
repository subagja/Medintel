"""Middleware mode multi-salinan.

* Request tanpa salinan (halaman depan, /kontrol/) memakai URLconf sendiri
  yang tidak menyentuh database salinan mana pun.
* Cookie (sesi, CSRF, pesan) diberi path salinannya, mis. /p3/, sehingga
  satu browser bisa login di /p1/ dan /ahli/ tanpa saling menimpa.
"""
from .multi import current_copy, multi_enabled

CONTROL_URLCONF = "apps.uat.control_urls"
CONTROL_COOKIE_PATH = "/kontrol/"


class UatCopyMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not multi_enabled():
            return self.get_response(request)
        copy = current_copy()
        if not copy:
            request.urlconf = CONTROL_URLCONF
        response = self.get_response(request)
        if copy:
            path = request.META.get("SCRIPT_NAME", "").rstrip("/") + "/"
        else:
            path = request.META.get("SCRIPT_NAME", "").rstrip("/") + CONTROL_COOKIE_PATH
        for morsel in response.cookies.values():
            morsel["path"] = path
        return response

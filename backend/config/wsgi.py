"""
WSGI config for config project.

It exposes the WSGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/5.2/howto/deployment/wsgi/
"""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

application = get_wsgi_application()

# Mode UAT online: satu service, banyak salinan data beku (/p1/ .. /ahli/).
from apps.uat.multi import multi_enabled  # noqa: E402

if multi_enabled():
    from apps.uat.wsgi import wrap  # noqa: E402

    application = wrap(application)

"""`migrate` yang aman di mode UAT multi-salinan.

Di mode multi-salinan tidak ada satu database `default`: setiap salinan
punya file SQLite sendiri. Start command lama di Railway
(`python manage.py migrate --noinput && ... gunicorn ...`) dulu langsung
gagal di sini sehingga service tidak pernah menyala. Sekarang `migrate` tanpa
salinan aktif memigrasi setiap salinan yang sudah ada. Di luar mode itu
perintah ini sama persis dengan `migrate` bawaan Django.
"""
from django.core.management.commands.migrate import Command as DjangoMigrate

from apps.uat import multi


class Command(DjangoMigrate):
    def execute(self, *args, **options):
        if not multi.multi_enabled() or multi.current_copy():
            return super().execute(*args, **options)
        existing = [c for c in multi.all_copies() if multi.db_path(c).exists()]
        if not existing:
            self.stdout.write(
                "Mode UAT multi-salinan: belum ada salinan untuk dimigrasi "
                "(buat lewat /kontrol/ atau `manage.py uat_multi reset`)."
            )
            return
        for copy in existing:
            self.stdout.write(f"Migrasi salinan {copy}...")
            with multi.use_copy(copy):
                super().execute(*args, **options)

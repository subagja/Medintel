"""Backend SQLite per salinan UAT.

Satu alias ``default``; file yang dibuka ditentukan saat koneksi dibuat dari
salinan aktif (contextvar di apps/uat/multi.py). Koneksi ditutup di akhir
setiap request (CONN_MAX_AGE=0) dan ditutup ulang bila thread yang sama
berpindah salinan, jadi transaksi, SQL mentah, dan sesi login selalu berada
di file salinan yang sedang dibuka.
"""
from __future__ import annotations

from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from django.db import DEFAULT_DB_ALIAS
from django.db.backends.sqlite3 import base

from apps.uat.multi import current_db_path


class DatabaseWrapper(base.DatabaseWrapper):
    def __init__(self, settings_dict, alias=DEFAULT_DB_ALIAS):
        # Salinan dict sendiri per koneksi (per thread): NAME berubah-ubah.
        super().__init__(dict(settings_dict), alias)
        self._open_path = None

    @staticmethod
    def _target() -> str:
        path = current_db_path()
        if not path:
            raise ImproperlyConfigured(
                "Mode UAT multi-salinan: tidak ada salinan aktif. Buka lewat "
                "/p1/.. /ahli/ atau jalankan perintah lewat `manage.py uat_multi`."
            )
        if "uat" not in Path(path).name.lower():
            raise ImproperlyConfigured(f"File '{path}' bukan database UAT.")
        return path

    def get_connection_params(self):
        self.settings_dict["NAME"] = self._target()
        return super().get_connection_params()

    def get_new_connection(self, conn_params):
        connection = super().get_new_connection(conn_params)
        self._open_path = conn_params["database"]
        return connection

    def ensure_connection(self):
        if self.connection is not None and self._open_path != current_db_path():
            if self.in_atomic_block:
                raise ImproperlyConfigured(
                    "Salinan UAT berganti di tengah transaksi; hentikan."
                )
            self.close()
        super().ensure_connection()

    def close(self):
        super().close()
        if self.connection is None:
            self._open_path = None

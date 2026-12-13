"""Kunci file lintas platform (fcntl hanya ada di Linux/macOS).

Mode multi-salinan berjalan di Railway (Linux). Di Windows (laptop) modul ini
hanya perlu bisa di-import; kunci memakai msvcrt bila tersedia.
"""
from __future__ import annotations

try:  # Linux / macOS
    import fcntl
except ImportError:  # Windows
    fcntl = None
    try:
        import msvcrt
    except ImportError:  # pragma: no cover
        msvcrt = None


def lock(handle, *, blocking: bool = True) -> None:
    """Kunci eksklusif. Non-blocking: BlockingIOError bila sedang dipakai."""
    if fcntl is not None:
        flags = fcntl.LOCK_EX | (0 if blocking else fcntl.LOCK_NB)
        fcntl.flock(handle, flags)
        return
    if msvcrt is not None:
        handle.seek(0)
        mode = msvcrt.LK_LOCK if blocking else msvcrt.LK_NBLCK
        try:
            msvcrt.locking(handle.fileno(), mode, 1)
        except OSError as exc:
            raise BlockingIOError(str(exc)) from exc


def unlock(handle) -> None:
    if fcntl is not None:
        fcntl.flock(handle, fcntl.LOCK_UN)
        return
    if msvcrt is not None:
        try:
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        except OSError:
            pass

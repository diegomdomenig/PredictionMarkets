"""Prediction-market research lab: data clients and storage helpers."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SECRETS = ROOT / "secrets"


def single_instance(name: str):
    """Hold an OS file lock for the life of the process; exit if another instance holds it.

    The lock is released automatically when the process exits (no stale lock files).
    """
    import sys
    DATA.mkdir(parents=True, exist_ok=True)
    fh = open(DATA / f".{name}.lock", "a+")
    try:
        if sys.platform == "win32":
            import msvcrt
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print(f"{name}: another instance is running; exiting")
        sys.exit(0)
    return fh  # keep a reference so the lock lives as long as the caller

"""Bound resource usage of the experimental capture pipeline."""
from pathlib import Path
import shutil

RESERVE_BYTES = 2 * 1024**3
LOG_LIMIT_BYTES = 10 * 1024**2

def disk_ok(path, minimum=RESERVE_BYTES, usage=shutil.disk_usage):
    """Fail closed if the target cannot be measured or falls below reserve."""
    try:
        return usage(path).free >= minimum
    except OSError:
        return False

def rotate_log(path, limit=LOG_LIMIT_BYTES):
    """Rotate a running writer's file by copying tail then truncating in place."""
    p = Path(path)
    if not p.is_file() or p.is_symlink() or p.stat().st_size <= limit:
        return
    with p.open("r+b") as f:
        f.seek(-limit // 2, 2)
        tail = f.read()
        # The writer uses O_APPEND; keep its inode alive.
        f.seek(0)
        f.write(tail)
        f.truncate()

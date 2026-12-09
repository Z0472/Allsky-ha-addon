"""Publish processed native camera frames to Home Assistant's local media mount."""
from contextlib import contextmanager
import fcntl
import os
from pathlib import Path
import pwd
import shutil
import stat
import sys
import time

MEDIA = Path('/media')
CURRENT = Path('/opt/runtime/allsky/tmp/current_images')
CURRENT_DATA = Path('/data/ha-allsky-runtime/current_images')
MARKER = Path('/run/ha-allsky/dashboard-snapshot.enabled')
TEMP_NAME = '.dashboard-snapshot.tmp'
INTERVAL_NS = 30 * 1_000_000_000


@contextmanager
def directory(name, parent=None):
    fd = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
    try:
        yield fd
    finally:
        os.close(fd)


@contextmanager
def media_directory():
    # Bind mounts can share a device with their parent. Check the mount of the
    # opened descriptor so falling back to the container's writable layer is impossible.
    with directory(MEDIA) as media:
        info = Path(f'/proc/self/fdinfo/{media}').read_text().splitlines()
        mount_id = next((line.split()[1] for line in info if line.startswith('mnt_id:')), None)
        with open('/proc/self/mountinfo', encoding='utf-8') as mounts:
            if not any(fields[0] == mount_id and fields[4] == str(MEDIA)
                       for fields in (line.split() for line in mounts)):
                raise OSError('The Home Assistant media directory is not mounted')
        yield media


def prepare():
    owner = pwd.getpwnam('allsky')
    with media_directory() as media:
        created = False
        try:
            os.mkdir('allsky', 0o700, dir_fd=media)
            created = True
        except FileExistsError:
            pass
        with directory('allsky', media) as dest:
            if created:
                os.fchown(dest, owner.pw_uid, owner.pw_gid)
                os.fchmod(dest, 0o755)
            info = os.fstat(dest)
            if info.st_uid != owner.pw_uid or stat.S_IMODE(info.st_mode) != 0o755:
                raise OSError('Expected /media/allsky to be owned by allsky with mode 0755')
    with MARKER.open('x'):
        pass


def owned_file(directory_fd, name):
    try:
        info = os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or info.st_nlink != 1:
        raise OSError(f'Refusing to replace non-owned or linked {name}')
    return info


def publish(source_path):
    if source_path.parent != CURRENT:
        raise OSError('Expected a frame in the native current image directory')
    # The native alias is linked by bootstrap; open its fixed data directory without following links.
    with media_directory() as media, directory('allsky', media) as dest, directory(CURRENT_DATA) as current:
        dest_info = os.fstat(dest)
        if dest_info.st_uid != os.geteuid() or stat.S_IMODE(dest_info.st_mode) != 0o755:
            raise OSError('Unexpected media directory owner or mode')
        try:
            fcntl.flock(dest, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        source_fd = os.open(source_path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=current)
        with os.fdopen(source_fd, 'rb') as source:
            frame = os.fstat(source_fd)
            if not stat.S_ISREG(frame.st_mode) or frame.st_size < 12:
                raise OSError('Expected a complete native image')
            header = source.read(8)
            if header.startswith(b'\xff\xd8\xff'):
                name, trailer = 'latest.jpg', b'\xff\xd9'
            elif header == b'\x89PNG\r\n\x1a\n':
                name, trailer = 'latest.png', b'\0\0\0\0IEND\xaeB`\x82'
            else:
                raise OSError('Expected a JPEG or PNG frame')
            source.seek(-len(trailer), os.SEEK_END)
            if source.read() != trailer:
                raise OSError('Native frame has no end marker')
            existing = owned_file(dest, name)
            if existing:
                now = time.time_ns()
                elapsed = now - existing.st_ctime_ns
                if 0 <= elapsed < INTERVAL_NS:
                    return
                # A Pi may obtain correct time after capture has already started.
                if elapsed >= 0 and frame.st_mtime_ns <= existing.st_mtime_ns <= now:
                    return
            # A process interrupted before rename may leave this one owned staging file.
            if owned_file(dest, TEMP_NAME):
                os.unlink(TEMP_NAME, dir_fd=dest)
            temp = os.open(TEMP_NAME, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600, dir_fd=dest)
            try:
                with os.fdopen(temp, 'wb') as output:
                    source.seek(0)
                    shutil.copyfileobj(source, output)
                    output.flush()
                    os.fchmod(temp, 0o644)
                    os.utime(temp, ns=(frame.st_mtime_ns, frame.st_mtime_ns))
                os.replace(TEMP_NAME, name, src_dir_fd=dest, dst_dir_fd=dest)
            finally:
                try:
                    os.unlink(TEMP_NAME, dir_fd=dest)
                except FileNotFoundError:
                    pass


if __name__ == '__main__':
    try:
        if sys.argv[1] == '--prepare':
            prepare()
        else:
            publish(Path(sys.argv[1]))
    except (OSError, KeyError) as exc:
        print(f'Allsky dashboard snapshot: {exc}', file=sys.stderr)
        sys.exit(1)

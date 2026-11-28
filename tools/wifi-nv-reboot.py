#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Sealed ordinary-file checkpoint for the opt-in direct WLAN boot owner.

Only called by the guarded controller before arming private RMTFS. An old dirty
marker is recoverable only if that owner recorded the pre-arm checkpoint and a
copy of all three checkpoint images still verifies. Never adopt interrupted bytes.
"""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile


NAMES = ('modem_fs1', 'modem_fs2', 'modem_fsg')
IMAGE_SIZE = 8 * 1024 * 1024
CHUNK = 1024 * 1024
OWNER_UID = 0
BOOT_RE = r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}'
SESSION_RE = r'[0-9a-f]{12}'


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def private_directory(path):
    s = path.lstat()
    require(stat.S_ISDIR(s.st_mode) and s.st_uid == OWNER_UID and not s.st_mode & 0o077,
            'Unsafe ordinary NV directory')


def ordinary(path, mode, size=None):
    s = path.lstat()
    require(stat.S_ISREG(s.st_mode) and s.st_uid == OWNER_UID and s.st_nlink == 1
            and stat.S_IMODE(s.st_mode) == mode and (size is None or s.st_size == size),
            'Unsafe ordinary NV file')
    return s


def sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def json_bytes(value):
    return (json.dumps(value, sort_keys=True) + '\n').encode()


def private_json(path, mode):
    s = ordinary(path, mode)
    require(s.st_size <= 8192, 'Oversized NV checkpoint record')
    return json.loads(path.read_bytes())


def valid_hashes(checkpoint):
    require(isinstance(checkpoint, dict) and set(checkpoint) == set(NAMES)
            and all(isinstance(v, str) and re.fullmatch('[0-9a-f]{64}', v)
                    for v in checkpoint.values()), 'Invalid NV checkpoint')
    return checkpoint


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def metadata(path):
    s = ordinary(path, 0o600)
    return {'gid': s.st_gid, 'attributes': {k: os.getxattr(path, k).hex() for k in os.listxattr(path)}}


def write_atomic(path, writer, *, mode=0o600, meta=None):
    fd, name = tempfile.mkstemp(prefix='.' + path.name + '-', dir=path.parent)
    temp = Path(name)
    try:
        with os.fdopen(fd, 'wb') as f:
            writer(f)
            f.flush()
            if meta is not None:
                os.fchown(f.fileno(), OWNER_UID, meta['gid'])
                attrs = meta['attributes']
                for key in set(os.listxattr(f.fileno())) - set(attrs):
                    os.removexattr(f.fileno(), key)
                for key, value in attrs.items():
                    os.setxattr(f.fileno(), key, bytes.fromhex(value))
            os.fchmod(f.fileno(), mode)
            os.fsync(f.fileno())
        os.replace(temp, path)
        sync_directory(path.parent)
    finally:
        temp.unlink(missing_ok=True)


def slice_image(source, destination, progress):
    h = hashlib.sha256()
    for _ in range(IMAGE_SIZE // CHUNK):
        progress()
        block = source.read(CHUNK)
        require(len(block) == CHUNK, 'Short ordinary NV image')
        h.update(block)
        if destination is not None:
            require(destination.write(block) == CHUNK, 'Short ordinary NV write')
    return h.hexdigest()


class Checkpoint:
    def __init__(self, state, work, progress, quiescent):
        self.state = Path(state)
        self.work = Path(work)
        self.progress = progress
        self.quiescent = quiescent
        private_directory(self.state)
        private_directory(self.work)
        self.dirty = self.state / 'dirty.json'
        self.record = self.state / 'work-checkpoint.json'
        self.sealed = self.state / 'nv-clean-checkpoint.bin'
        self.archives = self.state / 'nv-interrupted'

    def lock(self):
        """The caller holds this descriptor for its entire PID-1 invocation."""
        path = self.state / 'nv-checkpoint.lock'
        fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
        try:
            ordinary(path, 0o600)
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return fd
        except BaseException:
            os.close(fd)
            raise

    def current(self):
        files = [self.work / n for n in NAMES]
        identities = [ordinary(p, 0o600, IMAGE_SIZE) for p in files]
        require(len({(s.st_dev, s.st_ino) for s in identities}) == len(NAMES),
                'Aliased ordinary NV images')
        hashes = {}
        for p in files:
            self.progress()
            hashes[p.name] = digest(p)
        return hashes

    def verify_seal(self, hashes):
        ordinary(self.sealed, 0o400, len(NAMES) * IMAGE_SIZE)
        with self.sealed.open('rb') as f:
            for name in NAMES:
                require(slice_image(f, None, self.progress) == hashes[name],
                        'Sealed clean NV copy did not verify')

    def seal(self, hashes):
        def write(f):
            for name in NAMES:
                with (self.work / name).open('rb') as source:
                    require(slice_image(source, f, self.progress) == hashes[name],
                            'Checkpoint changed during sealing')
        write_atomic(self.sealed, write, mode=0o400)
        self.verify_seal(hashes)

    def archive(self, dirty, old_checkpoint, current):
        self.archives.mkdir(mode=0o700, exist_ok=True)
        private_directory(self.archives)
        sync_directory(self.state)
        final = self.archives / dirty['session']
        require(self.archives.stat().st_dev == self.state.stat().st_dev,
                'Interrupted marker cannot be archived atomically')
        if not final.exists():
            with tempfile.TemporaryDirectory(prefix='.capture-', dir=self.archives) as directory:
                stage = Path(directory) / 'complete'
                stage.mkdir(mode=0o700)
                # Record the original ownership/attributes as well as immutable copies.
                meta = {n: metadata(self.work / n) for n in NAMES}
                for name in NAMES:
                    def copy(f, name=name):
                        with (self.work / name).open('rb') as source:
                            require(slice_image(source, f, self.progress) == current[name],
                                    'Interrupted work changed during archival')
                    write_atomic(stage / name, copy, mode=0o400)
                for name, value in (('dirty-before.json', dirty), ('checkpoint-before.json', old_checkpoint),
                                    ('images.json', current), ('metadata.json', meta)):
                    write_atomic(stage / name, lambda f: f.write(json_bytes(value)), mode=0o400)
                sync_directory(stage.parent)
                os.rename(stage, final)
                sync_directory(self.archives)
        private_directory(final)
        require(not os.path.lexists(final / 'dirty-retired.json')
                and private_json(final / 'dirty-before.json', 0o400) == dirty,
                'Interrupted owner archive differs')
        valid_hashes(private_json(final / 'checkpoint-before.json', 0o400))
        hashes = valid_hashes(private_json(final / 'images.json', 0o400))
        require(private_json(final / 'metadata.json', 0o400) == {n: metadata(self.work / n) for n in NAMES},
                'Interrupted copy metadata differs')
        for name in NAMES:
            self.progress()
            ordinary(final / name, 0o400, IMAGE_SIZE)
            require(digest(final / name) == hashes[name], 'Interrupted copy archive did not verify')
        return final

    def prepare(self, boot_id):
        """Return the pre-arm hash set and whether a previous-boot rollback ran."""
        require(isinstance(boot_id, str) and re.fullmatch(BOOT_RE, boot_id), 'Invalid current boot identity')
        self.progress()
        self.quiescent()
        hashes = valid_hashes(private_json(self.record, 0o600))
        current = self.current()
        if not os.path.lexists(self.dirty):
            require(current == hashes, 'Private work checkpoint changed')
            self.seal(hashes)
            return hashes, False
        old = private_json(self.dirty, 0o600)
        require(isinstance(old, dict) and set(old) == {'session', 'boot_id', 'sealed_checkpoint'}
                and isinstance(old['session'], str) and re.fullmatch(SESSION_RE, old['session'])
                and isinstance(old['boot_id'], str) and re.fullmatch(BOOT_RE, old['boot_id'])
                and old['boot_id'] != boot_id, 'Unclean NV lifecycle; operator review required')
        sealed = valid_hashes(old['sealed_checkpoint'])
        self.verify_seal(sealed)
        archived = self.archive(old, hashes, current)
        self.quiescent()
        require(self.current() == current and private_json(self.dirty, 0o600) == old,
                'Interrupted NV owner changed during archival')
        with self.sealed.open('rb') as source:
            for name in NAMES:
                path = self.work / name
                def restore(f, name=name):
                    require(slice_image(source, f, self.progress) == sealed[name],
                            'Sealed checkpoint changed during restore')
                write_atomic(path, restore, meta=metadata(path))
        require(self.current() == sealed, 'Restored ordinary NV differs from seal')
        write_atomic(self.record, lambda f: f.write(json_bytes(sealed)), meta=metadata(self.record))
        self.quiescent()
        require(private_json(self.record, 0o600) == sealed and private_json(self.dirty, 0o600) == old,
                'NV owner or checkpoint changed during rollback')
        # Only the final durable rename retires this dead-boot marker; the seal
        # remains anchored to it across a power loss during any preceding write.
        os.rename(self.dirty, archived / 'dirty-retired.json')
        sync_directory(archived)
        sync_directory(self.state)
        return sealed, True

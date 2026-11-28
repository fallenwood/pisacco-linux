# SPDX-License-Identifier: GPL-2.0-only
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('wifi_nv_reboot', ROOT / 'tools/wifi-nv-reboot.py')
nv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(nv)
BOOT_1 = '00000000-0000-0000-0000-000000000001'
BOOT_2 = '00000000-0000-0000-0000-000000000002'
BOOT_3 = '00000000-0000-0000-0000-000000000003'
SESSION = '000000000001'


class NvRebootTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state = Path(tmp.name) / 'state'
        self.work = Path(tmp.name) / 'work'
        for p in (state, self.work):
            p.mkdir(mode=0o700)
        values = patch.multiple(nv, OWNER_UID=os.geteuid(), IMAGE_SIZE=64, CHUNK=16)
        values.start()
        self.addCleanup(values.stop)
        self.closed = True
        self.m = nv.Checkpoint(state, self.work, lambda: None, self.check_closed)
        self.good = {n: bytes([i]) * nv.IMAGE_SIZE for i, n in enumerate(nv.NAMES, 1)}
        self.changed_name = nv.NAMES[0]
        for n, data in self.good.items():
            self.write_file(self.work / n, data)
        self.hashes = self.m.current()
        self.write_file(self.m.record, nv.json_bytes(self.hashes))

    def write_file(self, path, data, mode=0o600):
        nv.write_atomic(path, lambda f: f.write(data), mode=mode)

    def check_closed(self):
        if not self.closed:
            raise RuntimeError('existing owner')

    def arm_then_interrupt(self):
        self.assertEqual(self.m.prepare(BOOT_1), (self.hashes, False))
        self.marker = {'session': SESSION, 'boot_id': BOOT_1, 'sealed_checkpoint': self.hashes}
        self.write_file(self.m.dirty, nv.json_bytes(self.marker))
        self.interrupted = b'X' * nv.IMAGE_SIZE
        # Like the FD-only proxy: write contents in-place, preserving metadata.
        (self.work / self.changed_name).write_bytes(self.interrupted)

    def test_normal_boot_seals_only_after_clean_checkpoint_matches(self):
        self.assertEqual(self.m.prepare(BOOT_1), (self.hashes, False))
        self.m.verify_seal(self.hashes)
        self.assertEqual(self.m.sealed.stat().st_mode & 0o777, 0o400)
        self.assertFalse(self.m.dirty.exists())
        (self.work / self.changed_name).write_bytes(b'N' * nv.IMAGE_SIZE)
        # A previous graceful shutdown committed this new working state.
        hashes = self.m.current()
        self.write_file(self.m.record, nv.json_bytes(hashes))
        self.assertEqual(self.m.prepare(BOOT_2), (hashes, False))
        self.m.verify_seal(hashes)

    def test_boot_rolls_back_old_dirty_and_archives_original_work_without_adopting_it(self):
        self.arm_then_interrupt()
        self.assertEqual(self.m.prepare(BOOT_2), (self.hashes, True))
        self.assertFalse(self.m.dirty.exists())
        self.assertEqual(self.m.current(), self.hashes)
        self.assertEqual(nv.private_json(self.m.record, 0o600), self.hashes)
        history = self.m.archives / SESSION
        self.assertEqual((history / self.changed_name).read_bytes(), self.interrupted)
        self.assertEqual(nv.private_json(history / 'dirty-retired.json', 0o600), self.marker)

    def test_no_rollback_if_current_boot_or_legacy_marker(self):
        self.arm_then_interrupt()
        with self.assertRaisesRegex(RuntimeError, 'operator review'):
            self.m.prepare(BOOT_1)
        legacy = {key: value for key, value in self.marker.items() if key != 'sealed_checkpoint'}
        self.write_file(self.m.dirty, nv.json_bytes(legacy))
        with self.assertRaisesRegex(RuntimeError, 'operator review'):
            self.m.prepare(BOOT_2)
        self.assertFalse(self.m.archives.exists())
        self.assertEqual((self.work / self.changed_name).read_bytes(), self.interrupted)

    def test_corrupt_or_unexpected_snapshot_never_writes_work(self):
        self.arm_then_interrupt()
        bad = b'!' * (nv.IMAGE_SIZE * len(nv.NAMES))
        self.write_file(self.m.sealed, bad, 0o400)
        with self.assertRaisesRegex(RuntimeError, 'did not verify'):
            self.m.prepare(BOOT_2)
        self.assertTrue(self.m.dirty.exists())
        self.assertFalse(self.m.archives.exists())
        self.assertEqual((self.work / self.changed_name).read_bytes(), self.interrupted)

    def test_no_work_without_offline_owner_or_clean_hashes(self):
        self.closed = False
        with self.assertRaisesRegex(RuntimeError, 'existing owner'):
            self.m.prepare(BOOT_1)
        self.closed = True
        (self.work / self.changed_name).write_bytes(b'A' * nv.IMAGE_SIZE)
        with self.assertRaisesRegex(RuntimeError, 'checkpoint changed'):
            self.m.prepare(BOOT_1)
        self.assertFalse(self.m.sealed.exists())
        self.assertFalse(self.m.dirty.exists())

    def test_resume_on_later_boot_after_failure_during_restore(self):
        self.arm_then_interrupt()
        later = nv.NAMES[1]
        (self.work / later).write_bytes(b'Y' * nv.IMAGE_SIZE)
        real_write = nv.write_atomic

        def fail_second(path, *args, **kwargs):
            if path == self.work / later:
                raise OSError('simulated interruption')
            real_write(path, *args, **kwargs)

        with patch.object(nv, 'write_atomic', side_effect=fail_second), self.assertRaises(OSError):
            self.m.prepare(BOOT_2)
        self.assertTrue(self.m.dirty.exists())
        self.assertEqual((self.work / self.changed_name).read_bytes(), self.good[self.changed_name])
        self.assertEqual(self.m.prepare(BOOT_3), (self.hashes, True))
        self.assertEqual((self.m.archives / SESSION / self.changed_name).read_bytes(), self.interrupted)
        self.assertEqual(self.m.current(), self.hashes)

    def test_partial_cleanup_checkpoint_is_not_used_as_recovery_data(self):
        self.arm_then_interrupt()
        # Simulate reboot before the old owner durably retired its marker.
        pending = self.m.current()
        self.write_file(self.m.record, nv.json_bytes(pending))
        self.assertEqual(self.m.prepare(BOOT_2), (self.hashes, True))
        self.assertEqual(self.m.current(), self.hashes)
        self.assertEqual(nv.private_json(self.m.archives / SESSION / 'checkpoint-before.json', 0o400), pending)

    def test_competing_checkpoint_owner_is_excluded(self):
        first = self.m.lock()
        try:
            with self.assertRaises(BlockingIOError):
                self.m.lock()
        finally:
            os.close(first)

    def test_untrusted_symlink_never_used_as_an_image(self):
        path = self.work / self.changed_name
        path.unlink()
        path.symlink_to(self.work / nv.NAMES[1])
        with self.assertRaisesRegex(RuntimeError, 'Unsafe ordinary NV file'):
            self.m.prepare(BOOT_1)


if __name__ == '__main__':
    unittest.main()

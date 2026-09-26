from pathlib import Path
import stat
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from hydrobox_edge.security import (
    InsecurePermissionsError,
    is_private_mode,
    require_private_file,
)


class FakePath:
    def __init__(self, mode, *, symlink=False):
        self._mode = stat.S_IFREG | mode
        self._symlink = symlink

    def lstat(self):
        return SimpleNamespace(st_mode=self._mode)

    def is_symlink(self):
        return self._symlink


class FileSecurityTests(unittest.TestCase):
    def test_private_mode_rejects_every_group_or_world_capability(self):
        self.assertTrue(is_private_mode(0o600))
        self.assertTrue(is_private_mode(0o700))
        for mode in (0o604, 0o640, 0o660, 0o644, 0o755):
            with self.subTest(mode=oct(mode)):
                self.assertFalse(is_private_mode(mode))

    def test_private_file_validation_is_fail_closed_on_posix(self):
        with patch("hydrobox_edge.security.os.name", "posix"):
            require_private_file(FakePath(0o600))
            with self.assertRaises(InsecurePermissionsError):
                require_private_file(FakePath(0o640))
            with self.assertRaises(InsecurePermissionsError):
                require_private_file(FakePath(0o600, symlink=True))

    def test_non_posix_does_not_emulate_posix_permissions(self):
        path = Path("not-required-on-this-platform")
        with patch("hydrobox_edge.security.os.name", "nt"):
            require_private_file(path)


if __name__ == "__main__":
    unittest.main()

import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


class _FakeApplication:
    program_path = None

    @classmethod
    def GetProgramPath(cls):
        if cls.program_path is None:
            raise RuntimeError("not available")
        return cls.program_path


# tools.project imports RLPy, which exists only inside iClone. Everything but
# RApplication is a placeholder: these tests only build a path.
sys.modules.setdefault("RLPy", mock.MagicMock()).RApplication = _FakeApplication

from tools import project  # noqa: E402

_ASSET = os.path.join("Program", "Assets", "ExternalFiles", "CreateObjectMenu", "StandardPrimitive", "Box.iProp")


class TestPrimitivePath(unittest.TestCase):
    def setUp(self):
        self.application = _FakeApplication
        self.saved = self.application.program_path

    def tearDown(self):
        self.application.program_path = self.saved

    def test_uses_the_running_iclone_when_the_plugin_folder_is_a_link_elsewhere(self):
        root = os.path.join(os.sep, "apps", "iClone 8")
        self.application.program_path = os.path.join(root, "Bin64", "iClone.exe")
        self.assertEqual(project._primitive_path("box"), os.path.join(root, _ASSET))

    def test_accepts_a_program_path_that_is_the_bin_folder(self):
        root = os.path.join(os.sep, "apps", "iClone 8")
        self.application.program_path = os.path.join(root, "Bin64") + os.sep
        self.assertEqual(project._primitive_path("box"), os.path.join(root, _ASSET))

    def test_falls_back_to_the_plugin_location_when_iclone_does_not_answer(self):
        self.application.program_path = None
        plugin_root = os.path.dirname(os.path.dirname(os.path.abspath(project.__file__)))
        root = os.path.normpath(os.path.join(plugin_root, "..", "..", ".."))
        self.assertEqual(project._primitive_path("box"), os.path.join(root, _ASSET))


if __name__ == "__main__":
    unittest.main()

import os
import sys
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.modules.setdefault("RLPy", mock.MagicMock())

from tools import core  # noqa: E402


class TestRlpyNames(unittest.TestCase):
    """Which enum flags this iClone build has: the FBX export options differ between builds and the wiki lists few."""

    def setUp(self):
        fake = types.SimpleNamespace(
            EExportFbxOptions__None=0, EExportFbxOptions_ExportRootMotion=8, EExportFbxOptions_ZeroMotionRoot=16,
            RFileIO=object(), _hidden=1)
        patcher = mock.patch.object(core, "RLPy", fake)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_lists_the_names_that_contain_the_text_with_their_values(self):
        out = core._rlpy_names({"contains": "exportfbxoptions_"})
        self.assertEqual(out["names"], {"EExportFbxOptions__None": 0, "EExportFbxOptions_ExportRootMotion": 8,
                                        "EExportFbxOptions_ZeroMotionRoot": 16})

    def test_gives_a_name_without_a_number_as_its_kind(self):
        out = core._rlpy_names({"contains": "RFile"})
        self.assertEqual(out["names"], {"RFileIO": "object"})

    def test_needs_some_text_to_look_for(self):
        with self.assertRaises(ValueError):
            core._rlpy_names({"contains": " "})


from tools import project  # noqa: E402


class TestExportFbxOptions(unittest.TestCase):
    """The export options are passed by name, so a caller can ask for the motion and not only the pose."""

    def setUp(self):
        self.fake = mock.MagicMock()
        self.fake.EExportFbxOptions__None = 0
        self.fake.EExportFbxOptions2__None = 0
        self.fake.EExportFbxOptions3__None = 0
        self.fake.EExportFbxOptions_ExportRootMotion = 8
        self.fake.EExportFbxOptions_ZeroMotionRoot = 16
        self.fake.EExportFbxOptions2_ResetBoneScale = 4
        self.fake.RFileIO.ExportFbxFile.return_value = self.fake.RStatus.Success
        patcher = mock.patch.object(project, "RLPy", self.fake)
        patcher.start()
        self.addCleanup(patcher.stop)
        obj = mock.MagicMock()
        obj.GetName.return_value = "LS_mio"
        finder = mock.patch.object(project, "find_by_name", return_value=obj)
        finder.start()
        self.addCleanup(finder.stop)
        self.folder = os.path.dirname(os.path.abspath(__file__))

    def test_combines_the_named_options(self):
        project.export_fbx({"name": "LS_mio", "path": os.path.join(self.folder, "x.fbx"),
                            "options": ["ExportRootMotion", "ZeroMotionRoot"], "options2": ["ResetBoneScale"]})
        args = self.fake.RFileIO.ExportFbxFile.call_args[0]
        self.assertEqual((args[2], args[3], args[4]), (24, 4, 0))

    def test_refuses_an_unknown_option_before_exporting(self):
        with self.assertRaises(ValueError):
            project.export_fbx({"name": "LS_mio", "path": os.path.join(self.folder, "x.fbx"), "options": ["NoSuchFlag"]})
        self.fake.RFileIO.ExportFbxFile.assert_not_called()

    def test_without_options_exports_as_before(self):
        project.export_fbx({"name": "LS_mio", "path": os.path.join(self.folder, "x.fbx")})
        args = self.fake.RFileIO.ExportFbxFile.call_args[0]
        self.assertEqual((args[2], args[3], args[4]), (0, 0, 0))


class TestRlpyMemberNames(unittest.TestCase):
    def setUp(self):
        file_io = types.SimpleNamespace(ExportFbxFile=print, SaveMotion=print, LoadMotion=print)
        patcher = mock.patch.object(core, "RLPy", types.SimpleNamespace(RFileIO=file_io))
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_looks_inside_a_class(self):
        out = core._rlpy_names({"contains": "motion", "inside": "RFileIO"})
        self.assertEqual(out["names"], {"LoadMotion": "builtin_function_or_method", "SaveMotion": "builtin_function_or_method"})

    def test_refuses_an_unknown_class(self):
        with self.assertRaises(ValueError):
            core._rlpy_names({"contains": "motion", "inside": "NoSuchClass"})

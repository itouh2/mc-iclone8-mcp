import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# The tool modules import RLPy, which exists only inside iClone.
sys.modules.setdefault("RLPy", mock.MagicMock())

import RLPy  # noqa: E402
from tools import project  # noqa: E402


def _object(object_id, name):
    obj = mock.MagicMock()
    obj.GetID.return_value = object_id
    obj.GetName.return_value = name
    return obj


class TestImportAsset(unittest.TestCase):
    """Two loads of the same file give two objects with the same name; the caller needs to tell them apart."""

    def setUp(self):
        RLPy.RStatus.Success = "success"
        self.old_prop = _object(1, "floor")
        self.new_avatar = _object(2, "CC3_Base_Plus")
        self.loaded = False

        def find_objects(object_type):
            if object_type is RLPy.EObjectType_Avatar:
                return [self.new_avatar] if self.loaded else []
            return [self.old_prop]

        def load_file(_path):
            self.loaded = True
            return "success"

        RLPy.RScene.FindObjects.side_effect = find_objects
        RLPy.RFileIO.LoadFile.side_effect = load_file

    def tearDown(self):
        RLPy.RScene.FindObjects.side_effect = None
        RLPy.RFileIO.LoadFile.side_effect = None

    def call(self, **args):
        with mock.patch.object(project.os.path, "isfile", return_value=True):
            return project.import_asset(dict(path="x.ccAvatar", **args))

    def test_reports_the_objects_the_file_added(self):
        self.assertEqual(self.call()["objects"], ["CC3_Base_Plus"])
        self.new_avatar.SetName.assert_not_called()

    def test_names_the_new_object_when_asked(self):
        self.call(name="mio")
        self.new_avatar.SetName.assert_called_once_with("mio")
        self.old_prop.SetName.assert_not_called()

    def test_refuses_a_name_when_the_file_added_several_objects(self):
        second = _object(3, "hat")
        original = RLPy.RScene.FindObjects.side_effect
        RLPy.RScene.FindObjects.side_effect = lambda t: original(t) + ([second] if self.loaded and t is RLPy.EObjectType_Prop else [])
        with self.assertRaises(RuntimeError):
            self.call(name="mio")


if __name__ == "__main__":
    unittest.main()

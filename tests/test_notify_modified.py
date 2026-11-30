import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# The tool modules import RLPy, which exists only inside iClone.
sys.modules.setdefault("RLPy", mock.MagicMock())

import RLPy  # noqa: E402
from tools import materials, project, transform  # noqa: E402


class TestNotifyModified(unittest.TestCase):
    """A change made through the API stays invisible until iClone is told about it."""

    def setUp(self):
        RLPy.RGlobal.ObjectModified.reset_mock()
        RLPy.RStatus.Success = "success"
        self.obj = mock.MagicMock()
        self.obj.GetName.return_value = "box"

    def test_set_transform_tells_iclone_the_transform_changed(self):
        with mock.patch.object(transform, "find_by_name", return_value=self.obj):
            transform.set_transform({"name": "box", "position": {"x": 100}})
        RLPy.RGlobal.ObjectModified.assert_called_once_with(self.obj, RLPy.EObjectModifiedType_Transform)

    def test_create_primitive_options_tell_iclone_the_transform_changed(self):
        project._apply_options(self.obj, {"name": "box", "scale": {"x": 2}})
        RLPy.RGlobal.ObjectModified.assert_called_once_with(self.obj, RLPy.EObjectModifiedType_Transform)

    def test_naming_alone_does_not_report_a_transform_change(self):
        project._apply_options(self.obj, {"name": "box"})
        RLPy.RGlobal.ObjectModified.assert_not_called()

    def test_set_material_color_tells_iclone_the_material_changed(self):
        component = mock.MagicMock()
        component.AddTextureWeightKey.return_value = "success"
        component.AddDiffuseKey.return_value = "success"
        target = (self.obj, component, 0, "Box", "_1_Default")
        with mock.patch.object(materials, "_material_target", return_value=target):
            materials.set_material_color({"name": "box", "color": {"r": 1, "g": 0, "b": 0}})
        RLPy.RGlobal.ObjectModified.assert_called_once_with(self.obj, RLPy.EObjectModifiedType_Material)


if __name__ == "__main__":
    unittest.main()

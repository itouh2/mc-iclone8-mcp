import math
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# The tool modules import RLPy, which exists only inside iClone.
sys.modules.setdefault("RLPy", mock.MagicMock())

import RLPy  # noqa: E402
from tools import transform  # noqa: E402


class TestRotationFromDegrees(unittest.TestCase):
    """iClone 8.76 returns [matrix, rx, ry, rz] from RMatrix3.FromEulerAngle, not the matrix."""

    def setUp(self):
        self.matrix = object()
        self.quaternion = mock.MagicMock()
        RLPy.RQuaternion.return_value = self.quaternion
        self.from_euler = RLPy.RMatrix3.return_value.FromEulerAngle
        self.from_euler.reset_mock()

    def test_unwraps_the_matrix_when_iclone_returns_a_list(self):
        self.from_euler.return_value = [self.matrix, 0.0, 0.0, 0.0]
        self.assertIs(transform.rotation_from_degrees({"z": 90}), self.quaternion)
        self.quaternion.FromRotationMatrix.assert_called_once_with(self.matrix)

    def test_accepts_a_bare_matrix(self):
        self.from_euler.return_value = self.matrix
        transform.rotation_from_degrees({"z": 90})
        self.quaternion.FromRotationMatrix.assert_called_once_with(self.matrix)

    def test_converts_degrees_to_radians_and_defaults_missing_axes_to_zero(self):
        self.from_euler.return_value = [self.matrix, 0.0, 0.0, 0.0]
        transform.rotation_from_degrees({"z": 90})
        self.from_euler.assert_called_once_with(RLPy.EEulerOrder_XYZ, 0.0, 0.0, math.radians(90))


if __name__ == "__main__":
    unittest.main()

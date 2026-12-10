import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import joblib
import numpy as np

from ann_scale_export import export_ann_scales


def scaler(scales, offsets):
    return SimpleNamespace(scale_=np.array(scales), min_=np.array(offsets))


class AnnScaleExportTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.output = self.root / "out"
        self.template = self.root / "ann.f90"
        self.source = (b"! shifted template; EXP_scale = 123 !\r\n"
                       + Path(__file__).with_name("ann.f90").read_bytes())
        self.template.write_bytes(self.source)
        self.ec = scaler([0.8, .0000577742, .0000028429, .0000122502, .1326765781, .0000888023, .8],
                         [.1, .05242198, .08640178, .09407343, -.31441527, .60085919, .1])
        self.x2 = scaler([.0000023702, .8, .1326765781], [.09430397, .1, -.31441527])

    def save(self, station, xs, ys):
        joblib.dump((xs, ys), self.root / f"{station}-xyscaler.dump")

    def export(self, *stations):
        return export_ann_scales(stations, self.root, self.root, self.output)

    def test_scoped_updates_preserve_other_bytes(self):
        self.ec.scale_[1] = .12345678906
        self.x2.min_[0] = -.456789016
        self.save("RSAC092", self.ec, scaler([.43210987654], [.123456789]))
        self.save("X2_DIS", self.x2, scaler([.76543210987], [-.987654321]))
        expected = self.source
        for before, after, count in [
            (b"0.0000577742", b"0.1234567891", 2),  # EC declaration and override
            (b"0.09430397", b"-0.45678902", 1),     # X2 override only
            (b"0.0001271303", b"0.4321098765", 1),
            (b"emm_OFFSET = 0.10000000", b"emm_OFFSET = 0.12345679", 1),
            (b"0.0151914760", b"0.7654321099", 1),
            (b"-0.57331889", b"-0.98765432", 1),
        ]:
            self.assertEqual(expected.count(before), count)
            expected = expected.replace(before, after)
        self.assertEqual(self.export("X2_DIS", "RSAC092").read_bytes(), expected)
        self.assertEqual(self.template.read_bytes(), self.source)

    def test_conflicting_shared_tide_does_not_replace_previous_export(self):
        self.save("RSAC092", self.ec, scaler([.25], [.1]))
        target = self.export("RSAC092")
        previous = target.read_bytes()
        self.x2.scale_[2] = .5
        self.save("X2_DIS", self.x2, scaler([.75], [.1]))
        with self.assertRaisesRegex(ValueError, "Conflicting shared SFtide"):
            self.export("RSAC092", "X2_DIS")
        self.assertEqual(target.read_bytes(), previous)

    def test_missing_active_override_is_not_replaced_in_a_comment(self):
        self.template.write_bytes(self.source.replace(b"EXP_scale = 0.0000023702;", b"!EXP_scale = 0.0000023702;"))
        self.save("X2_DIS", self.x2, scaler([.75], [.1]))
        with self.assertRaisesRegex(ValueError, "calcX2daily.*EXP"):
            self.export("X2_DIS")
        self.assertFalse(self.output.exists())

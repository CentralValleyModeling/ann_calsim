import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from ann_analysis_gui import AnnAnalysisGUI, TEST_SLICE, TRAIN_SLICE


class TrainingWorkflowTests(unittest.TestCase):
    def test_reports_use_new_models_and_only_selected_stations(self):
        gui = Mock()
        studies = [("base", "input.csv", "output.csv", "", "")]
        settings = {"RSAC092": (64, 12)}
        run = Path("reports") / "ann_run_1"
        with patch("ann_training.train_and_export", return_value=run) as train, \
                patch("ann_analysis_gui.run_pipeline") as report:
            AnnAnalysisGUI._worker(gui, "data", "reports", studies, settings, True)
        train.assert_called_once_with("data", "reports", studies, settings, gui._log,
                                      train_slice=TRAIN_SLICE, test_slice=TEST_SLICE)
        report.assert_called_once_with("data", run, studies, ["RSAC092"], gui._log,
                                       model_dir=run / "models", include_x2=False)

    def test_export_failure_does_not_report_from_prior_models(self):
        gui = Mock()
        with patch("ann_training.train_and_export", side_effect=ValueError("Conflicting shared scale")), \
                patch("ann_analysis_gui.run_pipeline") as report:
            AnnAnalysisGUI._worker(gui, "data", "reports", [], {"X2_DIS": (32, 1)}, True)
        report.assert_not_called()
        self.assertIn("Conflicting shared scale", gui._log.call_args.args[0])

    def test_x2_only_requires_only_x2_pair(self):
        gui = Mock()
        values = ("case", "", "", "x.csv", "y.csv")
        gui.study_rows = [{"vars": [Mock(get=Mock(return_value=v)) for v in values]}]
        with TemporaryDirectory() as root:
            for f in values[3:]:
                (Path(root) / f).touch()
            self.assertEqual(AnnAnalysisGUI._collect_studies(gui, root, ["X2_DIS"]), [values])
            with self.assertRaisesRegex(ValueError, "missing study CSV"):
                AnnAnalysisGUI._collect_studies(gui, root, ["X2_DIS", "RSAC092"])

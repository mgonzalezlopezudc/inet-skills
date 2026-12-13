import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parents[2] / ".agents/skills/omnetpp-result-plotting/scripts/plot_vector.py"


@unittest.skipUnless(importlib.util.find_spec("omnetpp") and importlib.util.find_spec("matplotlib"),
                     "requires the OMNeT++ plotting environment")
class VectorPlotTest(unittest.TestCase):
    def test_single_sample_and_converted_unit(self):
        spec = importlib.util.spec_from_file_location("plot_vector", SCRIPT)
        plot = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(plot)
        with tempfile.TemporaryDirectory() as directory:
            vector = Path(directory) / "single.vec"
            vector.write_text("version 3\nrun Test-1\nvector 1 Net.a delay ETV\nattr unit ms\n1 1 0 1000\n")
            output = vector.with_suffix(".svg")
            for kind in ("line", "step"):
                argv = [str(SCRIPT), str(vector), "--filter", "*", "--kind", kind, "--output", str(output)]
                with self.subTest(kind=kind), patch.object(sys, "argv", argv):
                    with patch.object(plot.plt, "close"):
                        plot.main()
                        axis = plot.plt.gca()
                    try:
                        self.assertEqual("delay [s]", axis.get_ylabel())
                        self.assertEqual([[0.0, 1.0]], axis.collections[0].get_offsets().tolist())
                    finally:
                        plot.plt.close(axis.figure)

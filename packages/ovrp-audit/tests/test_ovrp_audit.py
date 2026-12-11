import json, unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from ovrp_audit import ENGINE_VERSION, evaluate_experiment_v2_1
from ovrp_audit.cli import main

class TestOvrpAudit(unittest.TestCase):
    def test_confirmed_with_chronology(self):
        vals = [0.39, 0.44, 0.51, 0.48, 0.62, 0.55, 0.49, 0.69, 0.53, 0.46]
        res = evaluate_experiment_v2_1(vals, 0.80, "less_than", True, True)
        self.assertEqual(res["verdict"], "CONFIRMADO")
    def test_refuted_without_chronology(self):
        vals = [0.39, 0.44, 0.51, 0.48, 0.62, 0.55, 0.49, 0.69, 0.53, 0.46]
        res = evaluate_experiment_v2_1(vals, 0.80, "less_than", True, False)
        self.assertEqual(res["verdict"], "REFUTADO")
    def test_cli_delivery_gate(self):
        with TemporaryDirectory() as tmp:
            f = Path(tmp) / "res.json"
            f.write_text(json.dumps({"values": [0.4]*10, "threshold": 0.8, "delivery_pcts": [70.0]*10}))
            self.assertEqual(main(["verify", str(f)]), 0)

if __name__ == "__main__":
    unittest.main()

"""R343 Stage-1 wiring regression: adapter training keeps gradients; state write no_grad."""
import inspect
import unittest

from approach.bicyc_lebt import Appr as LEBTAppr


class TestStage1Wiring(unittest.TestCase):
    def test_unrouted_adapt_is_not_no_grad(self):
        src = inspect.getsource(LEBTAppr._adapt_unrouted_quadrature)
        self.assertFalse(src.lstrip().startswith("@torch.no_grad()"))
        self.assertIn("loss.backward()", src)
        self.assertIn("with torch.no_grad():", src)

    def test_routed_adapt_is_not_no_grad(self):
        src = inspect.getsource(LEBTAppr._adapt_routed)
        self.assertFalse(src.lstrip().startswith("@torch.no_grad()"))
        self.assertIn("loss.backward()", src)


if __name__ == "__main__":
    unittest.main(verbosity=2)

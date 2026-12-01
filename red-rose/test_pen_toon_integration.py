import unittest
import numpy as np
from living_pen.toon_ink import shift_chroma_edge, old_cartoon_finish

class ToonIntegrationTests(unittest.TestCase):
    def test_edge_shift(self):
        a = np.array([[1, 2, 3, 4]])
        np.testing.assert_array_equal(shift_chroma_edge(a, 2), [[1, 1, 1, 2]])
        np.testing.assert_array_equal(shift_chroma_edge(a, -2), [[3, 4, 4, 4]])
        np.testing.assert_array_equal(shift_chroma_edge(a, 0), a)

    def test_frame_validation(self):
        for bad in (np.empty((0, 2, 3)), np.full((2, 2, 3), np.nan), np.full((2, 2, 3), 1.5)):
            with self.assertRaises(ValueError):
                old_cartoon_finish(bad)

    def test_no_finish_is_identity(self):
        a = np.random.default_rng(7).random((24, 16, 3)).astype(np.float32)
        np.testing.assert_array_equal(old_cartoon_finish(a, strength=0), a)

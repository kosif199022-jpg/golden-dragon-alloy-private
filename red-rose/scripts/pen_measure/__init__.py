"""pen_measure: the Living Pen's measure-and-correct mind.

Every gate measures the source, turns it into numbers and curves, draws its own version, compares it with the
source, corrects the parameters in a loop until an agreed error bound is met, and writes an error certificate.
Three honesty levels are kept apart in every report:
  exact     - same pixels at the same size/place (vector + residual reproduces the source byte for byte);
  modelled  - new words drawn from a measured font model (checked on held-out words);
  inferred  - hidden parts completed by a model (a best hypothesis with a confidence map, never "the original").
"""

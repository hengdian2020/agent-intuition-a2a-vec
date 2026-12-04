import Mathlib

namespace P10

theorem main (n : ℕ) : (Finset.range n).sum (fun i => i ^ 2) = n * (n - 1) * (2 * n - 1) / 6 := by
  sorry

end P10

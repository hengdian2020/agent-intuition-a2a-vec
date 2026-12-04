import Mathlib

namespace P02

theorem main (n : ℕ) : (Finset.range n).sum (fun i => i) = n * (n - 1) / 2 := by
  exact Finset.sum_range_id n

end P02

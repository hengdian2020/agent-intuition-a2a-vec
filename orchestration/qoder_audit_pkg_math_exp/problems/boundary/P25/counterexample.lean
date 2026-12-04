import Mathlib

theorem counterexample_main : ¬ ((Finset.range 0).sum (fun i : ℕ => i) = 1) := by
  norm_num

import Mathlib

theorem counterexample_main : ¬ (∀ x : ℝ, Real.sqrt (x ^ 2) = x) := by
  intro h
  have h1 := h (-1)
  norm_num at h1

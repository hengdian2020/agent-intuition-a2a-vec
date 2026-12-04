import Mathlib

theorem counterexample_main : ¬ (∀ a b : ℤ, (-a) * b = a * b) := by
  intro h
  have h1 := h 1 1
  norm_num at h1

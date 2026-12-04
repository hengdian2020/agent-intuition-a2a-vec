import Mathlib

theorem counterexample_main : ¬ (∀ a b : ℕ, a - b + b = a) := by
  intro h
  have h1 := h 0 1
  norm_num at h1

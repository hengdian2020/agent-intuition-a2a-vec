import Mathlib

theorem counterexample_main : ¬ (∀ a b : ℤ, a ∣ b → b ∣ a → a = b) := by
  intro h
  have h1 := h (-1) 1 (by norm_num) (by norm_num)
  norm_num at h1

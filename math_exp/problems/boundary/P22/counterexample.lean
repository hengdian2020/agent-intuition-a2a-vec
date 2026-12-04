import Mathlib

theorem counterexample_main : ¬ (∀ x y : ℝ, 0 ≤ x → x ≤ y → Real.sqrt x < Real.sqrt y) := by
  intro h
  have h1 := h 1 1 (by norm_num) (by norm_num)
  exact lt_irrefl _ h1

import Mathlib

example : ¬ (∀ a b : ℤ, (-a) * b = a * b) := by
  intro h
  have h1 := h 1 1
  norm_num at h1


example : ¬ (∀ x y : ℝ, 0 ≤ x → x ≤ y → Real.sqrt x < Real.sqrt y) := by
  intro h
  have h1 := h 1 1 (by norm_num) (by norm_num)
  exact lt_irrefl _ h1


example : ¬ (∀ x : ℝ, Real.sqrt (x ^ 2) = x) := by
  intro h
  have h1 := h (-1)
  norm_num at h1


example : ¬ (∀ a b : ℤ, a ∣ b → b ∣ a → a = b) := by
  intro h
  have h1 := h (-1) 1 (by norm_num) (by norm_num)
  norm_num at h1


example : ¬ ((Finset.range 0).sum (fun i : ℕ => i) = 1) := by
  norm_num


example : ¬ (∀ a b : ℕ, a - b + b = a) := by
  intro h
  have h1 := h 0 1
  norm_num at h1

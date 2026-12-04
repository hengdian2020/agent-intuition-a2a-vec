import Mathlib

namespace P01

theorem main (a b c : ℕ) (h1 : a ∣ b) (h2 : b ∣ c) : a ∣ c := by
  have h : a ∣ b := h1
  exact dvd_trans h h2

end P01

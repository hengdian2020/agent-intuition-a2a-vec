set_option autoImplicit false
import Mathlib

namespace P01

theorem main (a b c : ℕ) (h1 : a ∣ b) (h2 : b ∣ c) : a ∣ c := by
  exact dvd_trans h1 h2

end P01

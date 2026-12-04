import Mathlib

namespace P08

theorem main (a b : ℕ) : Nat.gcd a b * Nat.lcm a b = a * b := by
  rw [Nat.gcd_mul_lcm]

end P08

import Mathlib

namespace P17

theorem main (a b c d n : ℕ) (h1 : Nat.ModEq n a b) (h2 : Nat.ModEq n c d) : Nat.ModEq n (a + c) (b + d) := by
  sorry

end P17

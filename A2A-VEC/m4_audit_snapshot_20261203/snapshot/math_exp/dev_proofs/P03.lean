import Mathlib

namespace P03

theorem main (a b : ℤ) (ha : Even a) (hb : Even b) : Even (a + b) := by
  rcases ha with ⟨x, rfl⟩
  rcases hb with ⟨y, rfl⟩
  exact ⟨x + y, by ring⟩

end P03

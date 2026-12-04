import Mathlib

namespace P04

theorem main (x y : ℝ) (hx : 0 ≤ x) (hxy : x ≤ y) : Real.sqrt x ≤ Real.sqrt y := by
  exact Real.sqrt_le_sqrt hxy

end P04

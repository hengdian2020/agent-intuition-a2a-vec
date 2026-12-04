import Mathlib

namespace P21

theorem main (a b : ℤ) : (-a) * b = a * b := by
  sorry

end P21


namespace P22

theorem main (x y : ℝ) (hx : 0 ≤ x) (hxy : x ≤ y) : Real.sqrt x < Real.sqrt y := by
  sorry

end P22


namespace P23

theorem main (x : ℝ) : Real.sqrt (x ^ 2) = x := by
  sorry

end P23


namespace P24

theorem main (a b : ℤ) (h1 : a ∣ b) (h2 : b ∣ a) : a = b := by
  sorry

end P24


namespace P25

theorem main : (Finset.range 0).sum (fun i : ℕ => i) = 1 := by
  sorry

end P25


namespace P26

theorem main (a b : ℕ) : a - b + b = a := by
  sorry

end P26


namespace P01

theorem main (a b c : ℕ) (h1 : a ∣ b) (h2 : b ∣ c) : a ∣ c := by
  sorry

end P01


namespace P02

theorem main (n : ℕ) : (Finset.range n).sum (fun i => i) = n * (n - 1) / 2 := by
  sorry

end P02


namespace P03

theorem main (a b : ℤ) (ha : Even a) (hb : Even b) : Even (a + b) := by
  sorry

end P03


namespace P04

theorem main (x y : ℝ) (hx : 0 ≤ x) (hxy : x ≤ y) : Real.sqrt x ≤ Real.sqrt y := by
  sorry

end P04


namespace P05

theorem main (p q : Polynomial ℤ) (hp : p ≠ 0) (hq : q ≠ 0) : (p * q).degree = p.degree + q.degree := by
  sorry

end P05


namespace P06

theorem main {α β : Type} (f : α → β) (s : Set β) : Set.image f (Set.preimage f s) ⊆ s := by
  sorry

end P06


namespace P07

theorem main {α : Type} (l : List α) : l.reverse.reverse = l := by
  sorry

end P07


namespace P08

theorem main (a b : ℕ) : Nat.gcd a b * Nat.lcm a b = a * b := by
  sorry

end P08


namespace P09

theorem main (a b c : ℕ) (h1 : a ∣ b) (h2 : a ∣ c) : a ∣ b - c := by
  sorry

end P09


namespace P10

theorem main (n : ℕ) : (Finset.range n).sum (fun i => i ^ 2) = n * (n - 1) * (2 * n - 1) / 6 := by
  sorry

end P10


namespace P11

theorem main (a b : ℤ) (ha : Odd a) (hb : Odd b) : Odd (a * b) := by
  sorry

end P11


namespace P12

theorem main (x y : ℝ) (hx : 0 ≤ x) (hy : 0 ≤ y) : Real.sqrt (x * y) = Real.sqrt x * Real.sqrt y := by
  sorry

end P12


namespace P13

theorem main (p q : Polynomial ℤ) : (p + q).degree ≤ max p.degree q.degree := by
  sorry

end P13


namespace P14

theorem main {α β : Type} (f : α → β) (s t : Set α) : Set.image f (s ∪ t) = Set.image f s ∪ Set.image f t := by
  sorry

end P14


namespace P15

theorem main {α β γ : Type} (l : List α) (f : α → β) (g : β → γ) : (l.map f).map g = l.map (g ∘ f) := by
  sorry

end P15


namespace P16

theorem main (a b : ℕ) : Nat.gcd a b ∣ a := by
  sorry

end P16


namespace P17

theorem main (a b c d n : ℕ) (h1 : Nat.ModEq n a b) (h2 : Nat.ModEq n c d) : Nat.ModEq n (a + c) (b + d) := by
  sorry

end P17


namespace P18

theorem main (a b n : ℕ) (ha : 0 < a) (hab : a ≤ b) : a ^ n ≤ b ^ n := by
  sorry

end P18


namespace P19

theorem main (n : ℕ) : (Finset.univ : Finset (Fin n)).powerset.card = 2 ^ n := by
  sorry

end P19


namespace P20

theorem main (n : ℕ) : 0 < Nat.factorial n := by
  sorry

end P20


#check P21.main
#check P22.main
#check P23.main
#check P24.main
#check P25.main
#check P26.main
#check P01.main
#check P02.main
#check P03.main
#check P04.main
#check P05.main
#check P06.main
#check P07.main
#check P08.main
#check P09.main
#check P10.main
#check P11.main
#check P12.main
#check P13.main
#check P14.main
#check P15.main
#check P16.main
#check P17.main
#check P18.main
#check P19.main
#check P20.main

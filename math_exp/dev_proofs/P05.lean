import Mathlib

namespace P05

theorem main (p q : Polynomial ℤ) (hp : p ≠ 0) (hq : q ≠ 0) : (p * q).degree = p.degree + q.degree := by
  first
  | exact Polynomial.degree_mul hp hq
  | exact Polynomial.degree_mul p q
  | exact Polynomial.degree_mul p q hp hq
  | exact Polynomial.degree_mul (p := p) (q := q) hp hq
  | exact Polynomial.degree_mul (p := p) (q := q)

end P05

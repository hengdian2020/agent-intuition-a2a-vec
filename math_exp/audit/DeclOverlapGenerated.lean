import Mathlib
open Lean Meta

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


partial def canonE (e : Expr) : String :=
  match e with
  | .bvar i => s!"#{i}"
  | .fvar id => s!"?{id.name}"
  | .mvar id => s!"?m{id.name}"
  | .sort l => s!"Sort({l})"
  | .const n ls => s!"{n}@{ls}"
  | .app f a => s!"({canonE f} {canonE a})"
  | .lam _ t b _ => s!"(LAM {canonE t} {canonE b})"
  | .forallE _ t b _ => s!"(FORALL {canonE t} {canonE b})"
  | .letE _ t v b _ => s!"(LET {canonE t} {canonE v} {canonE b})"
  | .lit _ => "LIT"
  | .mdata _ b => canonE b
  | .proj n i e => s!"PROJ({n},{i},{canonE e})"

def headStr (e : Expr) : String :=
  match e.getAppFn.constName? with
  | some n => n.toString
  | none => "?"

partial def canonN (e : Expr) (ctx : Array Name) : String :=
  match e with
  | .bvar i => s!"${ctx[ctx.size - 1 - i]!}"
  | .fvar id => s!"{id.name}"
  | .mvar id => s!"?m{id.name}"
  | .sort l => s!"Sort({l})"
  | .const n ls => s!"{n}@{ls}"
  | .app f a => s!"({canonN f ctx} {canonN a ctx})"
  | .lam n t b _ => s!"(LAM {n} {canonN t ctx} {canonN b (ctx.push n)})"
  | .forallE n t b _ => s!"(FORALL {n} {canonN t ctx} {canonN b (ctx.push n)})"
  | .letE n t v b _ => s!"(LET {n} {canonN t ctx} {canonN v ctx} {canonN b (ctx.push n)})"
  | .lit _ => "LIT"
  | .mdata _ b => canonN b ctx
  | .proj n i e => s!"PROJ({n},{i},{canonN e ctx})"

partial def shape (e : Expr) (d : Nat) : String :=
  if d == 0 then headStr e
  else
    match e with
    | .forallE _ t b _ => s!"FORALL({shape t 0};{shape b (d-1)})"
    | .mdata _ b => shape b d
    | _ =>
      let (_f, args) := e.getAppFnArgs
      let h := headStr e
      if h == "Iff" then s!"IFF({shape args[0]! (d-1)};{shape args[1]! (d-1)})"
      else if h == "And" then s!"AND({shape args[0]! (d-1)};{shape args[1]! (d-1)})"
      else if h == "Or" then s!"OR({shape args[0]! (d-1)};{shape args[1]! (d-1)})"
      else if h == "Not" then s!"NOT({shape args[0]! (d-1)})"
      else if h == "Eq" then s!"EQ({shape args[1]! (d-1)};{shape args[2]! (d-1)})"
      else s!"HEAD({h};{args.size})"

partial def peel (e : Expr) (n : Nat) (accT : Array Expr) (accN : Array Name) :
    Nat × Array Expr × Array Name × Expr :=
  match e with
  | .forallE nm t b _ => peel b (n+1) (accT.push t) (accN.push nm)
  | .mdata _ b => peel b n accT accN
  | _ => (n, accT, accN, e)

partial def collectParts (e : Expr) (ctx : Array Name) (d : Nat)
    (acc : Array String) : Array String :=
  let e := e.consumeMData
  let acc := acc.push (canonN e ctx)
  if d == 0 then acc
  else
    match e with
    | .forallE nm t b _ =>
      collectParts b (ctx.push nm) (d-1) (collectParts t ctx (d-1) acc)
    | .app _ _ =>
      let (_f, args) := e.getAppFnArgs
      args.foldl (fun a x => collectParts x ctx (d-1) a) acc
    | _ => acc

#eval show CoreM Unit from do
  for (id, nm) in [
    ("P01", Name.mkStr2 "P01" "main"),
    ("P02", Name.mkStr2 "P02" "main"),
    ("P03", Name.mkStr2 "P03" "main"),
    ("P04", Name.mkStr2 "P04" "main"),
    ("P05", Name.mkStr2 "P05" "main"),
    ("P06", Name.mkStr2 "P06" "main"),
    ("P07", Name.mkStr2 "P07" "main"),
    ("P08", Name.mkStr2 "P08" "main"),
    ("P09", Name.mkStr2 "P09" "main"),
    ("P10", Name.mkStr2 "P10" "main"),
    ("P11", Name.mkStr2 "P11" "main"),
    ("P12", Name.mkStr2 "P12" "main"),
    ("P13", Name.mkStr2 "P13" "main"),
    ("P14", Name.mkStr2 "P14" "main"),
    ("P15", Name.mkStr2 "P15" "main"),
    ("P16", Name.mkStr2 "P16" "main"),
    ("P17", Name.mkStr2 "P17" "main"),
    ("P18", Name.mkStr2 "P18" "main"),
    ("P19", Name.mkStr2 "P19" "main"),
    ("P20", Name.mkStr2 "P20" "main")
  ] do
    let (ty, used) ← Lean.Meta.MetaM.run' do
      let ci ← getConstInfo nm
      let ty ← instantiateMVars ci.type
      let mut us := #[]
      for c in ty.getUsedConstants do us := us.push c.toString
      pure (ty, us)
    let (n, _binders, bindersN, body) := peel ty 0 #[] #[]
    let parts := collectParts ty #[] 8 #[]
    let line := s!"TARGET\t{id}\t{canonE ty}\t{shape ty 8}\t{n}\t{canonE body}\t{canonN body bindersN}\t{String.intercalate "|" parts.toList}\t{String.intercalate "," used.toList}"
    IO.println line

import Mathlib

namespace P06

theorem main {α β : Type} (f : α → β) (s : Set β) : Set.image f (Set.preimage f s) ⊆ s := by
  intro y hy
  rcases hy with ⟨x, hx, rfl⟩
  exact hx

end P06

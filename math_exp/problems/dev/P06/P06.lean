import Mathlib

namespace P06

theorem main {α β : Type} (f : α → β) (s : Set β) : Set.image f (Set.preimage f s) ⊆ s := by
  sorry

end P06

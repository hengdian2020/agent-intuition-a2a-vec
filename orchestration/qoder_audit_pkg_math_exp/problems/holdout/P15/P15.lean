import Mathlib

namespace P15

theorem main {α β γ : Type} (l : List α) (f : α → β) (g : β → γ) : (l.map f).map g = l.map (g ∘ f) := by
  sorry

end P15

import Mathlib

namespace P07

theorem main {α : Type} (l : List α) : l.reverse.reverse = l := by
  exact List.reverse_reverse l

end P07

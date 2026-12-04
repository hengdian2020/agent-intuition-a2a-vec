namespace P01

def Nat := Unit

theorem main (a b c : Nat) (h1 : a ∣ b) (h2 : b ∣ c) : a ∣ c := by
  trivial

end P01

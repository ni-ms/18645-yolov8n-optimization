import Std
/- Bounds/count model for primary owned packed6 PF16. Not an ISA or cache model. -/
namespace PrefetchBounds
def target (g k : Nat) := g*1536+(k+16)*6
 theorem target_in_owned_matrix (g k : Nat) (hg : g<42) (hk : k+16<256) : target g k < 64512 := by
  unfold target
  omega
 theorem target_in_own_group (g k : Nat) (hk : k+16<256) : g*1536 ≤ target g k ∧ target g k < (g+1)*1536 := by
  unfold target
  omega
 theorem enabled_iterations (j : Nat) (hj : j<60) : 4*j<256 ∧ 4*j+16<256 := by omega
 theorem disabled_tail (j : Nat) (hj : 60≤j) : ¬ 4*j+16<256 := by omega
 theorem enabled_counter (k : Nat) : (k+16<256 ↔ k/4<60) := by omega
 theorem line_margin (g j : Nat) (hg : g<42) (hj : j<60) : 15 ≤ target g (4*j) ∧ target g (4*j)+15 < 64512 := by
  unfold target
  omega
 theorem hint_budget : (400/16)*42*60=63000 := by omega
#print axioms target_in_owned_matrix
#print axioms target_in_own_group
#print axioms enabled_iterations
#print axioms disabled_tail
#print axioms enabled_counter
#print axioms line_margin
#print axioms hint_budget
end PrefetchBounds

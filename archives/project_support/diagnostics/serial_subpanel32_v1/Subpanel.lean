import PanelCopy
open BlockMajor
namespace Subpanel32
def width (q : Nat) := if q < 12 then 32 else 16

theorem width_positive (q : Nat) : 0 < width q := by unfold width; split <;> omega
theorem width_bound (q : Nat) : width q ≤ 32 := by unfold width; split <;> omega

theorem partition (s : Nat) (hs : s < 400) :
    s/32 < 13 ∧ s%32 < width (s/32) ∧ 32*(s/32)+s%32 = s := by
  unfold width
  split <;> omega

theorem outer_index (q : Nat) (hq : q < 13) :
    q/2 < 7 ∧ q%2 < 2 ∧ 64*(q/2)+32*(q%2) = 32*q := by omega

theorem final_outer (q : Nat) (hq : q < 13) (hlast : q/2 = 6) :
    q = 12 ∧ q%2 = 0 ∧ width q = 16 := by
  have h : q = 12 := by omega
  subst q
  decide

theorem active_bounds (q k s : Nat) (hk : k < 256) (hs : s < width q) :
    packed k s < 8192 := by
  have h := width_bound q
  unfold packed
  omega

theorem source_bounds (q k s : Nat) (hq : q < 13) (hk : k < 256)
    (hs : s < width q) : k*400+32*q+s < 256*400 := by
  unfold width at hs
  split at hs <;> omega

theorem vector_coverage (q s : Nat) (hs : s < width q) :
    s/16 < 2 ∧ s%16/8 < 2 ∧ s%8 < 8 ∧
    16*(s/16)+8*(s%16/8)+s%8 = s := by
  have h := width_bound q
  omega

theorem allocation_safe (shift q k s : Nat) (ht : shift ≤ 15)
    (hk : k < 256) (hs : s < width q) :
    shift + packed k s < 256*96+16 := by
  have h := active_bounds q k s hk hs
  omega

def copy (m : Scratch α) (input : Nat → α) (q : Nat) :=
  groups m (fun i => input (i+32*q)) 0 (width q) 64

theorem ready (m : Scratch α) (input : Nat → α) (q k s : Nat)
    (_hq : q < 13) (hk : k < 256) (hs : s < width q) :
    copy m input q (packed k s) = input (k*400+32*q+s) := by
  have sw : s < 64 := by have h := width_bound q; omega
  have inv := inverse k s hk sw
  have h := ready_prefix m (fun i => input (i+32*q)) 0 (width q) 64 (packed k s)
  simp only [inv.1, inv.2] at h
  have r := h hk hs
  simpa [copy, Nat.add_assoc, Nat.add_comm, Nat.add_left_comm] using r

theorem padding_unchanged (m : Scratch α) (input : Nat → α) (q i : Nat)
    (hs : width q ≤ spatial i) : copy m input q i = m i := by
  exact BlockMajor.padding_unchanged m (fun j => input (j+32*q)) 0 (width q) 64 i hs

def entry (m : Scratch α) (input : Nat → α) : Nat → Scratch α
  | 0 => copy m input 0
  | q+1 => copy (computePhase (entry m input q)) input (q+1)

theorem entry_ready (m : Scratch α) (input : Nat → α) (q k s : Nat)
    (hq : q < 13) (hk : k < 256) (hs : s < width q) :
    entry m input q (packed k s) = input (k*400+32*q+s) := by
  cases q with
  | zero => exact ready m input 0 k s hq hk hs
  | succ q => exact ready _ input (q+1) k s hq hk hs

theorem lifetime (m : Scratch α) (input : Nat → α) (q k s : Nat)
    (hq : q < 13) (hk : k < 256) (hs : s < width q) :
    computePhase (entry m input q) (packed k s) = input (k*400+32*q+s) := by
  exact entry_ready m input q k s hq hk hs

theorem ordered_reduction (m : Scratch α) (input w : Nat → α)
    (fma : α → α → α → α) (bias : α) (q s : Nat)
    (hq : q < 13) (hs : s < width q) :
    reduce fma w (fun k => computePhase (entry m input q) (packed k s)) 256 bias =
    reduce fma w (fun k => input (k*400+32*q+s)) 256 bias := by
  apply reduce_ext
  intro k hk
  exact lifetime m input q k s hq hk hs

theorem charged_copy_bytes : (12*256*32+256*16)*4 = 409600 := by decide
theorem main_tile_calls : (12*2+1)*42 = 1050 := by decide

#print axioms width_positive
#print axioms width_bound
#print axioms partition
#print axioms outer_index
#print axioms final_outer
#print axioms active_bounds
#print axioms source_bounds
#print axioms vector_coverage
#print axioms allocation_safe
#print axioms ready
#print axioms padding_unchanged
#print axioms entry_ready
#print axioms lifetime
#print axioms ordered_reduction
#print axioms charged_copy_bytes
#print axioms main_tile_calls
end Subpanel32

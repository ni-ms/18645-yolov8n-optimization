import Std

/-!
Panel-copy and double-buffer lifetime model for lean_overlap_v1.

Memory is indexed by (buffer, input channel, spatial position). The explicit
scratchIndex lemmas connect this representation to the C++ flat allocation.
Copying preserves arbitrary values, including raw FP32 bit patterns. Compute
does not modify scratch. These are schedule/model proofs, not a C++/ISA proof.
-/
namespace PanelCopy

abbrev Scratch (α : Type) := Nat → Nat → Nat → α

def copyGroup (m : Scratch α) (input : Nat → α)
    (slot p0 width group : Nat) : Scratch α :=
  fun b k s =>
    if b = slot ∧ 4 * group ≤ k ∧ k < 4 * group + 4 ∧ s < width
    then input (k * 400 + p0 + s) else m b k s

def copyGroups (m : Scratch α) (input : Nat → α)
    (slot p0 width : Nat) : Nat → Scratch α
  | 0 => m
  | n + 1 => copyGroup (copyGroups m input slot p0 width n)
      input slot p0 width n

theorem copyGroups_other (m : Scratch α) (input : Nat → α)
    (slot p0 width n b k s : Nat) (hne : b ≠ slot) :
    copyGroups m input slot p0 width n b k s = m b k s := by
  induction n with
  | zero => rfl
  | succ n ih => simp [copyGroups, copyGroup, hne, ih]

theorem copyGroups_ready (m : Scratch α) (input : Nat → α)
    (slot p0 width n k s : Nat) (hk : k < 4 * n) (hs : s < width) :
    copyGroups m input slot p0 width n slot k s =
      input (k * 400 + p0 + s) := by
  induction n with
  | zero => omega
  | succ n ih =>
    by_cases hprev : k < 4 * n
    · have hlow : ¬ 4 * n ≤ k := by omega
      simp [copyGroups, copyGroup, hlow, ih hprev]
    · have hlow : 4 * n ≤ k := by omega
      have hhigh : k < 4 * n + 4 := by omega
      simp [copyGroups, copyGroup, hlow, hhigh, hs]

theorem copyGroups_padding_untouched (m : Scratch α) (input : Nat → α)
    (slot p0 width n b k s : Nat) (hs : width ≤ s) :
    copyGroups m input slot p0 width n b k s = m b k s := by
  induction n with
  | zero => rfl
  | succ n ih =>
    have hnot : ¬ s < width := by omega
    simp [copyGroups, copyGroup, hnot, ih]

theorem full_panel_copy (m : Scratch α) (input : Nat → α)
    (slot p0 width k s : Nat) (hk : k < 256) (hs : s < width) :
    copyGroups m input slot p0 width 64 slot k s =
      input (k * 400 + p0 + s) :=
  copyGroups_ready m input slot p0 width 64 k s hk hs

def panelWidth (p : Nat) := if p < 6 then 64 else 16
def panelOffset (p : Nat) := 64 * p
def slotOf (p : Nat) := p % 2
def scratchIndex (slot k s : Nat) := slot * 20480 + k * 80 + s

theorem source_in_bounds (p k s : Nat) (hp : p < 7)
    (hk : k < 256) (hs : s < panelWidth p) :
    k * 400 + panelOffset p + s < 256 * 400 := by
  unfold panelWidth at hs
  unfold panelOffset
  split at hs <;> omega

theorem panel_width_valid (p : Nat) : panelWidth p = 64 ∨ panelWidth p = 16 := by
  unfold panelWidth
  split <;> simp_all

theorem scratch_in_bounds (b k s : Nat) (hb : b < 2)
    (hk : k < 256) (hs : s < 80) :
    scratchIndex b k s < 40960 := by
  unfold scratchIndex
  omega

theorem scratch_address_injective (b k s b' k' s' : Nat)
    (_hb : b < 2) (_hb' : b' < 2) (hk : k < 256) (hk' : k' < 256)
    (hs : s < 80) (hs' : s' < 80)
    (heq : scratchIndex b k s = scratchIndex b' k' s') :
    b = b' ∧ k = k' ∧ s = s' := by
  unfold scratchIndex at heq
  omega

theorem alternating_slots (p : Nat) : slotOf p ≠ slotOf (p + 1) := by
  unfold slotOf
  omega

theorem slot_valid (p : Nat) : slotOf p < 2 := by
  unfold slotOf
  omega

theorem four_row_partition (k : Nat) (hk : k < 256) :
    k / 4 < 64 ∧ k % 4 < 4 ∧ 4 * (k / 4) + k % 4 = k := by
  omega

theorem vector_partition (s width : Nat) (hs : s < width)
    (hw : width = 16 ∨ width = 64) :
    s / 16 < width / 16 ∧ (s % 16) / 8 < 2 ∧ s % 8 < 8 ∧
      16 * (s / 16) + 8 * ((s % 16) / 8) + s % 8 = s := by
  rcases hw with rfl | rfl <;> omega

theorem all_spatial_positions_partition (s : Nat) (hs : s < 400) :
    s / 64 < 7 ∧ s % 64 < panelWidth (s / 64) ∧
      panelOffset (s / 64) + s % 64 = s := by
  unfold panelWidth panelOffset
  split <;> omega

theorem allocation_covers_alignment_shift (shift b k s : Nat)
    (hshift : shift ≤ 15) (hb : b < 2) (hk : k < 256) (hs : s < 80) :
    shift + scratchIndex b k s < 40960 + 16 := by
  have := scratch_in_bounds b k s hb hk hs
  omega

theorem vector_store_alignment (b k j v : Nat) :
    (4 * scratchIndex b k (16 * j + 8 * v)) % 32 = 0 := by
  unfold scratchIndex
  omega

/- During the first n main microkernels of panel p, at most 64 four-row
groups are copied into the other buffer. Tail microkernels do not write scratch.
This exactly models the implementation's `if (copied < 256)` producer guard. -/
def stage (m : Scratch α) (input : Nat → α) (p n : Nat) : Scratch α :=
  copyGroups m input (slotOf (p + 1)) (panelOffset (p + 1))
    (panelWidth (p + 1)) (if p + 1 < 7 then min n 64 else 0)

theorem current_panel_survives_every_stage_prefix (m : Scratch α)
    (input : Nat → α) (p n k s : Nat) :
    stage m input p n (slotOf p) k s = m (slotOf p) k s := by
  exact copyGroups_other m input _ _ _ _ _ _ _ (alternating_slots p)

theorem next_panel_ready_after_64_steps (m : Scratch α) (input : Nat → α)
    (p n k s : Nat) (hnext : p + 1 < 7) (hn : 64 ≤ n) (hk : k < 256)
    (hs : s < panelWidth (p + 1)) :
    stage m input p n (slotOf (p + 1)) k s =
      input (k * 400 + panelOffset (p + 1) + s) := by
  unfold stage
  rw [if_pos hnext, Nat.min_eq_right hn]
  exact full_panel_copy m input _ _ _ k s hk hs

theorem final_panel_does_not_copy (m : Scratch α) (input : Nat → α)
    (n : Nat) : stage m input 6 n = m := by
  simp [stage, copyGroups]

theorem enough_producer_steps (p : Nat) (hnext : p + 1 < 7) :
    64 ≤ (panelWidth p / 16) * 42 := by
  have hp : p < 6 := by omega
  simp [panelWidth, hp]

def entries (m : Scratch α) (input : Nat → α) : Nat → Scratch α
  | 0 => copyGroups m input (slotOf 0) (panelOffset 0) (panelWidth 0) 64
  | p + 1 => stage (entries m input p) input p ((panelWidth p / 16) * 42)

theorem panel_ready_at_entry (m : Scratch α) (input : Nat → α)
    (p k s : Nat) (hp : p < 7) (hk : k < 256) (hs : s < panelWidth p) :
    entries m input p (slotOf p) k s =
      input (k * 400 + panelOffset p + s) := by
  cases p with
  | zero => exact full_panel_copy m input _ _ _ k s hk hs
  | succ p =>
    exact next_panel_ready_after_64_steps (entries m input p) input p _ k s hp
      (enough_producer_steps p hp) hk hs

theorem every_compute_read_is_original_input (m : Scratch α) (input : Nat → α)
    (p n k s : Nat) (hp : p < 7) (hk : k < 256) (hs : s < panelWidth p) :
    stage (entries m input p) input p n (slotOf p) k s =
      input (k * 400 + panelOffset p + s) := by
  rw [current_panel_survives_every_stage_prefix]
  exact panel_ready_at_entry m input p k s hp hk hs

/- Ordered reduction is parametric in the operation: this proves equality for
any deterministic FMA semantics without assuming real-number associativity.
The actual FP32 environment and C++/instruction correspondence remain native
validation/refinement obligations. -/
def reduce (fma : α → α → α → α) (w x : Nat → α) : Nat → α → α
  | 0, acc => acc
  | n + 1, acc => fma (w n) (x n) (reduce fma w x n acc)

theorem reduce_ext (fma : α → α → α → α) (w x x' : Nat → α)
    (n : Nat) (acc : α) (hx : ∀ k, k < n → x k = x' k) :
    reduce fma w x n acc = reduce fma w x' n acc := by
  induction n with
  | zero => rfl
  | succ n ih =>
    simp only [reduce]
    rw [hx n (by omega), ih (fun k hk => hx k (by omega))]

theorem ordered_FMA_result_preserved (m : Scratch α) (input w : Nat → α)
    (fma : α → α → α → α) (bias : α) (p n s : Nat)
    (hp : p < 7) (hs : s < panelWidth p) :
    reduce fma w
      (fun k => stage (entries m input p) input p n (slotOf p) k s) 256 bias =
    reduce fma w (fun k => input (k * 400 + panelOffset p + s)) 256 bias := by
  apply reduce_ext
  intro k hk
  exact every_compute_read_is_original_input m input p n k s hp hk hs

#print axioms copyGroups_ready
#print axioms scratch_address_injective
#print axioms source_in_bounds
#print axioms all_spatial_positions_partition
#print axioms allocation_covers_alignment_shift
#print axioms vector_store_alignment
#print axioms final_panel_does_not_copy
#print axioms next_panel_ready_after_64_steps
#print axioms every_compute_read_is_original_input
#print axioms ordered_FMA_result_preserved

end PanelCopy

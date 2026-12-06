import PanelCopy
open BlockMajor
namespace FusedFirstUse
abbrev Acc (α : Type) := Nat → Nat → α
abbrev State (α : Type) := Scratch α × Acc α

theorem partition (s : Nat) (hs : s < 400) :
    s/16 < 25 ∧ s%16 < 16 ∧ 16*(s/16)+s%16 = s := by omega

theorem outer_index (q : Nat) (hq : q < 25) :
    q/4 < 7 ∧ q%4 < 4 ∧ 64*(q/4)+16*(q%4) = 16*q := by omega

theorem final_outer (q : Nat) (hq : q < 25) (hlast : q/4 = 6) :
    q = 24 ∧ q%4 = 0 := by omega

theorem local_mapping (k s : Nat) (hs : s < 16) :
    packed k s = k*16+s := by unfold packed; omega

theorem active_bounds (k s : Nat) (hk : k < 256) (hs : s < 16) :
    packed k s < 4096 := by rw [local_mapping k s hs]; omega

theorem source_bounds (q k s : Nat) (hq : q < 25) (hk : k < 256)
    (hs : s < 16) : k*400+16*q+s < 256*400 := by omega

theorem output_bounds (q o s : Nat) (hq : q < 25) (ho : o < 256)
    (hs : s < 16) : o*400+16*q+s < 256*400 := by omega

theorem vector_coverage (s : Nat) (hs : s < 16) :
    s/8 < 2 ∧ s%8 < 8 ∧ 8*(s/8)+s%8 = s := by omega

theorem local_injective (k s k' s' : Nat) (hk : k < 256) (hs : s < 16)
    (hk' : k' < 256) (hs' : s' < 16) (h : packed k s = packed k' s') :
    k = k' ∧ s = s' := by
  exact BlockMajor.injective k s k' s' hk (by omega) hk' (by omega) h

theorem allocation_safe (shift k s : Nat) (ht : shift ≤ 15)
    (hk : k < 256) (hs : s < 16) : shift + packed k s < 256*96+16 := by
  have h := active_bounds k s hk hs
  omega

theorem unroll_order (g r : Nat) (hg : g < 64) (hr : r < 4) :
    4*g+r < 256 ∧ (4*g+r)/4 = g ∧ (4*g+r)%4 = r := by omega

def putRow (m : Scratch α) (input : Nat → α) (q k : Nat) : Scratch α :=
  fun i => if row i = k ∧ spatial i < 16
    then input (row i*400+16*q+spatial i) else m i

def rows (m : Scratch α) (input : Nat → α) (q : Nat) : Nat → Scratch α
  | 0 => m
  | n+1 => putRow (rows m input q n) input q n

def copyStep (input : Nat → α) (q k : Nat) (st : State α) : State α :=
  (putRow st.1 input q k, st.2)

def calcStep (fma : α → α → α → α) (w : Nat → Nat → α)
    (input : Nat → α) (q k : Nat) (st : State α) : State α :=
  (st.1, fun m s => fma (w m k) (input (k*400+16*q+s)) (st.2 m s))

def fusedStep (fma : α → α → α → α) (w : Nat → Nat → α)
    (input : Nat → α) (q k : Nat) (st : State α) : State α :=
  calcStep fma w input q k (copyStep input q k st)

theorem copy_calc_commute (fma : α → α → α → α) (w : Nat → Nat → α)
    (input : Nat → α) (q k : Nat) (st : State α) :
    calcStep fma w input q k (copyStep input q k st) =
    copyStep input q k (calcStep fma w input q k st) := by rfl

def run (fma : α → α → α → α) (w : Nat → Nat → α)
    (input : Nat → α) (q : Nat) : Nat → State α → State α
  | 0, st => st
  | n+1, st => fusedStep fma w input q n (run fma w input q n st)

theorem scratch_projection (fma : α → α → α → α) (w : Nat → Nat → α)
    (input : Nat → α) (q n : Nat) (st : State α) :
    (run fma w input q n st).1 = rows st.1 input q n := by
  induction n with
  | zero => rfl
  | succ n ih =>
    change putRow ((run fma w input q n st).1) input q n =
      putRow (rows st.1 input q n) input q n
    rw [ih]

theorem rows_ready (m : Scratch α) (input : Nat → α) (q n i : Nat)
    (hr : row i < n) (hs : spatial i < 16) :
    rows m input q n i = input (row i*400+16*q+spatial i) := by
  induction n with
  | zero => omega
  | succ n ih =>
    by_cases h : row i = n
    · simp [rows, putRow, h, hs]
    · have hn : row i < n := by omega
      simp [rows, putRow, h, ih hn]

theorem ready (fma : α → α → α → α) (w : Nat → Nat → α)
    (input : Nat → α) (q k s : Nat) (st : State α)
    (hk : k < 256) (hs : s < 16) :
    (run fma w input q 256 st).1 (packed k s) = input (k*400+16*q+s) := by
  rw [scratch_projection]
  have inv := BlockMajor.inverse k s hk (by omega)
  have h := rows_ready st.1 input q 256 (packed k s)
    (by rw [inv.1]; exact hk) (by rw [inv.2]; exact hs)
  simpa only [inv.1, inv.2] using h

theorem accumulator_prefix (fma : α → α → α → α) (w : Nat → Nat → α)
    (input : Nat → α) (q n m s : Nat) (st : State α) :
    (run fma w input q n st).2 m s =
    reduce fma (w m) (fun k => input (k*400+16*q+s)) n (st.2 m s) := by
  induction n with
  | zero => rfl
  | succ n ih =>
    change fma (w m n) (input (n*400+16*q+s)) ((run fma w input q n st).2 m s) =
      fma (w m n) (input (n*400+16*q+s))
        (reduce fma (w m) (fun k => input (k*400+16*q+s)) n (st.2 m s))
    rw [ih]

theorem first_ordered (fma : α → α → α → α) (w : Nat → Nat → α)
    (input : Nat → α) (bias : Nat → α) (q m s : Nat) (scratch : Scratch α) :
    (run fma w input q 256 (scratch, fun o _ => bias o)).2 m s =
    reduce fma (w m) (fun k => input (k*400+16*q+s)) 256 (bias m) := by
  exact accumulator_prefix fma w input q 256 m s _

theorem later_ordered (fma : α → α → α → α) (w : Nat → Nat → α)
    (input : Nat → α) (bias : α) (q m s : Nat) (st : State α) (hs : s < 16) :
    reduce fma (w m) (fun k => (run fma w input q 256 st).1 (packed k s)) 256 bias =
    reduce fma (w m) (fun k => input (k*400+16*q+s)) 256 bias := by
  apply reduce_ext
  intro k hk
  exact ready fma w input q k s st hk hs

theorem padding_unchanged (m : Scratch α) (input : Nat → α) (q n i : Nat)
    (hs : 16 ≤ spatial i) : rows m input q n i = m i := by
  induction n with
  | zero => rfl
  | succ n ih =>
    have h : ¬ spatial i < 16 := by omega
    simp [rows, putRow, h, ih]

def entry (fma : α → α → α → α) (w : Nat → Nat → α)
    (input : Nat → α) (bias : Nat → α) (scratch : Scratch α) : Nat → Scratch α
  | 0 => (run fma w input 0 256 (scratch, fun o _ => bias o)).1
  | q+1 => (run fma w input (q+1) 256
      (computePhase (entry fma w input bias scratch q), fun o _ => bias o)).1

theorem entry_ready (fma : α → α → α → α) (w : Nat → Nat → α)
    (input : Nat → α) (bias : Nat → α) (scratch : Scratch α) (q k s : Nat)
    (hk : k < 256) (hs : s < 16) :
    entry fma w input bias scratch q (packed k s) = input (k*400+16*q+s) := by
  cases q with
  | zero => exact ready fma w input 0 k s _ hk hs
  | succ q => exact ready fma w input (q+1) k s _ hk hs

theorem lifetime (fma : α → α → α → α) (w : Nat → Nat → α)
    (input : Nat → α) (bias : Nat → α) (scratch : Scratch α) (q k s : Nat)
    (hk : k < 256) (hs : s < 16) :
    computePhase (entry fma w input bias scratch q) (packed k s) =
      input (k*400+16*q+s) := by
  exact entry_ready fma w input bias scratch q k s hk hs

theorem charged_copy_bytes : 25*256*16*4 = 409600 := by decide
theorem main_tile_calls : 25*(1+41) = 1050 := by decide
theorem register_model_budget : 12+2+1 ≤ (16 : Nat) := by decide

#print axioms partition
#print axioms outer_index
#print axioms final_outer
#print axioms local_mapping
#print axioms active_bounds
#print axioms source_bounds
#print axioms output_bounds
#print axioms vector_coverage
#print axioms local_injective
#print axioms allocation_safe
#print axioms unroll_order
#print axioms copy_calc_commute
#print axioms scratch_projection
#print axioms rows_ready
#print axioms ready
#print axioms accumulator_prefix
#print axioms first_ordered
#print axioms later_ordered
#print axioms padding_unchanged
#print axioms entry_ready
#print axioms lifetime
#print axioms charged_copy_bytes
#print axioms main_tile_calls
#print axioms register_model_budget
end FusedFirstUse

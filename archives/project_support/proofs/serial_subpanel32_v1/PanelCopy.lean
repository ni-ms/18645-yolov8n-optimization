import Std

/- Single-buffer block-major input model. Checked separately from the original
   overlap proof; no C++/ISA or performance claim. All indices count floats. -/
namespace BlockMajor

def packed (k s : Nat) := (s / 16 * 256 + k) * 16 + s % 16
def row (i : Nat) := i % 4096 / 16
def spatial (i : Nat) := i / 4096 * 16 + i % 16
def width (p : Nat) := if p < 6 then 64 else 16

theorem inverse (k s : Nat) (hk : k < 256) (_hs : s < 64) :
    row (packed k s) = k ∧ spatial (packed k s) = s := by
  unfold row spatial packed
  omega

theorem bounds (k s : Nat) (hk : k < 256) (hs : s < 64) :
    packed k s < 16384 := by
  unfold packed
  omega

theorem injective (k s k' s' : Nat) (hk : k < 256) (hs : s < 64)
    (hk' : k' < 256) (hs' : s' < 64) (h : packed k s = packed k' s') :
    k = k' ∧ s = s' := by
  have a := inverse k s hk hs
  have b := inverse k' s' hk' hs'
  rw [h] at a
  omega

theorem onto (i : Nat) (hi : i < 16384) :
    row i < 256 ∧ spatial i < 64 ∧ packed (row i) (spatial i) = i := by
  unfold row spatial packed
  omega

theorem vector_address (k j v lane : Nat) (hv : v < 2) (hl : lane < 8) :
    packed k (16*j+8*v+lane) = j*4096+k*16+8*v+lane := by
  unfold packed
  omega

theorem vector_coverage (s : Nat) (hs : s < 64) :
    s / 16 < 4 ∧ s % 16 / 8 < 2 ∧ s % 8 < 8 ∧
    16*(s/16)+8*(s%16/8)+s%8 = s := by omega

theorem vector_alignment (k j v : Nat) :
    (4*(j*4096+k*16+8*v)) % 32 = 0 := by omega

theorem allocation (shift k s : Nat) (ht : shift ≤ 15)
    (hk : k < 256) (hs : s < 64) : shift + packed k s < 256*96+16 := by
  have := bounds k s hk hs
  omega

theorem panel_partition (s : Nat) (hs : s < 400) :
    s/64 < 7 ∧ s%64 < width (s/64) ∧ 64*(s/64)+s%64 = s := by
  unfold width
  split <;> omega

theorem source_bounds (p k s : Nat) (hp : p < 7) (hk : k < 256)
    (hs : s < width p) : k*400+64*p+s < 256*400 := by
  unfold width at hs
  split at hs <;> omega

theorem four_rows (k : Nat) (hk : k < 256) :
    k/4 < 64 ∧ k%4 < 4 ∧ 4*(k/4)+k%4 = k := by omega

abbrev Scratch (α : Type) := Nat → α

def group (m : Scratch α) (input : Nat → α) (p w g : Nat) : Scratch α :=
  fun i => if 4*g ≤ row i ∧ row i < 4*g+4 ∧ spatial i < w
    then input (row i*400+64*p+spatial i) else m i

def groups (m : Scratch α) (input : Nat → α) (p w : Nat) : Nat → Scratch α
  | 0 => m
  | n+1 => group (groups m input p w n) input p w n

theorem ready_prefix (m : Scratch α) (input : Nat → α) (p w n i : Nat)
    (hr : row i < 4*n) (hs : spatial i < w) :
    groups m input p w n i = input (row i*400+64*p+spatial i) := by
  induction n with
  | zero => omega
  | succ n ih =>
    by_cases h : row i < 4*n
    · have hn : ¬ 4*n ≤ row i := by omega
      simp [groups, group, hn, ih h]
    · have hlo : 4*n ≤ row i := by omega
      have hhi : row i < 4*n+4 := by omega
      simp [groups, group, hlo, hhi, hs]

theorem padding_unchanged (m : Scratch α) (input : Nat → α) (p w n i : Nat)
    (hs : w ≤ spatial i) : groups m input p w n i = m i := by
  induction n with
  | zero => rfl
  | succ n ih =>
    have h : ¬ spatial i < w := by omega
    simp [groups, group, h, ih]

theorem full_copy (m : Scratch α) (input : Nat → α) (p k s : Nat)
    (_hp : p < 7) (hk : k < 256) (hs : s < width p) :
    groups m input p (width p) 64 (packed k s) = input (k*400+64*p+s) := by
  have sw : s < 64 := by unfold width at hs; split at hs <;> omega
  have inv := inverse k s hk sw
  have h := ready_prefix m input p (width p) 64 (packed k s)
  simp only [inv.1, inv.2] at h
  exact h hk hs

/- Compute reads scratch and never writes it. Complete copy precedes every
   compute phase; the next overwrite occurs only after this phase returns. -/
def computePhase (m : Scratch α) : Scratch α := m

def entry (m : Scratch α) (input : Nat → α) : Nat → Scratch α
  | 0 => groups m input 0 (width 0) 64
  | p+1 => groups (computePhase (entry m input p)) input (p+1) (width (p+1)) 64

theorem entry_ready (m : Scratch α) (input : Nat → α) (p k s : Nat)
    (hp : p < 7) (hk : k < 256) (hs : s < width p) :
    entry m input p (packed k s) = input (k*400+64*p+s) := by
  cases p with
  | zero => exact full_copy m input 0 k s hp hk hs
  | succ p => exact full_copy _ input (p+1) k s hp hk hs

theorem lifetime (m : Scratch α) (input : Nat → α) (p k s : Nat)
    (hp : p < 7) (hk : k < 256) (hs : s < width p) :
    computePhase (entry m input p) (packed k s) = input (k*400+64*p+s) := by
  exact entry_ready m input p k s hp hk hs

def reduce (fma : α → α → α → α) (w x : Nat → α) : Nat → α → α
  | 0, acc => acc
  | n+1, acc => fma (w n) (x n) (reduce fma w x n acc)

theorem reduce_ext (fma : α → α → α → α) (w x x' : Nat → α)
    (n : Nat) (bias : α) (hx : ∀ k, k < n → x k = x' k) :
    reduce fma w x n bias = reduce fma w x' n bias := by
  induction n with
  | zero => rfl
  | succ n ih =>
    simp only [reduce]
    rw [hx n (by omega), ih (fun k hk => hx k (by omega))]

theorem ordered_reduction (m : Scratch α) (input w : Nat → α)
    (fma : α → α → α → α) (bias : α) (p s : Nat)
    (hp : p < 7) (hs : s < width p) :
    reduce fma w (fun k => computePhase (entry m input p) (packed k s)) 256 bias =
    reduce fma w (fun k => input (k*400+64*p+s)) 256 bias := by
  apply reduce_ext
  intro k hk
  exact lifetime m input p k s hp hk hs

#print axioms inverse
#print axioms bounds
#print axioms injective
#print axioms onto
#print axioms vector_address
#print axioms vector_coverage
#print axioms vector_alignment
#print axioms allocation
#print axioms panel_partition
#print axioms source_bounds
#print axioms four_rows
#print axioms ready_prefix
#print axioms padding_unchanged
#print axioms full_copy
#print axioms entry_ready
#print axioms lifetime
#print axioms reduce_ext
#print axioms ordered_reduction
end BlockMajor

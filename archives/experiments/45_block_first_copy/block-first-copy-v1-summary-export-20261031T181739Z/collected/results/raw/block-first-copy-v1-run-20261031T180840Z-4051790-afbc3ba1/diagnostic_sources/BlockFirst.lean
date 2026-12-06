import PanelCopy
open BlockMajor
namespace BlockFirst

def rank (i : Nat) := spatial i / 16 * 64 + row i / 4
def jobs (p : Nat) := width p / 16 * 64

theorem rank_packed (k s : Nat) (hk : k < 256) (hs : s < 64) :
    rank (packed k s) = s / 16 * 64 + k / 4 := by
  have inv := inverse k s hk hs
  simp only [rank, inv.1, inv.2]

theorem job_decomposition (k s : Nat) (hk : k < 256) (hs : s < 64) :
    rank (packed k s) / 64 = s / 16 ∧ rank (packed k s) % 64 = k / 4 := by
  rw [rank_packed k s hk hs]
  omega

theorem job_bounds (p k s : Nat) (_hp : p < 7) (hk : k < 256)
    (hs : s < width p) : rank (packed k s) < jobs p := by
  have sw : s < 64 := by unfold width at hs; split at hs <;> omega
  rw [rank_packed k s hk sw]
  unfold jobs width
  unfold width at hs
  split <;> split at hs <;> omega

theorem address_bounds (k s : Nat) (hk : k < 256) (hs : s < 64) :
    packed k s < 16384 := bounds k s hk hs

theorem address_injective (k s k' s' : Nat) (hk : k < 256) (hs : s < 64)
    (hk' : k' < 256) (hs' : s' < 64) (h : packed k s = packed k' s') :
    k = k' ∧ s = s' := injective k s k' s' hk hs hk' hs' h

theorem vector_group_coverage (k s : Nat) (hk : k < 256) (hs : s < 64) :
    k / 4 < 64 ∧ k % 4 < 4 ∧ 4*(k/4)+k%4 = k ∧
    s / 16 < 4 ∧ s % 16 / 8 < 2 ∧ s % 8 < 8 ∧
    16*(s/16)+8*(s%16/8)+s%8 = s := by omega

theorem allocation_safe (shift k s : Nat) (ht : shift ≤ 15)
    (hk : k < 256) (hs : s < 64) : shift + packed k s < 256*96+16 :=
  allocation shift k s ht hk hs

theorem source_safe (p k s : Nat) (hp : p < 7) (hk : k < 256)
    (hs : s < width p) : k*400+64*p+s < 256*400 :=
  source_bounds p k s hp hk hs

def copyStep (m : Scratch α) (input : Nat → α) (p j : Nat) : Scratch α :=
  fun i => if rank i = j ∧ row i < 256 ∧ spatial i < width p
    then input (row i*400+64*p+spatial i) else m i

def copies (m : Scratch α) (input : Nat → α) (p : Nat) : Nat → Scratch α
  | 0 => m
  | n+1 => copyStep (copies m input p n) input p n

theorem other_job_unchanged (m : Scratch α) (input : Nat → α) (p j i : Nat)
    (h : rank i ≠ j) : copyStep m input p j i = m i := by
  simp [copyStep, h]

theorem ready_prefix (m : Scratch α) (input : Nat → α) (p n i : Nat)
    (hk : row i < 256) (hs : spatial i < width p) (hr : rank i < n) :
    copies m input p n i = input (row i*400+64*p+spatial i) := by
  induction n with
  | zero => omega
  | succ n ih =>
    by_cases h : rank i = n
    · simp [copies, copyStep, h, hk, hs]
    · have hn : rank i < n := by omega
      simp [copies, copyStep, h, ih hn]

theorem padding_unchanged (m : Scratch α) (input : Nat → α) (p n i : Nat)
    (hs : width p ≤ spatial i) : copies m input p n i = m i := by
  induction n with
  | zero => rfl
  | succ n ih =>
    have h : ¬ spatial i < width p := by omega
    simp [copies, copyStep, h, ih]

theorem full_copy (m : Scratch α) (input : Nat → α) (p k s : Nat)
    (hp : p < 7) (hk : k < 256) (hs : s < width p) :
    copies m input p (jobs p) (packed k s) = input (k*400+64*p+s) := by
  have sw : s < 64 := by unfold width at hs; split at hs <;> omega
  have inv := inverse k s hk sw
  have h := ready_prefix m input p (jobs p) (packed k s)
  simp only [inv.1, inv.2] at h
  exact h hk hs (job_bounds p k s hp hk hs)

def entry (m : Scratch α) (input : Nat → α) : Nat → Scratch α
  | 0 => copies m input 0 (jobs 0)
  | p+1 => copies (computePhase (entry m input p)) input (p+1) (jobs (p+1))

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

theorem ordered_reduction (m : Scratch α) (input w : Nat → α)
    (fma : α → α → α → α) (bias : α) (p s : Nat)
    (hp : p < 7) (hs : s < width p) :
    reduce fma w (fun k => computePhase (entry m input p) (packed k s)) 256 bias =
    reduce fma w (fun k => input (k*400+64*p+s)) 256 bias := by
  apply reduce_ext
  intro k hk
  exact lifetime m input p k s hp hk hs

#print axioms rank_packed
#print axioms job_decomposition
#print axioms job_bounds
#print axioms address_bounds
#print axioms address_injective
#print axioms vector_group_coverage
#print axioms allocation_safe
#print axioms source_safe
#print axioms other_job_unchanged
#print axioms ready_prefix
#print axioms padding_unchanged
#print axioms full_copy
#print axioms entry_ready
#print axioms lifetime
#print axioms ordered_reduction
end BlockFirst

import WeightPipeline
open BlockMajor
namespace ScratchPhase
def addr (phase k s : Nat) := phase + packed k s
theorem inverse (phase k s : Nat) (hk : k < 256) (hs : s < 64) :
  row (addr phase k s - phase) = k ∧ spatial (addr phase k s - phase) = s := by
  have he : addr phase k s-phase=packed k s := by unfold addr; omega
  rw [he]
  exact BlockMajor.inverse k s hk hs
theorem injective (phase k s k' s' : Nat) (hk : k < 256) (hs : s < 64)
 (hk' : k' < 256) (hs' : s' < 64) (h : addr phase k s=addr phase k' s') :
 k=k' ∧ s=s' := by
  apply BlockMajor.injective k s k' s' hk hs hk' hs'
  unfold addr at h
  omega
theorem allocation (shift phase k s : Nat) (ht : shift ≤ 15) (hp : phase ≤ 8)
 (hk : k < 256) (hs : s < 64) : shift + addr phase k s < 256*96+16 := by
  have hb := BlockMajor.bounds k s hk hs
  unfold addr
  omega
theorem onto (phase i : Nat) (hlo : phase ≤ i) (hhi : i < phase+16384) :
 row (i-phase) < 256 ∧ spatial (i-phase) < 64 ∧
 addr phase (row (i-phase)) (spatial (i-phase)) = i := by
  have h := BlockMajor.onto (i-phase) (by omega)
  unfold addr
  omega
theorem vector_address (phase k j v lane : Nat) (hv : v < 2) (hl : lane < 8) :
 addr phase k (16*j+8*v+lane) = phase+j*4096+k*16+8*v+lane := by
  unfold addr
  rw [BlockMajor.vector_address k j v lane hv hl]
  omega
theorem vector_alignment (base k j v : Nat) (hb : base%16=0) :
 (4*(base+8+j*4096+k*16+8*v))%32=0 := by omega
theorem halfline_phase (base : Nat) (hb : base%16=0) :
 (4*(base+8))%64=32 := by omega
theorem phase0_pairing (k : Nat) : (16*k)/16 = (16*k+8)/16 := by omega
theorem phase8_pairing (k : Nat) : (8+16*k+8)/16 = (8+16*(k+1))/16 := by omega
theorem vector_coverage (phase s : Nat) (hs : s < 64) :
 s/16<4 ∧ s%16/8<2 ∧ s%8<8 ∧
 phase+16*(s/16)+8*(s%16/8)+s%8=phase+s := by omega
def copy (st : Scratch α) (input : Nat → α) (p phase : Nat) : Scratch α :=
 fun i => if phase≤i ∧ i<phase+16384 ∧ spatial (i-phase)<width p
 then groups (fun j => st (phase+j)) input p (width p) 64 (i-phase) else st i
theorem copy_ready (st : Scratch α) (input : Nat → α) (p phase k s : Nat)
 (hp : p<7) (hk : k<256) (hs : s<width p) :
 copy st input p phase (addr phase k s) = input (k*400+64*p+s) := by
  have hs64 : s<64 := by unfold width at hs; split at hs <;> omega
  have inv := BlockMajor.inverse k s hk hs64
  have hb := BlockMajor.bounds k s hk hs64
  have he : addr phase k s-phase=packed k s := by unfold addr; omega
  have hlo : phase≤addr phase k s := by unfold addr; omega
  have hhi : addr phase k s<phase+16384 := by unfold addr; omega
  have hw : spatial (addr phase k s-phase)<width p := by rw [he,inv.2]; exact hs
  unfold copy
  rw [if_pos ⟨hlo,hhi,hw⟩,he]
  exact BlockMajor.full_copy _ input p k s hp hk hs
theorem outside_unchanged (st : Scratch α) (input : Nat → α) (p phase i : Nat)
 (h : i<phase ∨ phase+16384≤i) : copy st input p phase i=st i := by
  unfold copy
  have hh : ¬(phase≤i ∧ i<phase+16384 ∧ spatial (i-phase)<width p) := by omega
  rw [if_neg hh]
def entry (st : Scratch α) (input : Nat → α) (phase : Nat) : Nat → Scratch α
 | 0 => copy st input 0 phase
 | p+1 => copy (computePhase (entry st input phase p)) input (p+1) phase
theorem entry_ready (st : Scratch α) (input : Nat → α) (p phase k s : Nat)
 (hp : p<7) (hk : k<256) (hs : s<width p) :
 entry st input phase p (addr phase k s) = input (k*400+64*p+s) := by
  cases p with
  | zero => exact copy_ready st input 0 phase k s hp hk hs
  | succ p => exact copy_ready _ input (p+1) phase k s hp hk hs
theorem lifetime (st : Scratch α) (input : Nat → α) (p phase k s : Nat)
 (hp : p<7) (hk : k<256) (hs : s<width p) :
 computePhase (entry st input phase p) (addr phase k s) = input (k*400+64*p+s) := by
  exact entry_ready st input p phase k s hp hk hs
theorem ordered_reduction (st : Scratch α) (input w : Nat → α)
 (fma : α → α → α → α) (bias : α) (p phase s : Nat) (hp : p<7) (hs : s<width p) :
 reduce fma w (fun k => computePhase (entry st input phase p) (addr phase k s)) 256 bias =
 reduce fma w (fun k => input (k*400+64*p+s)) 256 bias := by
  apply reduce_ext
  intro k hk
  exact lifetime st input p phase k s hp hk hs
theorem copy_bytes_unchanged : (6*64+16)*256*4=(409600 : Nat) := by decide

#print axioms inverse
#print axioms injective
#print axioms allocation
#print axioms onto
#print axioms vector_address
#print axioms vector_alignment
#print axioms halfline_phase
#print axioms phase0_pairing
#print axioms phase8_pairing
#print axioms vector_coverage
#print axioms copy_ready
#print axioms outside_unchanged
#print axioms entry_ready
#print axioms lifetime
#print axioms ordered_reduction
#print axioms copy_bytes_unchanged
end ScratchPhase

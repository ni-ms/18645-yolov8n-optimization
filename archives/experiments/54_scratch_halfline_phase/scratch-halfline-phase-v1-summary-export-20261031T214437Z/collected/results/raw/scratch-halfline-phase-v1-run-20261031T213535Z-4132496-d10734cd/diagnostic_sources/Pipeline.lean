import PanelCopy
open BlockMajor
namespace SoftwarePipeline
structure Roles where
  low : Nat
  high : Nat
  weight : Nat
  free : Nat
deriving DecidableEq
def rotate (r : Roles) : Roles := ⟨r.free,r.weight,r.low,r.high⟩
def distinct (r : Roles) : Prop := r.low ≠ r.high ∧ r.low ≠ r.weight ∧
  r.low ≠ r.free ∧ r.high ≠ r.weight ∧ r.high ≠ r.free ∧ r.weight ≠ r.free
theorem rotate_four (r : Roles) : rotate (rotate (rotate (rotate r))) = r := by rfl
theorem rotate_distinct (r : Roles) (h : distinct r) : distinct (rotate r) := by
  simp only [distinct,rotate] at *
  omega
theorem initial_distinct : distinct ⟨0,1,2,3⟩ := by simp [distinct]
theorem register_budget : 12+4 = (16 : Nat) := by decide
theorem steady_bounds (g r : Nat) (hg : g < 63) (hr : r < 4) :
  4*g+r < 252 ∧ 4*g+r+1 < 256 := by omega
theorem epilogue_bounds (r : Nat) (hr : r < 4) : 252+r < 256 := by omega
theorem epilogue_prefetch (r : Nat) (hr : r < 3) : 252+r+1 < 256 := by omega
theorem drain_no_future : ¬ 255+1 < (256 : Nat) := by decide
theorem coverage (k : Nat) (hk : k < 256) :
  (k < 252 ∧ k/4 < 63 ∧ k%4 < 4 ∧ 4*(k/4)+k%4=k) ∨
  (252 ≤ k ∧ k-252 < 4 ∧ 252+(k-252)=k) := by omega
theorem unroll_order (g r : Nat) (hr : r < 4) :
  (4*g+r)/4=g ∧ (4*g+r)%4=r := by omega
theorem vector_bounds (k v lane : Nat) (hk : k < 256) (hv : v < 2) (hl : lane < 8) :
  k*16+8*v+lane < 4096 := by omega
theorem vector_mapping (k j v lane : Nat) (hv : v < 2) (hl : lane < 8) :
  packed k (16*j+8*v+lane) = j*4096+k*16+8*v+lane := by
  exact BlockMajor.vector_address k j v lane hv hl
theorem weight_bounds (k m : Nat) (hk : k < 256) (hm : m < 6) :
  k*6+m < 1536 := by omega
theorem packed_injective (k s k' s' : Nat) (hk : k < 256) (hs : s < 64)
  (hk' : k' < 256) (hs' : s' < 64) (h : packed k s = packed k' s') :
  k=k' ∧ s=s' := by exact BlockMajor.injective k s k' s' hk hs hk' hs' h
theorem vector_coverage (s : Nat) (hs : s < 64) :
  s/16 < 4 ∧ s%16/8 < 2 ∧ s%8 < 8 ∧ 16*(s/16)+8*(s%16/8)+s%8=s := by
  exact BlockMajor.vector_coverage s hs
theorem scratch_ready (scratch : Scratch α) (input : Nat → α) (p k s : Nat)
  (hp : p < 7) (hk : k < 256) (hs : s < width p) :
  entry scratch input p (packed k s) = input (k*400+64*p+s) := by
  exact BlockMajor.entry_ready scratch input p k s hp hk hs
theorem scratch_lifetime (scratch : Scratch α) (input : Nat → α) (p k s : Nat)
  (hp : p < 7) (hk : k < 256) (hs : s < width p) :
  computePhase (entry scratch input p) (packed k s) = input (k*400+64*p+s) := by
  exact BlockMajor.lifetime scratch input p k s hp hk hs
structure State (α : Type) where
  acc : Nat → Nat → α
  carriedInput : Nat → α
  carriedWeight : α
def prologue (x : Nat → Nat → α) (w : Nat → Nat → α) (bias : Nat → α) : State α :=
  ⟨fun m _ => bias m,x 0,w 0 0⟩
def step (fma : α → α → α → α) (x w : Nat → Nat → α) (k : Nat) (st : State α) : State α :=
  ⟨fun m lane => fma (if m=0 then st.carriedWeight else w m k)
    (st.carriedInput lane) (st.acc m lane),
   if k+1 < 256 then x (k+1) else st.carriedInput,
   if k+1 < 256 then w 0 (k+1) else st.carriedWeight⟩
def run (fma : α → α → α → α) (x w : Nat → Nat → α) (bias : Nat → α) : Nat → State α
  | 0 => prologue x w bias
  | n+1 => step fma x w n (run fma x w bias n)
theorem prologue_ready (x w : Nat → Nat → α) (bias : Nat → α) :
  (prologue x w bias).carriedInput=x 0 ∧ (prologue x w bias).carriedWeight=w 0 0 := by
  exact ⟨rfl,rfl⟩
theorem carry_ready (fma : α → α → α → α) (x w : Nat → Nat → α) (bias : Nat → α)
  (n : Nat) (hn : n < 256) :
  (run fma x w bias n).carriedInput=x n ∧ (run fma x w bias n).carriedWeight=w 0 n := by
  cases n with
  | zero => exact prologue_ready x w bias
  | succ n => simp [run,step,hn]
theorem final_carry_unchanged (fma : α → α → α → α) (x w : Nat → Nat → α) (st : State α) :
  (step fma x w 255 st).carriedInput=st.carriedInput ∧
  (step fma x w 255 st).carriedWeight=st.carriedWeight := by simp [step]
theorem accumulator_prefix (fma : α → α → α → α) (x w : Nat → Nat → α) (bias : Nat → α)
  (n m lane : Nat) (hn : n ≤ 256) :
  (run fma x w bias n).acc m lane =
  reduce fma (w m) (fun k => x k lane) n (bias m) := by
  induction n with
  | zero => rfl
  | succ n ih =>
    have ready := carry_ready fma x w bias n (by omega)
    change fma (if m=0 then (run fma x w bias n).carriedWeight else w m n)
      ((run fma x w bias n).carriedInput lane) ((run fma x w bias n).acc m lane) = _
    rw [ready.1,ready.2,ih (by omega)]
    by_cases hm : m=0 <;> simp [reduce,hm]
theorem ordered_reduction (fma : α → α → α → α) (x w : Nat → Nat → α) (bias : Nat → α)
  (m lane : Nat) :
  (run fma x w bias 256).acc m lane =
  reduce fma (w m) (fun k => x k lane) 256 (bias m) := by
  exact accumulator_prefix fma x w bias 256 m lane (by decide)
theorem original_input_reduction (fma : α → α → α → α) (w : Nat → Nat → α) (bias : Nat → α)
  (scratch : Scratch α) (input : Nat → α) (p m s : Nat) (hp : p < 7) (hs : s < width p) :
  (run fma (fun k lane => computePhase (entry scratch input p) (packed k lane)) w bias 256).acc m s =
  reduce fma (w m) (fun k => input (k*400+64*p+s)) 256 (bias m) := by
  rw [ordered_reduction]
  exact BlockMajor.ordered_reduction scratch input (w m) fma (bias m) p s hp hs
theorem input_load_count : 2+63*8+6 = (512 : Nat) := by decide
theorem broadcast_count : 1+63*24+23 = (1536 : Nat) := by decide
theorem fma_count : 63*48+48 = (3072 : Nat) := by decide
theorem charged_copy_bytes : (6*64+16)*256*4 = (409600 : Nat) := by decide
theorem main_tile_calls : 25*42 = (1050 : Nat) := by decide
theorem workspace_sufficient (shift k s : Nat) (ht : shift ≤ 15)
  (hk : k < 256) (hs : s < 64) : shift+packed k s < 256*96+16 := by
  exact BlockMajor.allocation shift k s ht hk hs

#print axioms rotate_four
#print axioms rotate_distinct
#print axioms initial_distinct
#print axioms register_budget
#print axioms steady_bounds
#print axioms epilogue_bounds
#print axioms epilogue_prefetch
#print axioms drain_no_future
#print axioms coverage
#print axioms unroll_order
#print axioms vector_bounds
#print axioms vector_mapping
#print axioms weight_bounds
#print axioms packed_injective
#print axioms vector_coverage
#print axioms scratch_ready
#print axioms scratch_lifetime
#print axioms prologue_ready
#print axioms carry_ready
#print axioms final_carry_unchanged
#print axioms accumulator_prefix
#print axioms ordered_reduction
#print axioms original_input_reduction
#print axioms input_load_count
#print axioms broadcast_count
#print axioms fma_count
#print axioms charged_copy_bytes
#print axioms main_tile_calls
#print axioms workspace_sufficient
end SoftwarePipeline

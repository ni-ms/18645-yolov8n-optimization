import Pipeline
open BlockMajor SoftwarePipeline
namespace WeightPipeline
def rotate (r : Roles) : Roles := ⟨r.weight,r.free,r.low,r.high⟩
theorem rotate_twice (r : Roles) : rotate (rotate r) = r := by rfl
theorem rotate_four (r : Roles) : rotate (rotate (rotate (rotate r))) = r := by rfl
theorem rotate_distinct (r : Roles) (h : distinct r) : distinct (rotate r) := by
  simp only [distinct,rotate] at *
  omega
theorem current_weight_bounds (k m : Nat) (hk : k < 256) (hm : m < 6) :
  k*6+m < 1536 := by omega
theorem next_weight_bounds (k : Nat) (hk : k < 255) : (k+1)*6 < 1536 := by omega
inductive Tag where
 | input : Nat → Nat → Tag
 | weight : Nat → Nat → Tag
 | unused : Tag
deriving DecidableEq
abbrev Slots := Nat → Tag
def put (st : Slots) (i : Nat) (v : Tag) : Slots := fun j => if j=i then v else st j
def preload23 (st : Slots) (r : Roles) (k : Nat) : Slots :=
  put (put st r.weight (.weight k 2)) r.free (.weight k 3)
theorem preload23_ready (st : Slots) (r : Roles) (k : Nat) (h : distinct r) :
  preload23 st r k r.weight = .weight k 2 ∧ preload23 st r k r.free = .weight k 3 ∧
  preload23 st r k r.low = st r.low ∧ preload23 st r k r.high = st r.high := by
  rcases h with ⟨a,b,c,d,e,f⟩
  simp [preload23,put,a,b,c,d,e,f,Ne.symm a,Ne.symm b,Ne.symm c,Ne.symm d,Ne.symm e,Ne.symm f]
theorem preload4_ready (st : Slots) (r : Roles) (k : Nat) (h : distinct r) :
  put st r.weight (.weight k 4) r.weight = .weight k 4 ∧
  put st r.weight (.weight k 4) r.free = st r.free ∧
  put st r.weight (.weight k 4) r.low = st r.low ∧
  put st r.weight (.weight k 4) r.high = st r.high := by
  rcases h with ⟨a,b,c,d,e,f⟩
  simp [put,a,b,c,d,e,f,Ne.symm f]
theorem preload5_ready (st : Slots) (r : Roles) (k : Nat) (h : distinct r) :
  put st r.free (.weight k 5) r.free = .weight k 5 ∧
  put st r.free (.weight k 5) r.weight = st r.weight ∧
  put st r.free (.weight k 5) r.low = st r.low ∧
  put st r.free (.weight k 5) r.high = st r.high := by
  rcases h with ⟨a,b,c,d,e,f⟩
  simp [put,a,b,c,d,e,f]
def futureSlots (st : Slots) (r : Roles) (k : Nat) : Slots :=
  put (put (put st r.weight (.input (k+1) 0)) r.low (.weight (k+1) 0))
    r.free (.input (k+1) 1)
theorem future_ready (st : Slots) (r : Roles) (k : Nat) (h : distinct r) :
  futureSlots st r k (rotate r).low = .input (k+1) 0 ∧
  futureSlots st r k (rotate r).high = .input (k+1) 1 ∧
  futureSlots st r k (rotate r).weight = .weight (k+1) 0 := by
  rcases h with ⟨a,b,c,d,e,f⟩
  simp [futureSlots,rotate,put,a,b,c,d,e,f,Ne.symm b]
def guardedFuture (st : Slots) (r : Roles) (k : Nat) : Slots :=
  if k+1 < 256 then futureSlots st r k else st
theorem drain_no_future (st : Slots) (r : Roles) : guardedFuture st r 255 = st := by
  simp [guardedFuture]
abbrev Acc (α : Type) := Nat → Nat → α
def pair (fma : α → α → α → α) (w : Nat → α) (x : Nat → α) (m : Nat)
  (acc : Acc α) : Acc α :=
  fun o lane => if o=m then fma (w m) (x lane) (acc o lane) else acc o lane
def stage (fma : α → α → α → α) (w : Nat → α) (x : Nat → α) (acc : Acc α) : Acc α :=
  pair fma w x 5 (pair fma w x 4 (pair fma w x 3
    (pair fma w x 2 (pair fma w x 1 (pair fma w x 0 acc)))))
theorem stage_update (fma : α → α → α → α) (w x : Nat → α) (acc : Acc α)
  (m lane : Nat) (hm : m < 6) :
  stage fma w x acc m lane = fma (w m) (x lane) (acc m lane) := by
  have h : m=0 ∨ m=1 ∨ m=2 ∨ m=3 ∨ m=4 ∨ m=5 := by omega
  rcases h with rfl | rfl | rfl | rfl | rfl | rfl <;> simp [stage,pair]
def step (fma : α → α → α → α) (x w : Nat → Nat → α) (k : Nat) (st : State α) : State α :=
  ⟨stage fma (fun m => if m=0 then st.carriedWeight else w m k) st.carriedInput st.acc,
    if k+1 < 256 then x (k+1) else st.carriedInput,
    if k+1 < 256 then w 0 (k+1) else st.carriedWeight⟩
def run (fma : α → α → α → α) (x w : Nat → Nat → α) (bias : Nat → α) : Nat → State α
  | 0 => prologue x w bias
  | n+1 => step fma x w n (run fma x w bias n)
theorem carry_ready (fma : α → α → α → α) (x w : Nat → Nat → α) (bias : Nat → α)
  (n : Nat) (hn : n < 256) :
  (run fma x w bias n).carriedInput=x n ∧ (run fma x w bias n).carriedWeight=w 0 n := by
  cases n with
  | zero => exact prologue_ready x w bias
  | succ n => simp [run,step,hn]
theorem ordered_prefix (fma : α → α → α → α) (x w : Nat → Nat → α) (bias : Nat → α)
  (n m lane : Nat) (hn : n ≤ 256) (hm : m < 6) :
  (run fma x w bias n).acc m lane =
  reduce fma (w m) (fun k => x k lane) n (bias m) := by
  induction n with
  | zero => rfl
  | succ n ih =>
    have ready := carry_ready fma x w bias n (by omega)
    change stage fma _ _ _ m lane = _
    rw [stage_update _ _ _ _ m lane hm,ready.1,ready.2,ih (by omega)]
    by_cases h : m=0 <;> simp [reduce,h]
theorem ordered_full (fma : α → α → α → α) (x w : Nat → Nat → α) (bias : Nat → α)
  (m lane : Nat) (hm : m < 6) :
  (run fma x w bias 256).acc m lane =
  reduce fma (w m) (fun k => x k lane) 256 (bias m) := by
  exact ordered_prefix fma x w bias 256 m lane (by decide) hm
theorem original_input_reduction (fma : α → α → α → α) (w : Nat → Nat → α) (bias : Nat → α)
  (scratch : Scratch α) (input : Nat → α) (p m s : Nat) (hp : p < 7) (hm : m < 6) (hs : s < width p) :
  (run fma (fun k lane => computePhase (entry scratch input p) (packed k lane)) w bias 256).acc m s =
  reduce fma (w m) (fun k => input (k*400+64*p+s)) 256 (bias m) := by
  rw [ordered_full _ _ _ _ m s hm]
  exact BlockMajor.ordered_reduction scratch input (w m) fma (bias m) p s hp hs
theorem same_read_counts : 2+63*8+6=512 ∧ 1+63*24+23=1536 := by decide

#print axioms rotate_twice
#print axioms rotate_four
#print axioms rotate_distinct
#print axioms current_weight_bounds
#print axioms next_weight_bounds
#print axioms preload23_ready
#print axioms preload4_ready
#print axioms preload5_ready
#print axioms future_ready
#print axioms drain_no_future
#print axioms stage_update
#print axioms carry_ready
#print axioms ordered_prefix
#print axioms ordered_full
#print axioms original_input_reduction
#print axioms same_read_counts
end WeightPipeline

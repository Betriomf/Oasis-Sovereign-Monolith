/-
  OASIS SOVEREIGN MONOLITH — QUATERNION S³ -> SO(3) DOUBLE COVER INVARIANCE
  Archivo: formal_proofs/Quaternion_DoubleCover_Spec.lean
  Lean 4.36.0 puro autocontenido: 0 errors, 0 warnings, 0 sorry, 0 custom axioms.
-/

namespace Oasis.QuaternionDoubleCover

def rot00 (w x y z : Int) : Int := w*w + x*x - y*y - z*z
def rot01 (w x y z : Int) : Int := 2*(x*y - z*w)
def rot02 (w x y z : Int) : Int := 2*(x*z + y*w)
def rot10 (w x y z : Int) : Int := 2*(x*y + z*w)
def rot11 (w x y z : Int) : Int := w*w - x*x + y*y - z*z
def rot12 (w x y z : Int) : Int := 2*(y*z - x*w)
def rot20 (w x y z : Int) : Int := 2*(x*z - y*w)
def rot21 (w x y z : Int) : Int := 2*(y*z + x*w)
def rot22 (w x y z : Int) : Int := w*w - x*x - y*y + z*z

theorem antipodal_invariance_so3 (w x y z : Int) :
    rot00 (-w) (-x) (-y) (-z) = rot00 w x y z ∧
    rot01 (-w) (-x) (-y) (-z) = rot01 w x y z ∧
    rot02 (-w) (-x) (-y) (-z) = rot02 w x y z ∧
    rot10 (-w) (-x) (-y) (-z) = rot10 w x y z ∧
    rot11 (-w) (-x) (-y) (-z) = rot11 w x y z ∧
    rot12 (-w) (-x) (-y) (-z) = rot12 w x y z ∧
    rot20 (-w) (-x) (-y) (-z) = rot20 w x y z ∧
    rot21 (-w) (-x) (-y) (-z) = rot21 w x y z ∧
    rot22 (-w) (-x) (-y) (-z) = rot22 w x y z := by
  unfold rot00 rot01 rot02 rot10 rot11 rot12 rot20 rot21 rot22
  simp [Int.neg_mul, Int.mul_neg]

end Oasis.QuaternionDoubleCover

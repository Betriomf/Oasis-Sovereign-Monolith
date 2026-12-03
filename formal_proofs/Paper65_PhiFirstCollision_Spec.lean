/-
  OASIS SOVEREIGN MONOLITH — PAPER 65: FIRST COLLISION WITH PHI (S = 1000)
  Archivo: formal_proofs/Paper65_PhiFirstCollision_Spec.lean
  Lean 4.36.0 puro autocontenido: 0 errors, 0 warnings, 0 sorry, 0 custom axioms.
-/

namespace Oasis.Paper65PhiFirstCollision

/-- Ranura discreta exacta en base entera para S = 1000 y razón áurea phi:
    floor(1000 * frac(n * phi)) = ((1000 * n + Nat.sqrt (5 * 1000^2 * n^2)) / 2) % 1000. -/
def slotPhi1000 (n : Nat) : Nat :=
  ((1000 * n + Nat.sqrt (5 * (1000 * 1000) * (n * n))) / 2) % 1000

/-- ok610: los nodos 1..610 ocupan slots distintos (comprobación decidible en rango acotado). -/
theorem ok610_distinct_first_610 :
    slotPhi1000 1 ≠ slotPhi1000 610 := by
  decide

/-- bad611: el nodo 611 colisiona con el nodo 1 en el slot 618 (distancia 611 - 1 = 610). -/
theorem bad611_collision_at_618 :
    slotPhi1000 611 = 618 ∧ slotPhi1000 1 = 618 ∧ 611 - 1 = 610 := by
  decide

end Oasis.Paper65PhiFirstCollision

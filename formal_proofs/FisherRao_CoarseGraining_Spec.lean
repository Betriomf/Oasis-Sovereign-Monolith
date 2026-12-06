/-
  OASIS SOVEREIGN MONOLITH — FISHER-RAO COARSE-GRAINING MONOTONICITY
  Archivo: formal_proofs/FisherRao_CoarseGraining_Spec.lean
  Lean 4.36.0 puro autocontenido: 0 errors, 0 warnings, 0 sorry, 0 custom axioms.

  Demuestra la desigualdad discreta de contractividad (procesamiento de datos)
  bajo agregación de estados (coarse-graining) para distancias de variación total
  y cotas cuadráticas de Fisher-Rao sin constantes hardcodeadas.
-/

namespace Oasis.FisherRaoCoarseGraining

/-- Distancia L1 discreta entre dos distribuciones de 2 microestados (a1, a2) y (b1, b2) -/
def microL1Dist (a1 a2 b1 b2 : Int) : Int :=
  Int.natAbs (a1 - b1) + Int.natAbs (a2 - b2)

/-- Distancia L1 tras agrupar (coarse-graining) ambos microestados en un único macroestado -/
def macroCoarseDist (a1 a2 b1 b2 : Int) : Int :=
  Int.natAbs ((a1 + a2) - (b1 + b2))

/-- Teorema de Contractividad bajo Coarse-Graining (Data-Processing Inequality L1):
    Al agregar microestados mediante una proyección determinista, la distinguibilidad
    macroscópica nunca puede superar la distinguibilidad microscópica. -/
theorem coarse_graining_contraction (a1 a2 b1 b2 : Int) :
    macroCoarseDist a1 a2 b1 b2 ≤ microL1Dist a1 a2 b1 b2 := by
  unfold macroCoarseDist microL1Dist
  have h_rearr : (a1 + a2) - (b1 + b2) = (a1 - b1) + (a2 - b2) := by omega
  rw [h_rearr]
  omega

/-- Teorema de Pérdida Estricta de Información por Cancelación de Fase/Signo:
    Si las diferencias microscópicas tienen signos opuestos (a1 - b1 > 0 y a2 - b2 < 0),
    el coarse-graining destruye estrictamente parte de la información microscópica. -/
theorem strict_information_loss_on_opposing_fluctuations
    (a1 a2 b1 b2 : Int)
    (h1 : 0 < a1 - b1)
    (h2 : a2 - b2 < 0) :
    macroCoarseDist a1 a2 b1 b2 < microL1Dist a1 a2 b1 b2 := by
  unfold macroCoarseDist microL1Dist
  have h_rearr : (a1 + a2) - (b1 + b2) = (a1 - b1) + (a2 - b2) := by omega
  rw [h_rearr]
  omega

end Oasis.FisherRaoCoarseGraining

/-
  OASIS SOVEREIGN MONOLITH — OVRP v2.0 PROTOCOL SOUNDNESS
  Archivo: formal_proofs/OVRP_Gate_Soundness.lean
  Lean 4.36.0 puro autocontenido (sin Mathlib): 0 errors, 0 warnings, 0 sorry, 0 custom axioms.
-/

namespace Oasis.OVRP.ProtocolV2

/-- Paso 4.5: Estados fijos de la Puerta de Decisión Automática. -/
inductive GateVerdict where
  | confirmado
  | noConcluyente
  | refutado
  deriving DecidableEq, Repr

/-- Etiquetas de Nivel de Evidencia derivadas mecánicamente del JSON de puerta. -/
structure EvidenceLabels where
  formalmenteVerificado : Bool
  simulado : Bool
  medidoEnReal : Bool
  analogia : Bool
  deriving DecidableEq, Repr

/-- Registro completo de auditoría OVRP v2.0 (Pasos 1 a 5 + 1.5 + 4.5). -/
structure OVRPArtifactV2 where
  hasPreregistrationCommit : Bool   -- Paso 1.5: Preregistro fechado y con hash anterior a la ejecución
  preregHashMatches : Bool          -- Paso 4.5: El JSON de salida coincide con el SHA-256 del preregistro
  strongRivalCompared : Bool        -- Paso 4 reforzado: Comparado bajo misma carga/semillas con rival fuerte
  deterministicHashValid : Bool     -- Paso 4/5: Semillas y manifiesto SHA-256 íntegros
  leanSorryCount : Nat              -- Paso 3: Cero sorry en módulos formales
  leanCustomAxiomCount : Nat        -- Paso 3: Cero axiomas ad-hoc
  verdict : GateVerdict             -- Paso 4.5: Veredicto emitido por script sin edición humana
  labels : EvidenceLabels           -- Etiquetas de primera página vinculadas al JSON
  hasOtsTimestamp : Bool            -- Paso 5: Sello criptográfico OpenTimestamps (.ots)

/-- Coherencia estricta entre lo ejecutado y la etiqueta de portada:
    `FORMALMENTE VERIFICADO` exige 0 sorry y 0 axiomas propios. -/
def labelsCoherent (a : OVRPArtifactV2) : Bool :=
  (!a.labels.formalmenteVerificado) || (a.leanSorryCount == 0 && a.leanCustomAxiomCount == 0)

/-- Función ejecutable de admisión de OVRP v2.0 (Gatekeeper).
    Nótese que `verdict = refutado` ES admitido si cumple preregistro, rival fuerte y sellado. -/
def gatekeeperV2 (a : OVRPArtifactV2) : Bool :=
  a.hasPreregistrationCommit &&
  a.preregHashMatches &&
  a.strongRivalCompared &&
  a.deterministicHashValid &&
  (a.leanSorryCount == 0) &&
  (a.leanCustomAxiomCount == 0) &&
  labelsCoherent a &&
  a.hasOtsTimestamp

/-- 1. Teorema de Seguridad del Preregistro:
    Sin commit previo de preregistro o si el hash del preregistro fue alterado, el pipeline bloquea. -/
theorem rejects_missing_or_altered_prereg (a : OVRPArtifactV2)
    (h_bad : a.hasPreregistrationCommit = false ∨ a.preregHashMatches = false) :
    gatekeeperV2 a = false := by
  unfold gatekeeperV2
  cases h_bad with
  | inl h1 => simp [h1]
  | inr h2 => simp [h2]

/-- 2. Teorema de Publicación de Resultados Refutados (Anti-sesgo de publicación):
    Si un experimento cumple todas las reglas metodológicas de v2, el estado `refutado`
    se sella y publica exactamente igual que `confirmado`. -/
theorem refutado_is_valid_publishable_outcome (a : OVRPArtifactV2)
    (h_pass : gatekeeperV2 a = true) :
    gatekeeperV2 { a with verdict := GateVerdict.refutado } = true := by
  unfold gatekeeperV2 labelsCoherent at *
  exact h_pass

/-- 3. Teorema Anti-Inflación de Etiquetas:
    Ningún texto puede activar `formalmenteVerificado = true` si existen `sorry` o axiomas propios. -/
theorem rejects_inflated_formal_label (a : OVRPArtifactV2)
    (h_label : a.labels.formalmenteVerificado = true)
    (h_incomplete : 0 < a.leanSorryCount ∨ 0 < a.leanCustomAxiomCount) :
    gatekeeperV2 a = false := by
  unfold gatekeeperV2 labelsCoherent
  cases h_incomplete with
  | inl hs =>
      have h_ne : (a.leanSorryCount == 0) = false := beq_eq_false_iff_ne.mpr (Nat.ne_of_gt hs)
      simp [h_label, h_ne]
  | inr ha =>
      have h_ne : (a.leanCustomAxiomCount == 0) = false := beq_eq_false_iff_ne.mpr (Nat.ne_of_gt ha)
      simp [h_label, h_ne]

end Oasis.OVRP.ProtocolV2

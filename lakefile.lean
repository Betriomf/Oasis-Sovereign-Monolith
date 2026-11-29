import Lake
open Lake DSL

package «oasis-spectral-series» where
  moreServerArgs := #[]

@[default_target]
lean_lib «OasisSpectralSeries» where
  srcDir := "formal_proofs"
  roots := #[
    `Paper42_WeilGUE_Spec,
    `Paper43_Ln10ZetaPotential_Spec,
    `Paper47_HilbertPolyaDuality_Spec,
    `Paper48_SpectralCompendium_Spec,
    `Paper49_AsymptoticGUE10k_Spec,
    `Paper50_MontgomeryBerryKeating_Spec,
    `Paper51_MultiDecadeResolution_Spec,
    `OasisSpectralSeries
  ]

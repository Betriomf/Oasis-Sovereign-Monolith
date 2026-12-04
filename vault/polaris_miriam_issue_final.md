# Issue propuesto (OVRP · Deducciones de trabajo, metodología Lean 4 y contraste)

**Título:** Propuesta de auditoría OVRP: deducciones de trabajo, metodología Lean 4 y contraste obligatorio (sin consejo médico)

Hola equipo, comparto una síntesis de conclusiones e hipótesis de trabajo generada bajo **OVRP** a partir de la información pública del caso, explicando cómo se ha construido y qué requiere contraste.

## 1. Deducciones / hipótesis de trabajo (sujetas a validación)
- **Heterogeneidad entre compartimentos:** ante la presencia de amplificaciones (`FGFR1`/8p11 y `11q13`), cambios en receptores hepáticos (`RE 0 %`, `RP 5 % 2+`, `HER2 0`, marcadores neuroendocrinos) y hallazgos en `ctDNA` (`ESR1 p.D538G`, variantes `RB1`) no vistos en hueso, como hipótesis de trabajo conviene no extrapolar un único muestreo a todo el cuadro sin contrastar informes y análisis célula a célula.
- **Tensión entre señal de imagen/proteína y ARN/ruido técnico:** discrepancias como la captación en PET `68Ga-DOTATOC` frente a señal baja/nula de `SSTR2`/`DLL3` en *single-cell* RNA (o diferencias de copias/pureza entre ensayos) sugieren priorizar `IHC` en material disponible y lecturas cuantitativas cuando corresponda, antes de fijar conclusiones.
- **Dependencia de sangre sana germinal y `HLA`/`MHC-I/B2M`:** formalmente, sin muestra normal pareada y tipaje `HLA` / estado de presentación antigénica, el margen para validar neoantígenos somáticos frente a germinales o rutas dependientes de `HLA` queda condicionado.
- **Alcance de Paper 40 y Paper 52 (DOI `10.5281/zenodo.24663900`):** al figurar `0/6` variantes *hotspot* de `TP53` (`R175H`, `R248Q`, `R273H`, `R249S`, `G245S`, `R282W`) confirmadas en el perfil reportado, no se aplican ciclos ATP ni ΔΔG de mutantes `TP53` al caso; ambos trabajos se usan solo como referencia de umbrales, conservación de presupuesto de evidencia y verificación formal.

## 2. Cómo lo hemos hecho
- Dataset OVRP de 8 ejes (`400 / 800` pts = `50,0 %`: `3` confirmados, `2` discrepancias/evolución, `3` pendientes) y comprobación de teoremas en **Lean 4.36.0** (`0` errores, `0` warnings, `0` `sorry`).

## 3. Qué hay que contrastar y límite médico
- Todo lo anterior debe contrastarse con los informes completos, resultados de laboratorio en curso (`WES`, `scRNA-seq 10x Flex`, `IHC` hepática de dianas, sangre sana/`HLA`) y el criterio clínico. **Esto es apoyo metodológico y de organización de información pública; no es consejo médico, diagnóstico ni indicación terapéutica.**

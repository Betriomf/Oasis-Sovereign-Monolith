# Dossier de Fuentes Unificadas — Ruta A (Para Cuaderno de Redacción)

## 1. Referencias de arXiv (2026) Incorporadas
- **arXiv:2612.06011v1** (V. Ripepi et al., *C-MetaLL XI*): Dependencia de la metalicidad en relaciones período-Wesenheit de 337 Cefeidas Clásicas con paralajes de Gaia DR4. Confirma que los sistemáticos locales de $H_0$ residen en la calibración astrofísica de Cefeidas (`CEPH_DIST`), no en fechas `PKMJD` de supernovas.
- **arXiv:2611.17538v1** (A. Al Zaif et al.): Multipolos en galaxias de IllustrisTNG para cosmografía por retardo temporal de lentes gravitacionales fuertes. Sonda independiente de Cefeidas y SN Ia.
- **arXiv:2607.26105v1** (G. G. Luciano, O. Luongo, M. Muccino): Consecuencias cosmológicas de entropía de Barrow-Tsallis con dimensión anómala dependiente de la escala energética.
- **arXiv:2604.04422v1** (S. Lee): Perspectiva geométrica de la información (matriz de Fisher y rotación de autovectores) sobre la tensión de Hubble en $w\mathrm{CDM}$.

## 2. Ecuaciones Teóricas de la Ruta A (Secciones 2 y 3)
- **Acción informacional de Fisher–Rao:**
  $$I[g^{\mathrm{FR}}, \Psi] = \int_{\mathcal{M}} \sqrt{-g^{\mathrm{FR}}} \left[ \frac{c^4}{16\pi G_{\mathrm{eff}}} \left(R^{\mathrm{FR}} - 2\Lambda_{\mathrm{info}}\right) + \mathcal{L}_{\mathrm{matter}}(\Psi, g^{\mathrm{FR}}) \right] \mathrm{d}^4\theta$$
- **Límite débil newtoniano (Poisson):**
  $$\nabla^2 \Phi = 4\pi G_{\mathrm{eff}}\, \rho_{\mathrm{info}}$$
- **Flujo de grupo de renormalización $\beta_G(\kappa)$ bajo coarse-graining $\kappa(\lambda) = \ln \lambda$:**
  $$\beta_G(\kappa) \equiv \frac{\mathrm{d}G_{\mathrm{eff}}}{\mathrm{d}\kappa} = (2 - \eta_{\mathrm{FR}})\, G_{\mathrm{eff}}(\kappa) - \frac{\gamma_0}{\kappa_0}\, G_{\mathrm{eff}}(\kappa)^2, \qquad G_{\mathrm{eff}}^* = \frac{(2 - \eta_{\mathrm{FR}})\kappa_0}{\gamma_0}$$
- **Matiz termodinámico de Landauer:** Restringir transiciones a subespacios áureos reduce la entropía efectiva por paso de planificación a $\log_2 \varphi \approx 0.694\text{ bits}$ ($k_B T \ln\varphi$), sin violar el límite físico fundamental de Landauer ($k_B T \ln 2$) por bit físico borrado.

## 3. Cierre Negativo en Pantheon+ SH0ES (Apéndice A — 4 Controles OVRP)
1. **Control ciego de red ($\kappa \approx 2.3$):** Sin divisor fijado en el código, $\hat{\kappa}_{\mathrm{phys}} = 0.4859 \pm 0.0597$ ($\mathrm{CV} = 12.29\%$), mientras el control nulo aleatorio da $\hat{\kappa}_{\mathrm{null}} = 2.0985 \pm 0.3175$.
2. **Pantheon+ $N = 1590$ (errores diagonales):** $\chi^2(\varphi) = 684.7085$ idéntico a $\sqrt{2}$ ($684.7085$) e indistinguible de 25 controles aleatorios ($684.9738$); degeneración por reescalado.
3. **Pantheon+ $N = 1448$ (covarianza completa `STAT+SYS` $1448 \times 1448$ + `PKMJD`):** Acoplamiento rígido ($k=0$) $\alpha_\varphi = \ln(\varphi)/(4\pi)$ da $\chi^2_{\mathrm{cov}} = 1335.8041$ ($\Delta\mathrm{BIC} = -14.7429$ frente a $\Lambda\mathrm{CDM}$ $1321.0611$, $p = 0.6300$). Periodograma sobre `PKMJD` reales da potencia $1.6631$ ($p = 0.2070$, $\Delta H_0 = -0.1640\text{ km/s/Mpc}$).
4. **Muestra estratificada `USED_IN_SH0ES_HF == 1` deduplicada por `CID` ($N_{\mathrm{CID}} = 238$):** Sin señal en marco del observador ($p = 0.8470$) ni en tiempo propio $\mathrm{PKMJD}/(1+z_{\mathrm{HEL}})$ ($p = 0.2060$), con desplazamiento $\Delta H_0 = -0.3630\text{ km/s/Mpc}$.

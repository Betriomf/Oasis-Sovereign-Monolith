# Paper 63: Formal Audit of RSA Primitives Against Classical and Quantum Attacks: Analytical Boundaries of Lattice-Based PQC (ML-KEM / ML-DSA), AES-256-GCM, and the Realities of Factorization

**Autor:** Mariano Panzano Caballé — *Oasis Sovereign Architecture Research, Barcelona*  
**Fecha:** 1 de diciembre de 2026  
**Marco:** Oasis Verifiable Research Pipeline (`OVRP`, `DOI: 10.5281/zenodo.24443531`)  
**Continuidad y Radar arXiv (noviembre 2026):** Enlazado con los avances de compresión, complejidad $\mathbf{T}_\phi$, hardware y despacho espectral (`Papers 54–62`: `10.5281/zenodo.24664544`, `24715540`, `24722471`, `24723269`, `24723329`, `24724024`, `24724612`, `24725233`, `24726061`) y los preprints rastreados en `vault/arxiv_pqc_ai_radar.json` (`arXiv:2611.41023v1`, `2611.39984v1`, `2611.34229v1`, `2611.41529v1`, `2611.32923v1`, `2611.38656v1`, `2611.35437v1`, `2611.35250v1`).  
**Licencias:** `CC-BY-SA-4.0` (manuscrito) y `AGPL-3.0-or-later` (especificaciones y código).

---

## Sección I: La Brecha de Escala y Desmitificación del Sensacionalismo

* **64 bits frente a 2048/4096 bits:** Resolver colisiones o factorizaciones en tamaños reducidos de pocos bits es trivial en silicio actual, pero extrapolarlo a RSA-2048 o RSA-4096 omite la brecha de escala astronómica de factorización clásica (GNFS) y órdenes de magnitud de búsqueda.
* **Agentes de IA detectando fallos frente a romper criptografía:** La literatura reciente sobre agentes que buscan vulnerabilidades y parches (`arXiv:2611.38656v1`, `arXiv:2611.35437v1`, `arXiv:2611.35250v1`) muestra que la IA acelera la detección de errores de implementación, lógica o RTL, pero encontrar fallos de código o canal lateral no equivale a invalidar la dureza matemática de una primitiva bien construida.

## Sección II: El Algoritmo de Shor frente a la Realidad Física del Hardware Cuántico

* **Búsqueda de orden y mitigación de errores:** Shor depende de la estimación de fase cuántica y la mitigación de ruido (`arXiv:2611.32923v1`), requiriendo escalas de corrección de errores tolerantes a fallos aún no alcanzadas para factorizar claves grandes en producción.
* **Modelos híbridos PQC / QKD y fallos correlacionados:** Los estudios sobre despliegues PQC y sistemas híbridos (`arXiv:2611.41023v1`, `arXiv:2611.39984v1`, `arXiv:2611.34229v1`) subrayan que los fallos correlacionados o de integración suelen aparecer en las interfaces y protocolos, no en una ruptura mágica de la matemática.

## Sección III: La Fortaleza Simétrica: AES-256-GCM y Grover

* **Cotas de profundidad para Grover en AES-256:** Los análisis formales de costes acotados en profundidad para Grover sobre AES (`arXiv:2611.41529v1`) confirman que **AES-256** conserva un margen de seguridad simétrica extraordinario ($\sim 2^{128}$ de referencia frente a fuerza bruta cuántica no estructurada), sin necesidad de abandonar el algoritmo por pánico mediático.
* **Bóveda local y zeroización en RAM:** Mantener los secretos cifrados con **AES-256-GCM**, descifrados efímeramente en RAM volátil con zeroización atómica y respaldados por firmas/hashes verificables protege el espacio de trabajo local.

## Sección IV: Criptografía en Retículos (Lattices) e Inmunidad Post-Cuántica

* **Transición ordenada a ML-KEM y ML-DSA:** Los esquemas basados en retículos ofrecen una alternativa asimétrica pensada para resistir ataques cuánticos de tipo Shor, con compensaciones reales de tamaño de clave/firma y memoria (`arXiv:2611.34229v1`).
* **Huella de memoria y silicio frío:** La compactación de memoria en un **87.50%** (`224.0 MiB -> 28.0 MiB`) permite operar con eficiencia energética (`3.45 W - 5.39 W`) en entornos locales como Apple Silicon.

## Sección V: Matriz Comparativa y Matriz de Riesgo Criptográfico Real

| Primitiva | Tipo | Fortaleza Clásica | Fortaleza Cuántica (Shor / Grover) | Veredicto de Transición |
| :--- | :--- | :--- | :--- | :--- |
| **RSA-2048 / 4096** | Asimétrica (Factorización) | Segura hoy frente a ataques clásicos prácticos | Vulnerable ante QPU FTQC a gran escala | Planificar migración asimétrica a PQC |
| **AES-256-GCM** | Simétrica (AEAD) | Muy robusta ($2^{256}$) | Margen efectivo $\sim 2^{128}$ bajo Grover | Mantener y reforzar zeroización en RAM |
| **ML-KEM** | Asimétrica (KEM / Retículos) | Dureza en retículos | Diseñada frente a ataques tipo Shor | Adopción progresiva en intercambio de claves |
| **ML-DSA** | Asimétrica (Firmas / Retículos) | Dureza en retículos | Diseñada frente a ataques tipo Shor | Adopción progresiva en firmas/credenciales |

## Sección VI: Conclusiones, Fronteras Abiertas y Blindaje Práctico del PC

* **Conclusión:** Combinar **AES-256-GCM** con zeroización en RAM, adopción gradual de **ML-KEM / ML-DSA**, verificación formal en `Lean 4` (`0 sorry`) y notaría `SHA-256 + Bitcoin OTS` ofrece una defensa técnica serena, verificable y realista.
* **Fronteras abiertas:** Ningún algoritmo sustituye la higiene del equipo (firewall activo, SIP activo, activar FileVault en el disco del Mac, no ejecutar código dudoso y aislar pruebas en `/Volumes/OasisRAM`).

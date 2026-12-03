# Paper 65: El primer choque con φ

**Bitácora de una medición: reparto áureo de nodos, distancias de Fibonacci y cotas de Lucas**

**Estado:** Borrador actualizado pre-Zenodo (2 de diciembre de 2026) — resultados empíricos reproducibles en el rango medido, no demostrados en general.  
**Artefactos de soporte:** `vault/paper65_phi_n_col_ratio.csv` (`4901` filas, $S \in [100, 5000]$), `vault/paper65_phi_ratio_vs_fib.png` y `papers/paper65_phi_first_collision/SHA256SUMS.txt`.  
**Nota visual:** Toda ilustración geométrica (como una espiral áurea con cuadrados de Fibonacci) es ilustración editorial, no un dato experimental.

---

## 1. Resumen

Medimos el reparto determinista de nodos $n = 1, 2, \dots$ en una tabla de $S$ ranuras usando la proporción áurea $\varphi = \frac{1+\sqrt{5}}{2}$ mediante $\lfloor S \cdot \operatorname{frac}(n \cdot \varphi) \rfloor \bmod S$ (equivalente a $\lfloor S \cdot n \cdot \varphi \rfloor \bmod S$), calculada con aritmética entera exacta.

Tres resultados quedan **verificados** en el rango medido:
1. La distancia $n - m$ entre los dos nodos del primer choque es siempre un número de Fibonacci (`0` excepciones en `4901` tamaños $S \in [100, 5000]$).
2. Si $S$ es un número de Fibonacci, no hay choque hasta el nodo $n = S + 1$ (`8` de `8` casos en el rango: `144, 233, 377, 610, 987, 1597, 2584, 4181`).
3. Para cada distancia de Fibonacci $F$, los tamaños $S$ (no Fibonacci) que producen dicha distancia forman un intervalo $[S_{\min}, S_{\max}]$, con solapamiento entre ventanas de $F$ consecutivos.

Como **hipótesis** (no demostrada), en las `13` ventanas completas observadas hasta $S = 50000$ ($F_k$ de `55` a `17711`), $S_{\max}$ queda entre `2` y `5` unidades por debajo del número de Lucas correspondiente $L_k$ ($S_{\max} = L_k - c$), acercándose $S_{\max}/F_k$ a $\sqrt{5} \approx 2.236068$. Documentamos también hipótesis descartadas y errores de registro porque registrar lo que no funciona o lo que se corrigió protege la honestidad científica de la bitácora. Estos resultados conectan con literatura clásica (teorema de las tres distancias de Steinhaus/Sós, fracciones continuas, retículas de Fibonacci y sucesiones de baja discrepancia): el valor del trabajo está en la medición sistemática con enteros exactos y en la trazabilidad de lo descartado.

---

## 2. Motivación y marco

La pregunta práctica era si repartir nodos con la proporción áurea evita colisiones mejor que otras reglas y si existe un umbral de carga aprovechable. La conjetura inicial —un umbral general en torno al `61.8 %` ($1/\varphi \approx 0.618034$)— no se sostuvo. Lo que quedó es más ordenado: cuando el reparto falla, falla con una estructura de Fibonacci y Lucas reconocible.

Esto no es un resultado nuevo en matemáticas: el teorema de las tres distancias y las sucesiones de baja discrepancia ya describen el buen comportamiento de los múltiplos de $\varphi$ módulo $1$. La aportación aquí es la medición sistemática, con enteros exactos, y la bitácora completa de lo que se descartó por el camino.

---

## 3. Definiciones y método

* **Ranura entera exacta:** Para $S \ge 1$ y $n \ge 1$, se define $\operatorname{slot}_\varphi(S, n) = \lfloor S \cdot \operatorname{frac}(n \cdot \varphi) \rfloor \bmod S$, implementada sin punto flotante como:
  $$\operatorname{slot}_\varphi(S, n) = \bigl((S \cdot n + \operatorname{isqrt}(5 \cdot S^2 \cdot n^2)) \mathbin{//} 2\bigr) \bmod S$$
* **Primera colisión y distancia:** El menor índice $n$ tal que existe $m < n$ con $\operatorname{slot}(n) = \operatorname{slot}(m)$; su distancia es $\Delta = n - m$.
* **Escaneos:** Barrido exacto de $S \in [100, 5000]$ (`4901` filas en CSV) y escaneo de ventanas de Fibonacci hasta $S = 50000$ (el tramo `20000..50000` arrancó en $S = 13200$).
* **Simulación de reintentos y métrica:** Inserciones de `N` nodos en `S = 1000` ranuras con `max_retries = 25` (salvo que se indique otro tope); si un nodo ocupa la ranura `cand` en el reintento `r` (`0`-indexado), su coste sintético es `r * S + cand`, y si agota los reintentos recibe `max_retries * S`. Se comparan `consec` (IDs `1..N`), `hash` (IDs derivados de SHA-256 por trial) y `full_jitter` (*backoff* exponencial acotado con jitter uniforme).

---

## 4. Resultados verificados

1. **La distancia del primer choque es siempre Fibonacci:** `0` distancias no Fibonacci en las `4901` filas auditadas ($S \in [100, 5000]$).
2. **Si $S$ es Fibonacci, no hay choque hasta $N = S + 1$** (distancia $S$): `8` de `8` casos (`S = 144, 233, 377, 610, 987, 1597, 2584, 4181`).
3. **Caso canónico $S = 1000$:** primera colisión en el nodo `611` con el nodo `1` (ranura `618`, distancia `610`), tras `610` ranuras distintas previas. Cálculo entero exacto (`isqrt`).
4. **Convergentes e intermedios:** la regla «distancia igual a un denominador de convergente o fracción intermedia (semiconvergente)» tiene `0` fallos en los `19316` casos evaluados; para $\varphi$ solo aparecen distancias de Fibonacci en $S \in [1, 5000]$. La versión «solo convergentes» es falsa: `125` de `19316` casos son intermedios.
5. **Ventanas:** para cada distancia $F$ de Fibonacci, los tamaños $S$ (no Fibonacci) con distancia $F$ forman un intervalo $[S_{\min}, S_{\max}]$, y las ventanas de $F$ consecutivos se solapan.

---

## 5. Hipótesis no demostradas

1. **Cota de Lucas ($S_{\max} = L_k - c$):** En las `13` ventanas completas del escaneo hasta $S = 50000$ ($F_k = 55, 89, 144, 233, 377, 610, 987, 1597, 2584, 4181, 6765, 10946, 17711$), $S_{\max}$ queda a `2`–`5` unidades por debajo de su número de Lucas $L_k$ (`c = 2, 3, 3, 2, 4, 5, 3, 2, 2, 3, 3, 2, 3`), incluyendo $F_k = 10946$ ($S_{\max} = 24474$, $L_k = 24476$, $c = 2$, $S_{\max}/F_k = 2.235885$) y $F_k = 17711$ ($S_{\max} = 39600$, $L_k = 39603$, $c = 3$, $S_{\max}/F_k = 2.235899$). El cociente $S_{\max}/F_k$ llega a `2.235899` en $F_k = 17711$, acercándose a $\sqrt{5} \approx 2.236068$ en coherencia con $L_k/F_k \to \sqrt{5}$. La constante $c$ no tiene regla cerrada conocida y la relación no está demostrada.

*Nota de rango:* En el escaneo $S \le 5000$, las ventanas $F = 55$ y $F = 2584$ estaban truncadas por los bordes del rango y no cuentan para la cota. En el escaneo hasta `50000`, $F = 28657$ quedó truncada en el límite superior (`50000`) y se excluye; en $F = 6765$, $S_{\min} = 13200$ es el borde inferior del tramo `[13200, 50000]`, mientras que $S_{\max} = 15124$ (`c = 3`) es un máximo interior válido.

---

## 6. Hipótesis descartadas

1. **Umbral $n_{\text{col}} / S \to 1/\varphi$:** Valores medidos: `0.468` ($S = 500$), `0.611` ($S = 1000$), `0.5005` ($S = 2000$), `0.5327` ($S = 3000$), `0.519` ($S = 5000$). La coincidencia en $S = 1000$ era eso, una coincidencia.
2. **$(N - 1) / S = 61.8 \%$ constante:** Sigue un patrón de picos y valles, no una constante.
3. **$\text{dist} = \text{máx Fibonacci} \le S / \varphi$:** Se cumple en `3287` de `4893` tamaños no Fibonacci (`67 %`), con `1606` excepciones (por ejemplo, $S = 111..139$ da distancia `89` cuando la regla predecía `55`).
4. **Ventaja general de $\varphi$ con IDs *hasheados*:** Ninguna (ver sección 7).
5. **Lean «verificado»:** El archivo Lean previo tenía errores de reducción con `decide`; la marca de verificación era solo el eco del comando. No hay prueba formal verificada en este borrador.
6. **Simulación `25000 ± 0` en $N = S$:** Era saturación del tope de reintentos (`max_retries * slots`), no un resultado comparativo.
7. **Errata de extrapolación:** Afirmaciones previas (propias y de textos de IA) como `S_max = 5775` para $F = 2584$, o un `100 %` para la regla $S/\varphi$, eran erróneas o extrapoladas fuera del rango medido. Se documentan porque registrar los descartes y los errores refuerza la credibilidad de la bitácora.

---

## 7. Barrido de carga

**$S = 1000$, IDs consecutivos (`consec`):** `P99` plano en `990` hasta el `60 %` de carga, sin reintentos; salta a `1653` (`62 %`), `3307` (`64 %`), `4634` (`66 %`), `5453` (`68 %`) y `5570` (`70 %`); `0.000 %` de fallos hasta el `74 %`. El salto del `P99` es en parte un efecto de percentil: basta que algo más del `1 %` de los nodos reintente para que el `P99` se mueva.

**Comparativa a `30 / 50 / 70 / 90 %` de carga (`200` trials):** `consec` obtiene `P99` de `991.0, 990.0, 5570.0` y `12586.0` (fallos de `0 %, 0 %, 0 %` y `0.222 %`), pero es determinista (`sd = 0.0`, sin variabilidad entre repeticiones). Al `90 %`, `hash` y `full_jitter` empatan cerca del tope `25000` (`P99` `24509.0 ± 1022.8` vs. `24474.9 ± 807.2`; fallos `1.166 %` vs. `0.945 %`). `hash` mejora el `P99` frente a `full_jitter` entre el `30 %` y el `70 %` (`3333.8` vs. `10843.2` al `30 %`, `5251.1` vs. `12972.4` al `50 %`, `10010.5` vs. `16141.0` al `70 %`).

---

## 8. Conclusión divulgativa, límites y reproducibilidad

Imagina una tabla de $S$ casillas y nodos que van llegando. Los colocamos con la proporción áurea, saltando de forma lo más desigual posible. Si $S$ es un número de Fibonacci (`144, 233, 610, 987...`), los nodos entran sin chocar hasta llenar la tabla. Si no lo es, el primer choque llega antes, y la distancia entre los dos nodos que chocan es siempre un número de Fibonacci. Además, hasta dónde llega cada distancia queda cerca de los números de Lucas: unos pocos puntos por debajo de $L_k$, en los `13` casos completos medidos hasta $S = 50000$. Lo que no hace: no es un truco universal, no hay ningún umbral mágico del `61.8 %`, no hay ventaja general frente a un reintento aleatorio con IDs *hasheados*, y no hay nada que patentar. En una frase: $\varphi$ reparte perfecto en tamaños Fibonacci, y cuando falla, falla con una estructura de Fibonacci y Lucas muy ordenada. Un gol de aprendizaje, no de patente.

**Límites.** La mayoría de resultados cubren $S \in [100, 5000]$; las ventanas, hasta $S = 50000$. El modelo es determinista en `consec` y simplificado frente a una red real. Nada de lo anterior es una demostración formal ni una medición de red física.

**Trabajo futuro.** Buscar una regla para la constante $c = L_k - S_{\max}$ y, si la hipótesis aguanta, una demostración formal de la cota de Lucas.

**Reproducibilidad.** Calculado en Python (`math.isqrt`, sin punto flotante) con integridad verificada mediante `SHA256SUMS.txt` sobre `PAPER_65_PRIMER_CHOQUE_PHI.md`, `vault/paper65_phi_n_col_ratio.csv` y `vault/paper65_phi_ratio_vs_fib.png`.

---

## Apéndice: Tabla de auditoría

| Afirmación / Hipótesis | Estado | Evidencia / Motivo |
|---|---|---|
| $S = 1000$: primera colisión en $n = 611$ con $m = 1$, distancia `610` | Verificado | Cálculo entero exacto (`isqrt`); `610` ranuras distintas previas y choque en `n = 611` (ranura `618`) |
| La distancia $n - m$ es siempre Fibonacci | Verificado | `4901` filas auditadas en CSV, $S \in [100, 5000]$: `0` distancias no Fibonacci |
| Si $S$ es Fibonacci, no hay choque hasta $N = S + 1$ | Verificado | `8` de `8` casos: $S = 144, 233, 377, 610, 987, 1597, 2584, 4181$ |
| Regla «convergente o intermedio» | Verificado | `0` fallos en `19316` casos; solo Fibonacci para $\varphi$ en $S = 1..5000$; «solo convergentes» falso (`125/19316` intermedios) |
| Ventanas $[S_{\min}, S_{\max}]$ por cada $F$, solapadas entre $F$ consecutivos | Verificado | Escaneos $S \in [100, 5000]$ y hasta $S = 50000$ (borde inferior de tramo en `S_min = 13200` para $F = 6765$) |
| $S_{\max} = L_k - c$ con $c \in [2, 5]$ y $S_{\max}/F_k \to \sqrt{5}$ | Hipótesis | `13` de `13` ventanas completas hasta $S = 50000$ (`c` entre `2` y `5`; `S_max/F` `2.235899` en $F = 17711$ vs. $\sqrt{5} = 2.236068$); sin demostración |
| Umbral $n_{\text{col}} / S \to 1/\varphi$ | Descartado | `0.468, 0.611, 0.5005, 0.5327, 0.519` para $S = 500..5000$; coincidencia puntual en $S = 1000$ |
| $(N - 1) / S = 61.8 \%$ constante | Descartado | Es una escalera / patrón de picos y valles |
| $\text{dist} = \text{máx Fibonacci} \le S / \varphi$ | Descartado | `3287` de `4893` (`67 %`); `1606` excepciones (ej. $S = 111..139$ da `89`, la regla predecía `55`) |
| Ventaja general de $\varphi$ con IDs *hasheados* | Descartado | `hash` y `full_jitter` empatan al `90 %` de carga (`P99` `24509.0` vs. `24474.9`) |
| Lean «verificado» | Descartado | Fallos de reducción con `decide`; la marca era solo el eco del comando |
| Simulación `25000 ± 0` en $N = S$ | Descartado | Saturación del tope de reintentos, no un resultado comparativo |
| `S_max = 5775` para $F = 2584$; `100 %` para la regla $S/\varphi$ | Descartado | Extrapolaciones fuera del rango medido (`5000` era borde de rango) |

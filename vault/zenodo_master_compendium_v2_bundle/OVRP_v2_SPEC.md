# OVRP v2: del método de publicación al método de verdad

Extiende el Oasis Verifiable Research Pipeline (OVRP) descrito en `papers/paper_meta_infrastructure/oasis_verifiable_research_pipeline.tex` y resumido en `docs/OVRP_B2B_EXECUTIVE_DOSSIER.md`.

## Idea en una frase

OVRP v1 garantiza que lo publicado es íntegro, tiene fecha y se puede repetir. No garantiza que la idea sea cierta. OVRP v2 añade pasos que obligan a decidir qué se predice y qué lo refutaría antes de mirar los datos, y a escribir el resultado sin interpretarlo.

## Los cinco pasos de v1 (sin cambios)

1. Recuperar antecedentes, teoremas, benchmarks y DOIs desde el grafo (Graphity).
2. Redactar hipótesis, LaTeX y pruebas en C99 con IA local.
3. Comprobar lo matemático en Lean (cero errores, cero avisos, cero `sorry`, sin axiomas propios).
4. Simulaciones deterministas en C99.
5. Sellar: manifiesto SHA-256, OpenTimestamps y depósito en Zenodo.

## Pasos nuevos en v2

### Paso 1.5: Preregistro (antes de escribir código o correr nada)

Un archivo con fecha, en el repo y con commit, antes de la primera ejecución. Una página, con:

- Pregunta en una frase (un experimento por paper).
- Predicción concreta, con números.
- Métrica y umbral que la refutaría.
- Rivales que se usarán (ver paso 4).
- Datos que se usarán, y si son públicos y distintos de los ya usados.
- Semillas, versiones y comando único para repetirlo.

Regla: el preregistro no se edita después de correr. Si hay que cambiarlo, se crea uno nuevo y el anterior se queda.

### Paso 4 reforzado: rival fuerte obligatorio

- Todo resultado se compara con al menos un método serio ya conocido, no solo con el básico (por ejemplo, jitter decorrelado o un backoff bien ajustado frente a uno exponencial simple).
- Misma carga, mismos datos y mismas semillas para todos.
- Se informa media y desviación sobre varias repeticiones, no una sola corrida.
- Cuando existe, se añade una prueba en entorno real (por ejemplo, sockets reales o dos máquinas), aparte de la simulación.

### Paso 4.5: Puerta de decisión (nuevo, entre el 4 y el 5)

Un script decide solo, aplicando el umbral del preregistro, sin interpretación humana. Tres estados fijos:

| Estado | Significa |
|---|---|
| CONFIRMADO | La métrica cumple el umbral frente al rival fuerte, en todas las repeticiones previstas. |
| NO CONCLUYENTE | Resultado entre el umbral y el ruido, o datos insuficientes. |
| REFUTADO | La métrica no cumple el umbral, o pierde frente al rival fuerte. |

El script escribe el estado en un JSON junto con el hash del preregistro. El paso 5 sella el resultado tal cual, también si es REFUTADO. Un paper refutado se publica igual: es un resultado válido.

### Etiqueta de nivel de evidencia (nuevo, obligatoria en cada paper)

Aparece en la primera página, generada a partir de lo que de verdad se hizo:

- `FORMALMENTE VERIFICADO`: la parte matemática pasó Lean. No dice nada sobre el mundo real.
- `SIMULADO`: resultado de un modelo o simulación.
- `MEDIDO EN REAL`: medido en un sistema o con datos reales.
- `ANALOGÍA`: relación matemática sin predicción contrastada.

Un paper puede llevar varias etiquetas, pero solo las que cumple. Ningún texto, humano o de otra IA, puede subir una etiqueta sin que cambie el JSON de la puerta.

## Flujo completo v2

1. Recuperar antecedentes (v1-1).
1.5. Preregistrar (nuevo).
2. Redactar hipótesis, LaTeX y C99 (v1-2).
3. Lean (v1-3).
4. Simulación con rival fuerte (v1-4 reforzado).
4.5. Puerta: confirmado / no concluyente / refutado (nuevo).
5. Sellar resultado y etiqueta (v1-5).

## Lista de comprobación por paper

- [ ] Preregistro con fecha, anterior a la primera ejecución.
- [ ] Un solo experimento, pregunta en una frase.
- [ ] Rival fuerte y misma carga.
- [ ] Semillas, versiones y hashes registrados.
- [ ] Comando único de reproducción probado.
- [ ] Estado de la puerta escrito por el script.
- [ ] Etiqueta de nivel de evidencia coherente con el JSON.
- [ ] Sellado y DOI.

## Límites

Este protocolo reduce el riesgo de encontrar lo que uno espera, pero no lo elimina: los rivales y los umbrales los sigue eligiendo el autor. Lo más útil es que otra persona los revise antes de correr.

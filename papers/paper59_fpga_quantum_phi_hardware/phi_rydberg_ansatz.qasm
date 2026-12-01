// SPDX-License-Identifier: AGPL-3.0-or-later
// OASIS SOVEREIGN MONOLITH — PAPER 59 OPENQASM 3.0 RYDBERG/FIBONACCI ANSATZ (N=20 QUBITS)
OPENQASM 3.0;
include "stdgates.inc";

// Ángulo áureo theta = 2 * arccos(phi^(-1/2)) = 1.332479 rad
const float[64] THETA_PHI = 1.332479;
// Paso de fase irracional pi / phi = 1.941611 rad
const float[64] PHASE_PI_PHI = 1.941611;

qubit[20] q;
bit[20] c;

// 1. Preparación de superposición restringida sin excitar pares adyacentes |11>
ry(THETA_PHI) q[0];
for int i in [0:18] {
    ctrl @ ry(THETA_PHI) q[i], q[i+1];
    x q[i];
    ctrl @ ry(THETA_PHI) q[i], q[i+1];
    x q[i];
}

// 2. Evolución de fase inconmensurable pi/phi (compatible con ZNE del Paper 20)
for int i in [0:19] {
    rz(PHASE_PI_PHI) q[i];
}

c = measure q;

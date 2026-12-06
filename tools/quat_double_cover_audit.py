import math
import numpy as np

def quat_from_axis_angle(axis, theta):
    u = np.asarray(axis, dtype=np.float64)
    u = u / np.linalg.norm(u)
    s = math.sin(theta / 2.0)
    return np.array([math.cos(theta / 2.0), u[0]*s, u[1]*s, u[2]*s], dtype=np.float64)

def quat_to_matrix(q):
    w, x, y, z = q
    return np.array([
        [1 - 2*(y*y + z*z), 2*(x*y - z*w),     2*(x*z + y*w)],
        [2*(x*y + z*w),     1 - 2*(x*x + z*z), 2*(y*z - x*w)],
        [2*(x*z - y*w),     2*(y*z + x*w),     1 - 2*(x*x + y*y)],
    ], dtype=np.float64)

def euler_zyx_matrix(yaw, pitch, roll):
    cz, sz = math.cos(yaw), math.sin(yaw)
    cy, sy = math.cos(pitch), math.sin(pitch)
    cx, sx = math.cos(roll), math.sin(roll)
    Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    return Rz @ Ry @ Rx

def run_audit():
    axis = [0.3, -0.7, 0.65]
    q_0 = quat_from_axis_angle(axis, 0.0)
    q_2pi = quat_from_axis_angle(axis, 2.0 * math.pi)
    q_4pi = quat_from_axis_angle(axis, 4.0 * math.pi)

    R_pos = quat_to_matrix(q_2pi)
    R_neg = quat_to_matrix(-q_2pi)
    antipodal_so3_diff = float(np.max(np.abs(R_pos - R_neg)))
    spinor_2pi_diff = float(np.linalg.norm(q_2pi - (-q_0)))
    spinor_4pi_diff = float(np.linalg.norm(q_4pi - q_0))

    # Gimbal lock en Euler: pitch = pi/2 colapsa yaw y roll en un único grado de libertad
    R_gimbal_1 = euler_zyx_matrix(0.4, math.pi / 2.0, 0.1)
    R_gimbal_2 = euler_zyx_matrix(0.9, math.pi / 2.0, 0.6)  # yaw - roll = 0.3 constante
    gimbal_collinearity = float(np.max(np.abs(R_gimbal_1 - R_gimbal_2)))
    ortho_err = float(np.max(np.abs(R_pos.T @ R_pos - np.eye(3))))

    print("=== AUDITORÍA CUATERNIONES S³ -> SO(3) (DOBLE RECUBRIMIENTO & GIMBAL LOCK) ===")
    print(f"• Rotación 2π (360°) en S³: ||q(2π) - (-q(0))|| = {spinor_2pi_diff:.3e} (inversión de fase espinorial)")
    print(f"• Rotación 4π (720°) en S³: ||q(4π) - (+q(0))|| = {spinor_4pi_diff:.3e} (retorno completo en S³)")
    print(f"• Invariancia SO(3) antipodal: max|R(q) - R(-q)| = {antipodal_so3_diff:.3e} | Ortogonalidad: {ortho_err:.3e}")
    print(f"• Colapso Gimbal Lock Euler (pitch=π/2): max|R(0.4,π/2,0.1) - R(0.9,π/2,0.6)| = {gimbal_collinearity:.3e}")

if __name__ == "__main__":
    run_audit()

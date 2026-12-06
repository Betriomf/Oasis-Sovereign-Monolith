import math
import random

def quat_mul(q1, q2):
    w1, x1, y1, z1 = q1
    w2, x2, y2, z2 = q2
    return (
        w1*w2 - x1*x2 - y1*y2 - z1*z2,
        w1*x2 + x1*w2 + y1*z2 - z1*y2,
        w1*y2 - x1*z2 + y1*w2 + z1*x2,
        w1*z2 + x1*y2 - y1*x2 + z1*w2,
    )

def quat_conj(q):
    w, x, y, z = q
    return (w, -x, -y, -z)

def quat_from_axis_angle(axis, theta):
    ax, ay, az = axis
    norm = math.sqrt(ax*ax + ay*ay + az*az)
    ux, uy, uz = ax/norm, ay/norm, az/norm
    s = math.sin(theta / 2.0)
    return (math.cos(theta / 2.0), ux*s, uy*s, uz*s)

def rotate_vec_quat(q, v):
    p = (0.0, v[0], v[1], v[2])
    r = quat_mul(quat_mul(q, p), quat_conj(q))
    return (r[1], r[2], r[3])

def rodrigues_matrix(axis, theta):
    ax, ay, az = axis
    norm = math.sqrt(ax*ax + ay*ay + az*az)
    x, y, z = ax/norm, ay/norm, az/norm
    c = math.cos(theta)
    s = math.sin(theta)
    t = 1.0 - c
    return [
        [t*x*x + c,   t*x*y - s*z, t*x*z + s*y],
        [t*x*y + s*z, t*y*y + c,   t*y*z - s*x],
        [t*x*z - s*y, t*y*z + s*x, t*z*z + c],
    ]

def rotate_vec_mat(R, v):
    return tuple(sum(R[i][j] * v[j] for j in range(3)) for i in range(3))

def run_demo():
    rng = random.Random(42)
    max_err = 0.0
    for _ in range(1000):
        axis = (rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))
        theta = rng.uniform(0, 2 * math.pi)
        v = (rng.uniform(-10, 10), rng.uniform(-10, 10), rng.uniform(-10, 10))
        vq = rotate_vec_quat(quat_from_axis_angle(axis, theta), v)
        vm = rotate_vec_mat(rodrigues_matrix(axis, theta), v)
        err = math.sqrt(sum((vq[i] - vm[i])**2 for i in range(3)))
        max_err = max(max_err, err)

    print("=== ROTACIONES 3D: CUATERNIONES UNITARIOS S³ VS MATRICES SO(3) ===")
    print(f"• 1.000 rotaciones aleatorias en R³ -> Error máximo ||v_quat - v_mat|| = {max_err:.3e}")
    print("• Conclusión geométrica: S³ es el recubrimiento doble de SO(3); los 4 componentes de q")
    print("  parametrizan rotaciones espaciales en 3D sin gimbal lock y sin añadir una 4ª dimensión física.")

if __name__ == "__main__":
    run_demo()

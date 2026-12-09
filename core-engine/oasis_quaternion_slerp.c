#include <stdint.h>
#include <math.h>

typedef struct {
    double w, x, y, z;
} oasis_quat_t;

static inline oasis_quat_t quat_norm(oasis_quat_t q) {
    double inv = 1.0 / sqrt(q.w*q.w + q.x*q.x + q.y*q.y + q.z*q.z);
    q.w *= inv; q.x *= inv; q.y *= inv; q.z *= inv;
    return q;
}

oasis_quat_t oasis_quat_slerp(oasis_quat_t a, oasis_quat_t b, double t) {
    double dot = a.w*b.w + a.x*b.x + a.y*b.y + a.z*b.z;
    if (dot < 0.0) { b.w = -b.w; b.x = -b.x; b.y = -b.y; b.z = -b.z; dot = -dot; }
    if (dot > 0.9995) {
        oasis_quat_t r = { a.w + t*(b.w - a.w), a.x + t*(b.x - a.x), a.y + t*(b.y - a.y), a.z + t*(b.z - a.z) };
        return quat_norm(r);
    }
    double theta_0 = acos(dot);
    double theta = theta_0 * t;
    double sin_theta = sin(theta);
    double sin_theta_0 = sin(theta_0);
    double s0 = cos(theta) - dot * sin_theta / sin_theta_0;
    double s1 = sin_theta / sin_theta_0;
    oasis_quat_t out = { s0*a.w + s1*b.w, s0*a.x + s1*b.x, s0*a.y + s1*b.y, s0*a.z + s1*b.z };
    return out;
}

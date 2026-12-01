"""3-D space for the pen's camera and characters: quaternions, slerp, look-at, perspective projection.

Sources (theory only, original code): Dunn & Parberry, *3D Math Primer for Graphics and Game Development*
(free online, gamemath.com) ch.8 (orientation: matrices, Euler, quaternions, slerp); Lengyel ch.4-5;
Strang, *Linear Algebra and Its Applications* (orthogonal matrices, projections).

Measured guarantees: quaternion -> matrix is orthonormal with det +1; q and -q give the same rotation;
slerp has constant angular speed and stays unit length; look-at sends the target to the view axis;
perspective projection preserves straight lines (collinear points stay collinear).
"""
from __future__ import annotations
import math
import numpy as np


def quat_axis_angle(axis, angle):
    a = np.asarray(axis, float)
    a = a / np.linalg.norm(a)
    return np.concatenate([[math.cos(angle / 2)], math.sin(angle / 2) * a])


def quat_mul(q, r):
    w1, x1, y1, z1 = q
    w2, x2, y2, z2 = r
    return np.array([w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2, w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
                     w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2, w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2])


def quat_to_matrix(q):
    w, x, y, z = np.asarray(q, float) / np.linalg.norm(q)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
                     [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                     [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])


def slerp(q0, q1, t):
    q0, q1 = np.asarray(q0, float), np.asarray(q1, float)
    d = float(np.dot(q0, q1))
    if d < 0:  # take the short way round
        q1, d = -q1, -d
    if d > 0.9995:
        q = q0 + t * (q1 - q0)
        return q / np.linalg.norm(q)
    th = math.acos(d)
    return (math.sin((1 - t) * th) * q0 + math.sin(t * th) * q1) / math.sin(th)


def look_at(eye, target, up=(0, 1, 0)):
    """World->camera rotation+translation (camera looks down -z)."""
    eye, target = np.asarray(eye, float), np.asarray(target, float)
    f = target - eye
    f /= np.linalg.norm(f)
    r = np.cross(f, up)
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    R = np.stack([r, u, -f])
    return R, -R @ eye


def project(points, R, t, fov_y_deg=36.0, width=1080, height=1920):
    """Pinhole projection to pixels (origin top-left). fov is VERTICAL."""
    P = (np.asarray(points, float) @ R.T) + t
    f = 0.5 * height / math.tan(math.radians(fov_y_deg) / 2)
    z = -P[:, 2]
    x = width / 2 + f * P[:, 0] / z
    y = height / 2 - f * P[:, 1] / z
    return np.stack([x, y], 1), z


def horizontal_fov(fov_y_deg, width, height):
    return math.degrees(2 * math.atan(math.tan(math.radians(fov_y_deg) / 2) * width / height))


def selftest():
    q = quat_mul(quat_axis_angle([1, 2, 3], 0.7), quat_axis_angle([0, 1, 0], -1.1))
    M = quat_to_matrix(q)
    ortho = float(np.max(np.abs(M @ M.T - np.eye(3))))
    det = float(np.linalg.det(M))
    sign = float(np.max(np.abs(quat_to_matrix(-q) - M)))
    q0, q1 = quat_axis_angle([0, 0, 1], 0.0), quat_axis_angle([0, 0, 1], 2.0)
    angs = [2 * math.acos(min(1, abs(slerp(q0, q1, t)[0]))) for t in np.linspace(0, 1, 11)]
    speed_err = float(np.max(np.abs(np.diff(angs) - 0.2)))
    R, tr = look_at([3, 2, 5], [0, 1, 0])
    cam = R @ np.array([0, 1, 0]) + tr
    axis_err = float(np.hypot(cam[0], cam[1]))
    line = np.array([[0, 0, 0], [1, 0.5, -1], [2, 1, -2]], float)
    px, _ = project(line, R, tr)
    a, b = px[1] - px[0], px[2] - px[0]
    collinear = float(abs(a[0] * b[1] - a[1] * b[0]))
    out = {"ortho_err": ortho, "det": det, "double_cover_err": sign, "slerp_speed_err": speed_err,
           "lookat_axis_err": axis_err, "collinear_err_px2": collinear,
           "hfov_for_36_vertical_9x16": horizontal_fov(36, 1080, 1920)}
    out["ok"] = ortho < 1e-12 and abs(det - 1) < 1e-12 and sign < 1e-12 and speed_err < 1e-9 and axis_err < 1e-12 and collinear < 1e-6
    return out

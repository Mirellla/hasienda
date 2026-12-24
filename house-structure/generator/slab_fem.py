"""Plate bending on a rectangular grid: 12-dof Kirchhoff elements, beams along grid lines, line supports."""
import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import splu

E, NU = 31e6, 0.2
MON = [(0, 0), (1, 0), (0, 1), (2, 0), (1, 1), (0, 2), (3, 0), (2, 1), (1, 2), (0, 3), (3, 1), (1, 3)]


def _d(p, n):
    c = 1.0
    for i in range(n): c *= p - i
    return c


def row(x, y, dx, dy):
    return np.array([_d(i, dx) * _d(j, dy) * (x ** max(i - dx, 0) if i >= dx else 0) * (y ** max(j - dy, 0) if j >= dy else 0) for i, j in MON])


def element(a, b, h):
    """Stiffness, unit-load vector and curvature operator at the centre and corners; dofs (w, w,x, w,y) per node, ccw."""
    N = [(0, 0), (a, 0), (a, b), (0, b)]
    Ci = np.linalg.inv(np.array([row(x, y, *d) for x, y in N for d in ((0, 0), (1, 0), (0, 1))]))
    D = E * h ** 3 / 12 / (1 - NU ** 2) * np.array([[1, NU, 0], [NU, 1, 0], [0, 0, (1 - NU) / 2]])
    B = lambda x, y: -np.array([row(x, y, 2, 0), row(x, y, 0, 2), 2 * row(x, y, 1, 1)]) @ Ci
    g, wg = np.polynomial.legendre.leggauss(4); K = np.zeros((12, 12)); f = np.zeros(12)
    for u, wu in zip(g, wg):
        for v, wv in zip(g, wg):
            x, y, w = a * (u + 1) / 2, b * (v + 1) / 2, wu * wv * a * b / 4; Bm = B(x, y); K += w * Bm.T @ D @ Bm; f += w * (row(x, y, 0, 0) @ Ci)
    return K, f, D @ B(a / 2, b / 2)


def beam(L, EI):
    return EI / L ** 3 * np.array([[12, 6 * L, -12, 6 * L], [6 * L, 4 * L * L, -6 * L, 2 * L * L], [-12, -6 * L, 12, -6 * L], [6 * L, 2 * L * L, -6 * L, 4 * L * L]])


class Plate:
    def __init__(self, xs, ys, inside, h):
        self.xs, self.ys, self.h = np.asarray(xs), np.asarray(ys), h; nx, ny = len(xs), len(ys); self.nid = lambda i, j: i * ny + j; self.n = 3 * nx * ny
        self.els = [(i, j) for i in range(nx - 1) for j in range(ny - 1) if inside((xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2)]
        self.R, self.C, self.V = [], [], []; self.cache = {}; self.dofs = {}; self.beams = {}
        for e in self.els:
            i, j = e; key = (round(xs[i + 1] - xs[i], 6), round(ys[j + 1] - ys[j], 6))
            if key not in self.cache: self.cache[key] = element(*key, h)
            d = [3 * self.nid(*n) + k for n in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)) for k in range(3)]; self.dofs[e] = (d, key); self._add(d, self.cache[key][0])
        self.used = np.zeros(self.n, bool)
        for d, _ in self.dofs.values(): self.used[d] = True
        self.fixed = np.zeros(self.n, bool)

    def _add(self, d, K):
        a = np.array(d); self.R.append(np.repeat(a, len(a))); self.C.append(np.tile(a, len(a))); self.V.append(K.ravel())

    def ix(self, x): return int(np.argmin(abs(self.xs - x)))
    def iy(self, y): return int(np.argmin(abs(self.ys - y)))

    def line(self, x0, y0, x1, y1):
        if abs(x0 - x1) < 1e-9: i = self.ix(x0); return [(i, j) for j in range(self.iy(min(y0, y1)), self.iy(max(y0, y1)) + 1)]
        j = self.iy(y0); return [(i, j) for i in range(self.ix(min(x0, x1)), self.ix(max(x0, x1)) + 1)]

    def add_beam(self, name, line, EI):
        N = self.line(*line); k = 1 if abs(line[1] - line[3]) < 1e-9 else 2; segs = []
        for p, q in zip(N, N[1:]):
            L = self.xs[q[0]] - self.xs[p[0]] + self.ys[q[1]] - self.ys[p[1]]; d = [3 * self.nid(*p), 3 * self.nid(*p) + k, 3 * self.nid(*q), 3 * self.nid(*q) + k]
            self._add(d, beam(L, EI)); segs.append((p, q, L, d))
        self.beams[name] = (segs, EI)

    def support(self, nodes):
        for n in nodes: self.fixed[3 * self.nid(*n)] = True

    def factor(self):
        self.K = sp.csr_matrix((np.concatenate(self.V), (np.concatenate(self.R), np.concatenate(self.C))), shape=(self.n, self.n))
        self.free = np.where(self.used & ~self.fixed)[0]; self.lu = splu(self.K[self.free][:, self.free].tocsc())

    def load(self, q=None, points=(), lines=()):
        """q(x, y) on elements; points (x, y, P); lines ((x0, y0, x1, y1), p per metre) on grid lines."""
        f = np.zeros(self.n)
        if q:
            for (i, j), (d, key) in self.dofs.items(): f[d] += self.cache[key][1] * q((self.xs[i] + self.xs[i + 1]) / 2, (self.ys[j] + self.ys[j + 1]) / 2)
        for x, y, P in points:   # bilinear share between the four nodes around the point
            i = min(max(np.searchsorted(self.xs, x) - 1, 0), len(self.xs) - 2); j = min(max(np.searchsorted(self.ys, y) - 1, 0), len(self.ys) - 2)
            u, v = (x - self.xs[i]) / (self.xs[i + 1] - self.xs[i]), (y - self.ys[j]) / (self.ys[j + 1] - self.ys[j])
            for (a, b), s in (((i, j), (1 - u) * (1 - v)), ((i + 1, j), u * (1 - v)), ((i, j + 1), (1 - u) * v), ((i + 1, j + 1), u * v)):
                if s > 1e-9: f[3 * self.nid(a, b)] += P * s
        for ln, p in lines:
            N = self.line(*ln)
            for a, b in zip(N, N[1:]):
                L = self.xs[b[0]] - self.xs[a[0]] + self.ys[b[1]] - self.ys[a[1]]
                for n in (a, b): f[3 * self.nid(*n)] += p * L / 2
        return f

    def solve(self, f):
        u = np.zeros(self.n); u[self.free] = self.lu.solve(f[self.free]); return dict(u=u, r=self.K @ u - f, f=f)

    def moments(self, s):
        """{element: (mx, my, mxy)}, positive when the underside is in tension."""
        return {e: self.cache[k][2] @ s['u'][d] for e, (d, k) in self.dofs.items()}

    def beam_forces(self, s, name):
        """[(node, moment, shear)] along the beam, both ends of every segment; the slab strip acts on top of it."""
        segs, EI = self.beams[name]; out = []
        for p, q, L, d in segs: F = beam(L, EI) @ s['u'][d]; out += [(p, F[1], F[0]), (q, -F[3], F[0])]
        return out

"""Linear 3D frame: Timoshenko members with rigid end offsets, rigid diaphragm, footing springs. Metres, kN."""
import numpy as np

E, G = 31e6, 31e6 / 2.4


def member(L, A, Iy, Iz, J, Asy, Asz):
    """Local 12x12 stiffness; x along the member, Iz bends in x-y, Iy in x-z."""
    K = np.zeros((12, 12)); K[np.ix_([0, 6], [0, 6])] = E * A / L * np.array([[1, -1], [-1, 1]]); K[np.ix_([3, 9], [3, 9])] = G * J / L * np.array([[1, -1], [-1, 1]])
    for I, As, d, s in ((Iz, Asy, (1, 5, 7, 11), 1), (Iy, Asz, (2, 4, 8, 10), -1)):
        f = 12 * E * I / (G * As * L * L); k = E * I / (1 + f) / L ** 3
        K[np.ix_(d, d)] += k * np.array([[12, s * 6 * L, -12, s * 6 * L], [s * 6 * L, (4 + f) * L * L, -s * 6 * L, (2 - f) * L * L], [-12, -s * 6 * L, 12, -s * 6 * L], [s * 6 * L, (2 - f) * L * L, -s * 6 * L, (4 + f) * L * L]])
    return K


def carry(r):
    """Displacements at a point r away from its node, rigid link."""
    T = np.eye(6); x, y, z = r; T[:3, 3:] = [[0, z, -y], [-z, 0, x], [y, -x, 0]]; return T


class Space:
    def __init__(self): self.xyz, self.el, self.k, self.fix = {}, {}, [], []
    def node(self, n, p): self.xyz[n] = np.array(p, float)
    def add(self, name, a, b, pa, pb, sec, up=(0, 0, 1)):
        """Member from point pa (rigid to node a) to pb (rigid to node b); sec = (A, I about the horizontal axis, I about up, J, As vertical, As sideways)."""
        pa, pb = np.array(pa, float), np.array(pb, float); L = np.linalg.norm(pb - pa); x = (pb - pa) / L; u = np.array(up, float); y = np.cross(u, x); y /= np.linalg.norm(y); z = np.cross(x, y); R = np.array([x, y, z])
        A, Iv, Is, J, Av, As = sec; T = np.zeros((12, 12)); T[:3, :3] = T[3:6, 3:6] = T[6:9, 6:9] = T[9:, 9:] = R
        O = np.zeros((12, 12)); O[:6, :6] = carry(pa - self.xyz[a]); O[6:, 6:] = carry(pb - self.xyz[b]); self.el[name] = dict(a=a, b=b, K=member(L, A, Iv, Is, J, As, Av), T=T @ O, L=L)
    def spring(self, n, r, k): self.k.append((n, carry(r).T @ np.diag(k) @ carry(r)))
    def solve(self, loads, master, z):
        """loads: {case: {node: 6-vector}}; 'master' takes the in-plane load of the diaphragm at height z."""
        N = {n: 6 * i for i, n in enumerate(self.xyz)}; m = 6 * len(N); K = np.zeros((m, m))
        for e in self.el.values(): d = [*range(N[e['a']], N[e['a']] + 6), *range(N[e['b']], N[e['b']] + 6)]; K[np.ix_(d, d)] += e['T'].T @ e['K'] @ e['T']
        for n, k in self.k: d = range(N[n], N[n] + 6); K[np.ix_(d, d)] += k
        free, C = [], []; top = {n for n, p in self.xyz.items() if n.startswith('T')}; cols = m + 3; full = np.zeros((m, cols)); used = []
        for n, i in N.items():
            for j in range(6):
                if n in top and j in (0, 1, 5): continue
                full[i + j, i + j] = 1; used.append(i + j)
            if n in top: x, y = self.xyz[n][:2] - master; full[i, m] = 1; full[i, m + 2] = -y; full[i + 1, m + 1] = 1; full[i + 1, m + 2] = x; full[i + 5, m + 2] = 1
        used += [m, m + 1, m + 2]; C = full[:, used]; Kr = C.T @ K @ C; out = {}
        for c, l in loads.items():
            f = np.zeros(m); q = np.zeros(cols)
            for n, v in l.items():
                if n == 'master': q[m:] = v
                else: f[N[n]:N[n] + 6] += v
            u = C @ np.linalg.solve(Kr, C.T @ f + q[used]); out[c] = dict(u={n: u[i:i + 6] for n, i in N.items()}, F={k: e['K'] @ e['T'] @ np.r_[u[N[e['a']]:N[e['a']] + 6], u[N[e['b']]:N[e['b']] + 6]] for k, e in self.el.items()})
        return out

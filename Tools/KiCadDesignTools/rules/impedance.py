"""Trace impedance and propagation delay on a fab stackup (2D field solver).

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.rules.impedance layers --board <board dir> --target 50
    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.rules.impedance z0   --board <board dir> --layer L4 --target 50
    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.rules.impedance z0   --stackup JLC06161H-3313E --layer L1 --width 0.156
    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.rules.impedance diff --board <board dir> --layer L1 --target 100 --gap 0.15
    options: --copper MM  --mask <site>|none  --tol PCT  --res MM  --box MM

    from Tools.KiCadDesignTools.rules import impedance as imp
    xs = imp.Stack.for_board("<board dir>")       # the stackup named in board.toml and its [layers] roles
    xs = imp.Stack.load("JLC06161H-3313E")        # the stackup alone (see below), or imp.Stack(stackup_obj, roles)
    xs.signal_layers(); xs.references("L4")       # ((plane above, height mm) or None, (plane below, height) or None)
    xs.z0("L4", 0.134); xs.zdiff("L1", 0.104, 0.15); xs.pair(...); xs.eeff(...); xs.delay("L4", 0.134)  # ps/mm
    xs.width_for_z0("L4", 50); xs.width_for_zdiff("L1", 100, 0.15); xs.table(target=50)

Where the numbers come from:
- Dielectrics and copper: the stackup file Tools/KiCadDesignTools/data/stackups/<name>.toml (core.stackup). Its
  [impedance] table holds the fab calculator's parameters: the copper thickness it assumes (copper_mil outer /
  inner; without it the rows' thickness) and per fab site the solder mask on laminate and on copper, the mask's Er
  and the etch taper (sites; the first is the default; without any: no mask, rectangular traces).
- Layer purposes: board.toml [layers] roles. A ground or power layer is a plane; each signal (or mixed) layer is
  referenced to the nearest plane above and below it. Copper of a signal layer lying between a trace and its plane
  counts as dielectric, filled with the prepreg beside it. An outer layer needs a plane on its inner side; an inner
  layer needs one on both sides (no embedded microstrip).
- Without layer purposes (Stack.load, --stackup) every copper layer is taken as a signal layer whose references are
  the neighbouring copper layers: the fab calculator's convention.

Method: quasi-TEM. Solve div(eps grad phi) = 0 on the cross-section with a
finite-volume 5-point scheme on a graded tensor grid (fine at the trace corners),
trace at 1 V, reference planes and the outer box at 0 V. The linear system is
eliminated directly (block-tridiagonal, numpy only, no scipy).
C is taken from the field energy, once with the dielectrics and once with
everything replaced by air:  Z0 = eta0 / sqrt(C * C_air), C in units of eps0,
eeff = C / C_air, delay = sqrt(eeff) / c.
Differential: half the cross-section with the symmetry plane at 0 V (odd mode),
Zdiff = 2 * Zodd. Single-ended and even mode use a Neumann symmetry plane.

Assumptions (all lengths in mm):
- Lossless, zero frequency dispersion; Er values are the fab's back-fitted ones.
- Width is the trace BOTTOM width; the top is narrower by the etch taper (trapezoid,
  staircased on the grid). Gap is edge to edge at the bottom.
- Outer layers: solder mask = a flat coat on the laminate plus a conformal coat
  over the trace (top and sides). Inner layers: no mask; the trace sits on the core
  beside it (on the side of the nearer plane when both or neither neighbour is a core)
  and is embedded in the dielectric on the other side.
- Reference planes are solid and infinite; the box walls are far enough not to
  matter (see Tools/KiCadDesignTools/tests/impedance/check.py for the benchmark).
Results are CALCULATED values. The fab's own calculator is the authority; widths
used on a board are confirmed there by the user (RUL-3).
"""
import argparse
import math
import os
import sys

# The solve is hundreds of small dense inversions. Multithreaded OpenBLAS makes
# those 100-1000x slower on this machine (0.1 s becomes minutes), so BLAS is held
# to one thread: by environment variable if numpy is not loaded yet, and around
# each solve through the OpenBLAS library numpy ships (see _one_blas_thread).
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import numpy as np

from Tools.KiCadDesignTools.core import stackup as _stackup

MIL = 0.0254
ETA0 = 376.730313668
PS_PER_MM = 1e3 / 299.792458        # delay of 1 mm in vacuum, ps
NO_MASK = "none"                    # the mask set without solder mask (always there)
PLANE_ROLES = ("ground", "power")
ROLES = ("signal", "ground", "power", "mixed")

RES = 0.00075    # finest cell size at the trace corners
GROW = 0.08      # cell size grows by this fraction of the distance to a corner
BOX = 3.0        # clear distance from the trace to the side wall / air lid


class ImpedanceError(ValueError):
    pass


# --------------------------------------------------------------------------- grid
def _find_openblas():
    """(get, set) thread-count functions of numpy's bundled OpenBLAS, or None."""
    try:
        import ctypes, glob
        libs = os.path.join(os.path.dirname(os.path.dirname(np.__file__)), "numpy.libs")
        for path in glob.glob(os.path.join(libs, "*openblas*")):
            lib = ctypes.CDLL(path)
            for prefix, suffix in (("scipy_", "64_"), ("scipy_", ""), ("", "64_"), ("", "")):
                try:
                    return (getattr(lib, prefix + "openblas_get_num_threads" + suffix),
                            getattr(lib, prefix + "openblas_set_num_threads" + suffix))
                except AttributeError:
                    pass
    except Exception:
        pass
    return None


_OPENBLAS = _find_openblas()


class _one_blas_thread:
    """Context: one BLAS thread inside, the caller's setting restored after."""
    def __enter__(self):
        self.n = None
        if _OPENBLAS:
            self.n = _OPENBLAS[0]()
            _OPENBLAS[1](1)

    def __exit__(self, *exc):
        if self.n:
            _OPENBLAS[1](self.n)


def _mesh(breaks, corners, res, hmax):
    """Graded 1D mesh through every breakpoint, cell size res at `corners`."""
    breaks = sorted(set(round(b, 9) for b in breaks))
    corners = np.array(sorted(corners))
    t = np.geomspace(1e-6, 0.5, 120)
    t = np.concatenate(([0.0], t, 1 - t[-2::-1], [1.0]))
    out = [breaks[0]]
    for a, b in zip(breaks[:-1], breaks[1:]):
        p = a + (b - a) * t
        size = np.minimum(hmax, res + GROW * np.abs(p[:, None] - corners[None, :]).min(axis=1))
        n_cum = np.concatenate(([0.0], np.cumsum(np.diff(p) * 0.5 * (1 / size[1:] + 1 / size[:-1]))))
        n = max(1, math.ceil(n_cum[-1] - 1e-9))
        out.extend(np.interp(np.linspace(0, n_cum[-1], n + 1)[1:], n_cum, p))
        out[-1] = b
    return np.array(out)


def _energy(g_x, g_y, fixed, value):
    """Field energy of the 5-point system = capacitance per length in units of eps0.

    g_x[i,j] links nodes (i,j)-(i+1,j), g_y[i,j] links (i,j)-(i,j+1). With the nodes
    split into fixed (f) and free (u):  E = v'K_ff v - r' K_uu^-1 r,  r = -K_uf v.
    The second term comes from a block-tridiagonal elimination along the first
    axis (one dense block per grid column), so no potential map is stored.
    """
    nx, ny = fixed.shape
    free = ~fixed
    diag = np.zeros((nx, ny))
    rhs = np.zeros((nx, ny))
    diag[:-1] += g_x; diag[1:] += g_x; diag[:, :-1] += g_y; diag[:, 1:] += g_y
    rhs[:-1] += g_x * value[1:]; rhs[1:] += g_x * value[:-1]      # value is 0 at free nodes
    rhs[:, :-1] += g_y * value[:, 1:]; rhs[:, 1:] += g_y * value[:, :-1]
    diag[fixed] = 1.0
    rhs[fixed] = 0.0
    bx = g_x * (free[:-1] & free[1:])
    by = g_y * (free[:, :-1] & free[:, 1:])
    energy = (g_x * np.diff(value, axis=0) ** 2).sum() + (g_y * np.diff(value, axis=1) ** 2).sum()

    idx = np.arange(ny)
    inv = r = None
    for i in range(nx):
        s = np.zeros((ny, ny))
        s[idx, idx] = diag[i]
        s[idx[:-1], idx[1:]] = -by[i]
        s[idx[1:], idx[:-1]] = -by[i]
        r_i = rhs[i]
        if i:
            b = bx[i - 1]
            s -= b[:, None] * inv * b[None, :]
            r_i = r_i + b * (inv @ r)
        inv = np.linalg.inv(s)
        inv[np.abs(inv) < 1e-100] = 0.0          # far couplings decay into denormals, which are very slow
        r = np.where(np.abs(r_i) < 1e-100, 0.0, r_i)
        energy -= r @ (inv @ r)
    return float(energy)


def _capacitance(x, y, eps, fixed, value):
    """Capacitance per length of the 1 V trace, in units of eps0."""
    dx, dy = np.diff(x), np.diff(y)
    ex = np.zeros((len(x) - 1, len(y)))          # eps * dy summed over the two cells beside an x-link
    ex[:, :-1] += eps * dy[None, :] / 2
    ex[:, 1:] += eps * dy[None, :] / 2
    ey = np.zeros((len(x), len(y) - 1))
    ey[:-1] += eps * dx[:, None] / 2
    ey[1:] += eps * dx[:, None] / 2
    g_x, g_y = ex / dx[:, None], ey / dy[None, :]
    with _one_blas_thread():
        if len(x) < len(y):                      # keep the dense blocks small
            return _energy(g_y.T, g_x.T, fixed.T, value.T)
        return _energy(g_x, g_y, fixed, value)




# --------------------------------------------------------------------------- geometry
def _mode_z(sec, mk, width, gap, mode, t, etch, res, box):
    """Impedance and eeff of one trace of the cross-section `sec`. gap None: single-ended. mode 'odd' / 'even'.

    sec["below"]: dielectric (thickness, Er) from the trace bottom down to its reference plane at y = 0 (the side the
    trace sits on); sec["above"]: from the trace top up to the other plane, or None (solder mask `mk` and air)."""
    if width - etch <= 0:
        raise ImpedanceError("width %.4f mm is not wider than the etch taper %.4f mm" % (width, etch))
    x_in = 0.0 if gap is None else gap / 2      # inner bottom edge of the trace (half-domain x >= 0)
    x_c = x_in + width / 2 if gap is not None else 0.0
    x_out = x_c + width / 2
    x_max = x_out + box
    y_b = sum(h for h, _ in sec["below"])       # trace bottom
    y_t = y_b + t
    coat, base = mk["coat"], mk["base"]
    if sec["above"] is None:
        y_max = y_t + box
        above = []
    else:
        above = sec["above"]
        y_max = y_t + sum(h for h, _ in above)

    xs = [0.0, x_out, x_out - etch / 2, x_out + coat, x_max]
    x_corners = [x_out, x_out - etch / 2]
    if gap is not None:
        xs += [x_in, x_in + etch / 2, max(0.0, x_in - coat)]
        x_corners += [x_in, x_in + etch / 2]
    ys = [0.0, y_b, y_t, y_b + base, y_t + coat, y_max]
    acc = 0.0
    for h, _ in sec["below"]:
        acc += h; ys.append(acc)
    acc = y_t
    for h, _ in above:
        acc += h; ys.append(acc)
    x = _mesh(xs, x_corners, res, box / 12)
    y = _mesh(ys, [y_b, y_t], res, box / 12)

    def half_width(yy):                         # trapezoid half width at height yy
        return width / 2 - etch / 2 * np.clip((yy - y_b) / t, 0, 1)

    tiny = 1e-9
    X, Y = np.meshgrid(x, y, indexing="ij")
    trace = (Y >= y_b - tiny) & (Y <= y_t + tiny) & (np.abs(X - x_c) <= half_width(Y) + tiny)
    fixed = trace.copy()
    value = trace.astype(float)
    fixed[:, 0] = fixed[:, -1] = fixed[-1, :] = True
    if mode == "odd":
        fixed[0, :] = True

    xc_, yc_ = np.meshgrid((x[:-1] + x[1:]) / 2, (y[:-1] + y[1:]) / 2, indexing="ij")
    eps = np.ones_like(xc_)
    acc = 0.0
    for h, er in sec["below"]:
        eps[(yc_ > acc) & (yc_ < acc + h)] = er
        acc += h
    if above:
        eps[(yc_ > y_b) & (yc_ < y_t)] = above[0][1]        # trace is embedded in the first layer
        acc = y_t
        for h, er in above:
            eps[(yc_ > acc) & (yc_ < acc + h)] = er
            acc += h
    elif coat or base:
        m = (yc_ > y_b) & (yc_ < y_b + base)
        m |= (yc_ > y_b) & (yc_ < y_t + coat) & (np.abs(xc_ - x_c) < half_width(yc_) + coat)
        eps[m] = mk["er"]

    c = _capacitance(x, y, eps, fixed, value)
    c_air = _capacitance(x, y, np.ones_like(eps), fixed, value)
    if gap is None:                             # half of a symmetric single trace
        c, c_air = 2 * c, 2 * c_air
    return ETA0 / math.sqrt(c * c_air), c / c_air


# --------------------------------------------------------------------------- stackup and layer purposes
class Stack:
    """A stackup with (or without) layer purposes: the cross-section of every signal layer and the solver on it."""

    def __init__(self, st, roles=None):
        self.stackup = st
        self.cu = [i for i, r in enumerate(st.rows) if r[0] == "cu"]          # row index of L1 .. Ln
        n = len(self.cu)
        if roles is not None:
            roles = list(roles)
            if len(roles) != n:
                raise ImpedanceError("%d layer roles for the %d copper layers of stackup %s" % (len(roles), n, st.name))
            bad = [r for r in roles if r not in ROLES]
            if bad:
                raise ImpedanceError("unknown layer role(s) %s (one of %s)" % (bad, ", ".join(ROLES)))
        self.roles = roles
        p = st.impedance
        cm = p.get("copper_mil")
        self.copper = (cm["outer"] * MIL, cm["inner"] * MIL) if cm else None
        self.masks = {k: dict(base=v["mask_base_mil"] * MIL, coat=v["mask_coat_mil"] * MIL, er=v["mask_er"],
                              etch=v["etch_mil"] * MIL) for k, v in p.get("sites", {}).items()}
        self.default_mask = next(iter(self.masks), NO_MASK)
        self.masks[NO_MASK] = dict(base=0.0, coat=0.0, er=1.0, etch=self.masks.get(self.default_mask, {}).get("etch", 0.0))
        self._sections = {}

    @classmethod
    def load(cls, name, roles=None):
        """A stackup of data/stackups/ by name; without roles, the calculator's convention."""
        return cls(_stackup.load(name), roles)

    @classmethod
    def for_board(cls, board):
        """The stackup named in a board's board.toml ([board] stackup) with its [layers] roles. board: a Board, a
        board folder or a board.toml."""
        from Tools.KiCadDesignTools.core import config
        cfg = board if isinstance(board, config.Board) else config.load(board)
        return cls(_stackup.for_board(cfg), cfg.need("layers.roles"))

    # ------------------------------------------------------------------ layers
    @property
    def layers(self):
        return ["L%d" % (i + 1) for i in range(len(self.cu))]

    def _plane(self, i):
        return self.roles is not None and self.roles[i] in PLANE_ROLES

    def signal_layers(self):
        return [L for i, L in enumerate(self.layers) if not self._plane(i)]

    def _index(self, layer):
        if layer not in self.layers:
            raise ImpedanceError("no layer %s in stackup %s (%s .. %s)" % (layer, self.stackup.name, self.layers[0],
                                                                         self.layers[-1]))
        i = self.layers.index(layer)
        if self._plane(i):
            raise ImpedanceError("%s is a %s plane, not a signal layer (board.toml [layers] roles)" % (layer, self.roles[i]))
        return i

    def _fill_er(self, k, came_from):
        """Er filling the copper row k of a signal layer between a trace and its plane: the prepreg beside it (the
        dielectric on the trace's side when both or neither neighbour is a prepreg)."""
        rows = self.stackup.rows
        nb = {}
        if k > 0 and rows[k - 1][0] == "di":
            nb[k - 1] = (rows[k - 1][1], rows[k - 1][2][-1][2])
        if k + 1 < len(rows) and rows[k + 1][0] == "di":
            nb[k + 1] = (rows[k + 1][1], rows[k + 1][2][0][2])
        pre = [er for kind, er in nb.values() if kind == "prepreg"]
        if len(pre) == 1:
            return pre[0]
        return nb.get(came_from, next(iter(nb.values()), ("", 1.0)))[1]

    def _walk(self, i, d):
        """From layer i outwards (d = -1 up, +1 down) to the nearest plane: (plane layer or None at the board surface,
        [(thickness, Er), ...] from the trace outwards)."""
        rows, k, out = self.stackup.rows, self.cu[i] + d, []
        while 0 <= k < len(rows):
            r = rows[k]
            if r[0] == "di":
                out += [(s[0], s[2]) for s in (r[2] if d > 0 else r[2][::-1])]
            elif r[0] == "cu":
                j = self.cu.index(k)
                if self.roles is None or self._plane(j):
                    return self.layers[j], out
                out.append((r[2], self._fill_er(k, k - d)))
            else:                               # solder mask: the board surface
                return None, out
            k += d
        return None, out

    def section(self, layer):
        """The cross-section of a signal layer: dict(below, above, t, outer, refs) for the solver (see _mode_z);
        refs = ((plane above, height) or None, (plane below, height) or None), heights from the trace's copper."""
        if layer in self._sections:
            return self._sections[layer]
        i = self._index(layer)
        n = len(self.cu)
        up_ref, up = self._walk(i, -1)
        dn_ref, dn = self._walk(i, +1)
        refs = tuple((L, round(sum(h for h, _ in side), 6)) if L else None for L, side in ((up_ref, up), (dn_ref, dn)))
        outer = i in (0, n - 1)
        rows, ri = self.stackup.rows, self.cu[i]
        if outer:
            inward_ref, inward = (dn_ref, dn) if i == 0 else (up_ref, up)
            if inward_ref is None:
                raise ImpedanceError("outer layer %s has no plane on its inner side (board.toml [layers] roles)" % layer)
            below, above = inward, None
        else:
            missing = [w for w, L in (("above", up_ref), ("below", dn_ref)) if L is None]
            if missing:
                raise ImpedanceError("inner signal layer %s has no plane %s it (board.toml [layers] roles); an inner "
                                     "layer needs a plane on both sides" % (layer, " or ".join(missing)))
            core_up = rows[ri - 1][0] == "di" and rows[ri - 1][1] == "core"
            core_dn = rows[ri + 1][0] == "di" and rows[ri + 1][1] == "core"
            if core_up != core_dn:
                sit_up = core_up
            else:                               # both or neither: on the side of the nearer plane
                sit_up = refs[0][1] < refs[1][1]
            below, above = (up, dn) if sit_up else (dn, up)
        if self.copper:
            t = self.copper[0] if outer else self.copper[1]
        else:
            t = rows[ri][2]
        sec = dict(below=below, above=above, t=t, outer=outer, refs=refs)
        self._sections[layer] = sec
        return sec

    def references(self, layer):
        """((plane above, height mm) or None, (plane below, height mm) or None) of a signal layer."""
        return self.section(layer)["refs"]

    # ------------------------------------------------------------------ solver
    def _solve(self, layer, width, gap, mode, copper, mask, etch, res, box):
        sec = self.section(layer)
        mask = self.default_mask if mask is None else mask
        if mask not in self.masks:
            raise ImpedanceError("no mask set %r for stackup %s (%s)" % (mask, self.stackup.name, ", ".join(self.masks)))
        mk = self.masks[mask]
        t = sec["t"] if copper is None else copper
        if etch is None:
            etch = mk["etch"]
        if not sec["outer"]:                    # inner layer: no mask
            mk = self.masks[NO_MASK]
        return _mode_z(sec, mk, width, gap, mode, t, etch, res, box)

    def z0(self, layer, width, copper=None, mask=None, etch=None, res=RES, box=BOX):
        """Single-ended characteristic impedance in ohms. width = bottom width, mm."""
        return self._solve(layer, width, None, "even", copper, mask, etch, res, box)[0]

    def zdiff(self, layer, width, gap, copper=None, mask=None, etch=None, res=RES, box=BOX):
        """Differential impedance (2 * Zodd) in ohms. gap = edge to edge at the bottom, mm."""
        return 2 * self._solve(layer, width, gap, "odd", copper, mask, etch, res, box)[0]

    def pair(self, layer, width, gap, copper=None, mask=None, etch=None, res=RES, box=BOX):
        """Dict with zodd, zeven, zdiff, zcomm (ohms), eeff_odd, eeff_even and delay_odd, delay_even (ps/mm)."""
        zo, eo = self._solve(layer, width, gap, "odd", copper, mask, etch, res, box)
        ze, ee = self._solve(layer, width, gap, "even", copper, mask, etch, res, box)
        return dict(zodd=zo, zeven=ze, zdiff=2 * zo, zcomm=ze / 2, eeff_odd=eo, eeff_even=ee,
                    delay_odd=PS_PER_MM * math.sqrt(eo), delay_even=PS_PER_MM * math.sqrt(ee))

    def eeff(self, layer, width, copper=None, mask=None, etch=None, res=RES, box=BOX):
        """Effective permittivity of a single-ended trace."""
        return self._solve(layer, width, None, "even", copper, mask, etch, res, box)[1]

    def delay(self, layer, width, **kw):
        """Propagation delay of a single-ended trace, ps/mm (sqrt(eeff) / c)."""
        return PS_PER_MM * math.sqrt(self.eeff(layer, width, **kw))

    def width_for_z0(self, layer, target, **kw):
        """Bottom width (mm) giving the target single-ended impedance."""
        return _solve_width(lambda w: self.z0(layer, w, **kw), target)

    def width_for_zdiff(self, layer, target, gap, **kw):
        """Bottom width (mm) of each trace giving the target differential impedance at this gap."""
        return _solve_width(lambda w: self.zdiff(layer, w, gap, **kw), target)

    def table(self, target=None, width=None, **kw):
        """One dict per signal layer: layer, refs, width (given, or solved for the target Z0), z0, eeff, delay."""
        out = []
        for L in self.signal_layers():
            w = self.width_for_z0(L, target, **kw) if target is not None else width
            z, ee = self._solve(L, w, None, "even", kw.get("copper"), kw.get("mask"), kw.get("etch"),
                                kw.get("res", RES), kw.get("box", BOX))
            out.append(dict(layer=L, refs=self.references(L), width=w, z0=z, eeff=ee, delay=PS_PER_MM * math.sqrt(ee)))
        return out


# --------------------------------------------------------------------------- width solver and closed form
def _solve_width(f, target, lo=0.03, hi=2.0, xtol=1e-5):
    """Width where f(width) = target. f falls smoothly as width grows: secant in log(width)."""
    x0, x1 = math.log(0.12), math.log(0.18)
    f0, f1 = f(math.exp(x0)) - target, f(math.exp(x1)) - target
    for _ in range(30):
        if f1 == f0:
            break
        x2 = min(math.log(hi), max(math.log(lo), x1 - f1 * (x1 - x0) / (f1 - f0)))
        if abs(math.exp(x2) - math.exp(x1)) < xtol and abs(f1) < 0.01 * target:
            return math.exp(x2)
        if x2 == x1:                            # stuck on a limit
            break
        x0, f0, x1 = x1, f1, x2
        f1 = f(math.exp(x1)) - target
    raise ValueError("no width between %.2f and %.2f mm gives %.1f ohm (last try: %.4f mm -> %.1f ohm)"
                     % (lo, hi, target, math.exp(x1), f1 + target))



def hammerstad_jensen(w, h, er, t=0.0):
    """Closed-form microstrip Z0 (Hammerstad and Jensen 1980, with their thickness correction)."""
    def z01(u):
        f = 6 + (2 * math.pi - 6) * math.exp(-(30.666 / u) ** 0.7528)
        return ETA0 / (2 * math.pi) * math.log(f / u + math.sqrt(1 + 4 / u ** 2))

    def e_eff(u):
        a = 1 + math.log((u ** 4 + (u / 52) ** 2) / (u ** 4 + 0.432)) / 49 + math.log(1 + (u / 18.1) ** 3) / 18.7
        b = 0.564 * ((er - 0.9) / (er + 3)) ** 0.053
        return (er + 1) / 2 + (er - 1) / 2 * (1 + 10 / u) ** (-a * b)

    u = w / h
    u1 = ur = u
    if t > 0:
        tn = t / h
        du1 = tn / math.pi * math.log(1 + 4 * math.e / (tn / math.tanh(math.sqrt(6.517 * u)) ** 2))
        u1 = u + du1
        ur = u + du1 * (1 + 1 / math.cosh(math.sqrt(er - 1))) / 2
    ee = e_eff(ur) * (z01(u1) / z01(ur)) ** 2
    return z01(ur) / math.sqrt(e_eff(ur)), ee



# --------------------------------------------------------------------------- CLI
def _ref(r):
    return "%s %.4f" % r if r else "-"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Trace impedance and delay on a fab stackup (calculated, confirm on the "
                                             "fab calculator).")
    ap.add_argument("what", choices=["z0", "diff", "layers"],
                    help="z0 / diff: one layer; layers: a row per signal layer (planes, width, Z0, delay)")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--board", help="board folder or board.toml: its [board] stackup and [layers] roles")
    src.add_argument("--stackup", help="a stackup of data/stackups/ alone (references = neighbouring copper layers)")
    ap.add_argument("--layer", help="L1 .. Ln (z0, diff)")
    ap.add_argument("--width", type=float, help="bottom width, mm")
    ap.add_argument("--gap", type=float, help="edge-to-edge gap, mm (diff)")
    ap.add_argument("--target", type=float, help="solve for the width giving this impedance, ohm")
    ap.add_argument("--copper", type=float, help="copper thickness, mm (default from the stackup file)")
    ap.add_argument("--mask", help="fab parameter set of the stackup file (mask thicknesses and etch taper), or none")
    ap.add_argument("--tol", type=float, help="also print the impedance at width -/+ this percent")
    ap.add_argument("--res", type=float, default=RES, help="finest grid cell, mm")
    ap.add_argument("--box", type=float, default=BOX, help="distance to the side wall and air lid, mm")
    a = ap.parse_args(argv)
    if a.what == "diff" and a.gap is None:
        ap.error("diff needs --gap")
    if a.what != "layers" and not a.layer:
        ap.error("%s needs --layer" % a.what)
    if (a.width is None) == (a.target is None):
        ap.error("give exactly one of --width and --target")
    kw = dict(copper=a.copper, mask=a.mask, res=a.res, box=a.box)
    try:
        xs = Stack.for_board(a.board) if a.board else Stack.load(a.stackup)
        if a.board:
            print("stackup %s, layer purposes from %s: %s" % (xs.stackup.name, a.board, " / ".join(xs.roles)))
        else:
            print("stackup %s alone: every layer's references are its neighbouring copper layers" % xs.stackup.name)
        if a.what == "layers":
            print("layer  plane above    plane below    width mm  Z0 ohm   eeff   delay")
            for r in xs.table(target=a.target, width=a.width, **kw):
                print("%-6s %-14s %-14s %8.4f  %6.2f  %5.3f  %6.3f ps/mm"
                      % (r["layer"], _ref(r["refs"][0]), _ref(r["refs"][1]), r["width"], r["z0"], r["eeff"], r["delay"]))
            print("    calculated values; confirm widths on the fab's impedance calculator before use")
            return 0
        above, below = xs.references(a.layer)
        print("%s  plane above %s  plane below %s" % (a.layer, _ref(above), _ref(below)))
        f = (lambda w: xs.z0(a.layer, w, **kw)) if a.what == "z0" else (lambda w: xs.zdiff(a.layer, w, a.gap, **kw))
        w = a.width
        if a.target is not None:
            w = _solve_width(f, a.target)
        z = f(w)
        name = "Z0" if a.what == "z0" else "Zdiff"
        gap = "" if a.what == "z0" else "  gap %.4f mm" % a.gap
        print("%s  width %.4f mm%s  %s %.2f ohm" % (a.layer, w, gap, name, z))
        if a.what == "z0":
            ee = xs.eeff(a.layer, w, **kw)
            print("    eeff %.3f  delay %.3f ps/mm" % (ee, PS_PER_MM * math.sqrt(ee)))
        else:
            p = xs.pair(a.layer, w, a.gap, **kw)
            print("    Zodd %.2f  Zeven %.2f  Zcommon %.2f ohm  eeff odd %.3f even %.3f  delay odd %.3f even %.3f ps/mm"
                  % (p["zodd"], p["zeven"], p["zcomm"], p["eeff_odd"], p["eeff_even"], p["delay_odd"], p["delay_even"]))
        if a.tol:
            for sign in (-1, 1):
                ww = w * (1 + sign * a.tol / 100)
                print("    width %+.0f%% = %.4f mm  %s %.2f ohm" % (sign * a.tol, ww, name, f(ww)))
    except ValueError as e:                     # ImpedanceError, the stackup's and board.toml's errors, no width found
        print("error: %s" % e, file=sys.stderr)
        return 2
    print("    calculated value; confirm on the fab's impedance calculator before use")
    return 0


if __name__ == "__main__":
    sys.exit(main())

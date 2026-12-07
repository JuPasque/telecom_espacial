"""Projeto da órbita: SSO circular 550 km com passagem zenital sobre a FCTE
em 2026-12-25 13:00:00 UTC (10:00 BRT). Propagação dois corpos + J2 secular."""
import math, json, datetime as dt
import numpy as np

MU = 398600.4418; RE = 6378.137; J2 = 1.08262668e-3; F_WGS = 1 / 298.257223563
WE = 7.2921150e-5
H = 550.0
A = RE + H
LAT, LON, ALT = -15.9893, -48.0443, 1.10   # FCTE (UnB Gama), km
T0 = dt.datetime(2026, 12, 25, 13, 0, 0)


def jd(t):
    return 2440587.5 + (t - dt.datetime(1970, 1, 1)).total_seconds() / 86400


def gmst(t):
    d = jd(t) - 2451545.0
    T = d / 36525
    g = 280.46061837 + 360.98564736629 * d + 0.000387933 * T * T - T ** 3 / 38710000
    return math.radians(g % 360)


def ecef_est(lat, lon, alt):
    la, lo = math.radians(lat), math.radians(lon)
    e2 = F_WGS * (2 - F_WGS)
    N = RE / math.sqrt(1 - e2 * math.sin(la) ** 2)
    return np.array([(N + alt) * math.cos(la) * math.cos(lo), (N + alt) * math.cos(la) * math.sin(lo),
                     (N * (1 - e2) + alt) * math.sin(la)])


def enu(lat, lon):
    la, lo = math.radians(lat), math.radians(lon)
    E = np.array([-math.sin(lo), math.cos(lo), 0])
    Nn = np.array([-math.sin(la) * math.cos(lo), -math.sin(la) * math.sin(lo), math.cos(la)])
    U = np.array([math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la)])
    return E, Nn, U


n0 = math.sqrt(MU / A ** 3)
# inclinação heliossíncrona: dΩ/dt = 360°/ano tropical
omega_ss = 2 * math.pi / (365.2421897 * 86400)
cosi = -omega_ss / (1.5 * n0 * J2 * (RE / A) ** 2)
INC = math.degrees(math.acos(cosi))
dRAAN = -1.5 * n0 * J2 * (RE / A) ** 2 * cosi
du = n0 * (1 + 0.75 * J2 * (RE / A) ** 2 * (3 * cosi ** 2 - 1)) + 1.5 * n0 * J2 * (RE / A) ** 2 * (2 - 2.5 * math.sin(math.radians(INC)) ** 2) * 0  # ver abaixo
# taxa do argumento de latitude (M + w) para órbita circular
dM = n0 * (1 + 0.75 * J2 * (RE / A) ** 2 * (3 * cosi ** 2 - 1))
dw = 0.75 * n0 * J2 * (RE / A) ** 2 * (5 * cosi ** 2 - 1)
du = dM + dw


def eci(raan, u, inc=None):
    i = math.radians(INC if inc is None else inc)
    return A * np.array([math.cos(raan) * math.cos(u) - math.sin(raan) * math.sin(u) * math.cos(i),
                         math.sin(raan) * math.cos(u) + math.cos(raan) * math.sin(u) * math.cos(i),
                         math.sin(u) * math.sin(i)])


def rot3(x, th):
    c, s = math.cos(th), math.sin(th)
    return np.array([c * x[0] + s * x[1], -s * x[0] + c * x[1], x[2]])


def estado(raan0, u0, t):
    s = (t - T0).total_seconds()
    raan, u = raan0 + dRAAN * s, u0 + du * s
    r = eci(raan, u)
    return rot3(r, gmst(t))  # ECEF


R_EST = ecef_est(LAT, LON, ALT)
E_, N_, U_ = enu(LAT, LON)


def azel(rs):
    rho = rs - R_EST
    d = np.linalg.norm(rho)
    e, n, u = rho @ E_, rho @ N_, rho @ U_
    return math.degrees(math.atan2(e, n)) % 360, math.degrees(math.asin(u / d)), d


# ---- posição alvo: zênite geodésico da estação, no raio A
# encontra ponto na esfera de raio A ao longo da normal geodésica
lam = 0
for _ in range(50):
    p = R_EST + lam * U_
    lam += A - np.linalg.norm(p)
alvo_ecef = R_EST + lam * U_
alvo_eci = rot3(alvo_ecef, -gmst(T0))
x, y, z = alvo_eci / A
i = math.radians(INC)
u0 = math.pi - math.asin(z / math.sin(i))      # passagem descendente (u entre 90 e 270)
raan0 = math.atan2(y, x) - math.atan2(math.cos(i) * math.sin(u0), math.cos(u0))
raan0 %= 2 * math.pi
print("Inclinação SSO = %.4f°" % INC)
print("RAAN (TOD) = %.4f°, u0 = %.4f°" % (math.degrees(raan0), math.degrees(u0)))
print("Período = %.3f min" % (2 * math.pi / n0 / 60))
az, el, d = azel(estado(raan0, u0, T0))
print("No instante T0: az=%.2f el=%.3f d=%.2f" % (az, el, d))

# ---- velocidade (TOD) no T0 e conversão para J2000 (precessão IAU-1976)
def precessao(t):
    T = (jd(t) - 2451545.0) / 36525
    asec = math.radians(1 / 3600)
    zeta = (2306.2181 * T + 0.30188 * T ** 2 + 0.017998 * T ** 3) * asec
    zz = (2306.2181 * T + 1.09468 * T ** 2 + 0.018203 * T ** 3) * asec
    th = (2004.3109 * T - 0.42665 * T ** 2 - 0.041833 * T ** 3) * asec
    cz, sz, cZ, sZ, ct, st = math.cos(zeta), math.sin(zeta), math.cos(zz), math.sin(zz), math.cos(th), math.sin(th)
    return np.array([[cZ * ct * cz - sZ * sz, -cZ * ct * sz - sZ * cz, -cZ * st],
                     [sZ * ct * cz + cZ * sz, -sZ * ct * sz + cZ * cz, -sZ * st],
                     [st * cz, -st * sz, ct]])   # J2000 -> mean of date

P = precessao(T0)
r_tod = eci(raan0, u0)
v_dir = (eci(raan0, u0 + 1e-6) - eci(raan0, u0 - 1e-6))
v_tod = v_dir / np.linalg.norm(v_dir) * math.sqrt(MU / A)
r_j = P.T @ r_tod; v_j = P.T @ v_tod
hvec = np.cross(r_j, v_j)
inc_j = math.degrees(math.acos(hvec[2] / np.linalg.norm(hvec)))
nvec = np.cross([0, 0, 1], hvec)
raan_j = math.degrees(math.atan2(nvec[1], nvec[0])) % 360
uj = math.degrees(math.acos(np.dot(nvec, r_j) / np.linalg.norm(nvec) / A))
if r_j[2] < 0:
    uj = 360 - uj
print("J2000/ICRF: i=%.4f RAAN=%.4f u=%.4f" % (inc_j, raan_j, uj))

# ---- LTDN (hora solar local do nodo descendente) aproximada
d = jd(T0) - 2451545.0
L = math.radians((280.460 + 0.9856474 * d) % 360); g = math.radians((357.528 + 0.9856003 * d) % 360)
lam_s = L + math.radians(1.915) * math.sin(g) + math.radians(0.020) * math.sin(2 * g)
eps = math.radians(23.439 - 4e-7 * d)
ra_sun = math.atan2(math.cos(eps) * math.sin(lam_s), math.cos(lam_s))
ltan = (12 + math.degrees(raan0 - ra_sun) / 15) % 24
print("LTAN = %.2f h  -> LTDN = %.2f h" % (ltan, (ltan + 12) % 24))

# ---- varredura do dia: passagens
t = dt.datetime(2026, 12, 25, 0, 0, 0)
passes, cur = [], None
step = dt.timedelta(seconds=1)
amostras = []
while t < dt.datetime(2026, 12, 26):
    az, el, dd = azel(estado(raan0, u0, t))
    if el > 0:
        if cur is None:
            cur = dict(aos=t, maxel=el, tmax=t, pts=[])
        if el > cur["maxel"]:
            cur["maxel"], cur["tmax"] = el, t
        cur["pts"].append((t, az, el, dd))
    elif cur is not None:
        cur["los"] = t
        passes.append(cur); cur = None
    t += step
for p in passes:
    p10 = [q for q in p["pts"] if q[2] >= 10]
    s = "AOS %s LOS %s dur %.1f min  elmax %.2f @ %s" % (p["aos"].strftime("%H:%M:%S"), p["los"].strftime("%H:%M:%S"),
                                                         (p["los"] - p["aos"]).total_seconds() / 60, p["maxel"], p["tmax"].strftime("%H:%M:%S"))
    if p10:
        s += " | >=10°: %s–%s (%.1f min)" % (p10[0][0].strftime("%H:%M:%S"), p10[-1][0].strftime("%H:%M:%S"),
                                            ((p10[-1][0] - p10[0][0]).total_seconds() + 1) / 60)
    print(s)

# passagem principal: série temporal
pp = [p for p in passes if p["aos"] <= T0 <= p["los"]][0]
serie = []
for k, (tt, az, el, dd) in enumerate(pp["pts"]):
    if k + 1 < len(pp["pts"]):
        rr = pp["pts"][k + 1][3] - dd
    else:
        rr = dd - pp["pts"][k - 1][3]
    serie.append(dict(t=tt.isoformat(), az=az, el=el, d=dd, rdot=rr))
p10 = [q for q in pp["pts"] if q[2] >= 10]
json.dump(dict(inc=INC, raan_tod=math.degrees(raan0), u0_tod=math.degrees(u0), inc_j2000=inc_j, raan_j2000=raan_j,
               u_j2000=uj, a=A, h=H, periodo_min=2 * math.pi / n0 / 60, ltan=ltan,
               aos=pp["aos"].isoformat(), los=pp["los"].isoformat(), tmax=pp["tmax"].isoformat(), maxel=pp["maxel"],
               aos10=p10[0][0].isoformat(), los10=p10[-1][0].isoformat(),
               passes=[dict(aos=p["aos"].isoformat(), los=p["los"].isoformat(), maxel=p["maxel"], tmax=p["tmax"].isoformat())
                       for p in passes],
               serie=serie), open("orbita.json", "w"), indent=1)
print("rdot max (km/s): %.3f" % max(abs(s["rdot"]) for s in serie))
print("d em el=10: ", [round(s["d"], 1) for s in serie if abs(s["el"] - 10) < 0.05][:2])

"""
linkbudget.py — Núcleo de cálculo de enlaces Terra–espaço
FGA0300 — Telecomunicações Espaciais (UnB/FGA) — Módulo 3

Reconstrução da ferramenta do Apêndice E da apostila (mesmos nomes de função),
implementando as equações do texto:
  geometria (16)-(18), antenas (11)-(12), Friis/FSPL (13)-(15), gases (19)-(20),
  ITU-R P.838-3 (21)-(23), ITU-R P.618-14 §2.2.1.1 (10 passos), ruído (29)-(38),
  temperatura de céu (42), G/T (43), desempenho (44)-(45), combinação (53),
  S.465 (54), SFD (55), MODCODs DVB-S2 (Tab. 7).

Depende apenas de numpy.
"""
import math
import numpy as np

# ----------------------------------------------------------------------------
# Constantes (Apêndice A)
# ----------------------------------------------------------------------------
C0 = 299_792_458.0          # m/s
K_BOLTZ = 1.380649e-23      # J/K
H_PLANCK = 6.62607015e-34   # J s
K_DB = 10 * math.log10(K_BOLTZ)   # -228,6 dBW/(K Hz)
T0 = 290.0                  # K
RE = 6378.0                 # km
H_GEO = 35786.0             # km
MU = 3.986e5                # km^3/s^2
TMR = 275.0                 # K
ETA_PADRAO = 0.65


# ----------------------------------------------------------------------------
# Conversões
# ----------------------------------------------------------------------------
def db(x):
    return 10.0 * np.log10(x)


def undb(x_db):
    return 10.0 ** (np.asarray(x_db, dtype=float) / 10.0)


def soma_potencias_db(lista_db):
    """Soma de potências: volta ao linear, soma e retorna em dB."""
    return float(db(np.sum(undb(lista_db))))


def lambda_m(f_ghz):
    return C0 / (f_ghz * 1e9)


# ----------------------------------------------------------------------------
# Geometria (Eqs. 16-18)
# ----------------------------------------------------------------------------
def slant_range(h_km, el_deg):
    e = np.radians(el_deg)
    return np.sqrt((RE + h_km) ** 2 - (RE * np.cos(e)) ** 2) - RE * np.sin(e)


def angulo_geocentrico_geo(lat_deg, dlon_deg):
    return np.degrees(np.arccos(np.cos(np.radians(lat_deg)) * np.cos(np.radians(dlon_deg))))


def elevacao_de_gamma(gamma_deg, h_km=H_GEO):
    g = np.radians(gamma_deg)
    return np.degrees(np.arctan2(np.cos(g) - RE / (RE + h_km), np.sin(g)))


def elevacao_geo(lat_deg, dlon_deg):
    return elevacao_de_gamma(angulo_geocentrico_geo(lat_deg, dlon_deg), H_GEO)


def gamma_de_elevacao(h_km, el_deg):
    """Ângulo geocêntrico estação–subsatélite a partir da elevação."""
    e = np.radians(el_deg)
    return np.degrees(np.arccos(RE / (RE + h_km) * np.cos(e)) - e)


def gamma_max(h_km, el_min_deg):
    return gamma_de_elevacao(h_km, el_min_deg)


# ----------------------------------------------------------------------------
# Antenas e espaço livre (Eqs. 7, 11-15)
# ----------------------------------------------------------------------------
def ganho_parabolica_lin(d_m, f_ghz, eta=ETA_PADRAO):
    return eta * (np.pi * d_m / lambda_m(f_ghz)) ** 2


def ganho_parabolica_db(d_m, f_ghz, eta=ETA_PADRAO):
    return db(ganho_parabolica_lin(d_m, f_ghz, eta))


def hpbw_deg(d_m, f_ghz):
    return 70.0 * lambda_m(f_ghz) / d_m


def area_efetiva(g_db, f_ghz):
    return undb(g_db) * lambda_m(f_ghz) ** 2 / (4 * np.pi)


def perda_apontamento_db(erro_deg, hpbw):
    return 12.0 * (erro_deg / hpbw) ** 2


def perda_polarizacao_db(psi_deg):
    return -20.0 * np.log10(abs(np.cos(np.radians(psi_deg))))


def fraunhofer_m(d_m, f_ghz):
    return 2 * d_m ** 2 / lambda_m(f_ghz)


def fspl_db(f_ghz, d_km):
    return 92.45 + 20 * np.log10(f_ghz) + 20 * np.log10(d_km)


def fspl_lin(f_ghz, d_km):
    return (4 * np.pi * d_km * 1e3 / lambda_m(f_ghz)) ** 2


def pfd_dbw_m2(eirp_dbw, d_km):
    return eirp_dbw - db(4 * np.pi * (d_km * 1e3) ** 2)


# ----------------------------------------------------------------------------
# Gases (Eqs. 19-20) — curva de referência da Tab. 2 (P.676, 7,5 g/m3)
# ----------------------------------------------------------------------------
_GAS_F = np.array([4, 6, 12, 14, 20, 22.235, 30, 44], dtype=float)
_GAS_GO = np.array([0.0069, 0.0071, 0.0080, 0.0085, 0.0110, 0.0120, 0.0175, 0.0652])
_GAS_GW = np.array([0.0003, 0.0006, 0.0045, 0.0113, 0.1040, 0.1750, 0.0820, 0.1248])
HO_KM = 6.0
HW_KM = 2.1


def gas_fora_da_faixa(f_ghz):
    return f_ghz < _GAS_F[0] or f_ghz > _GAS_F[-1]


def gamma_o2(f_ghz):
    return float(np.interp(f_ghz, _GAS_F, _GAS_GO))


def gamma_h2o(f_ghz, rho=7.5):
    return float(np.interp(f_ghz, _GAS_F, _GAS_GW)) * rho / 7.5


def atenuacao_gasosa_zenital(f_ghz, rho=7.5, ho=HO_KM, hw=HW_KM):
    return gamma_o2(f_ghz) * ho + gamma_h2o(f_ghz, rho) * hw


def atenuacao_gasosa_slant(f_ghz, el_deg, rho=7.5, ho=HO_KM, hw=HW_KM):
    return atenuacao_gasosa_zenital(f_ghz, rho, ho, hw) / np.sin(np.radians(el_deg))


# ----------------------------------------------------------------------------
# ITU-R P.838-3 (Eqs. 21-23)
# ----------------------------------------------------------------------------
P838 = {
    "kH": dict(a=[-5.33980, -0.35351, -0.23789, -0.94158],
               b=[-0.10008, 1.26970, 0.86036, 0.64552],
               c=[1.13098, 0.45400, 0.15354, 0.16817], m=-0.18961, c0=0.71147),
    "kV": dict(a=[-3.80595, -3.44965, -0.39902, 0.50167],
               b=[0.56934, -0.22911, 0.73042, 1.07319],
               c=[0.81061, 0.51059, 0.11899, 0.27195], m=-0.16398, c0=0.63297),
    "aH": dict(a=[-0.14318, 0.29591, 0.32177, -5.37610, 16.1721],
               b=[1.82442, 0.77564, 0.63773, -0.96230, -3.29980],
               c=[-0.55187, 0.19822, 0.13164, 1.47828, 3.43990], m=0.67849, c0=-1.95537),
    "aV": dict(a=[-0.07771, 0.56727, -0.20238, -48.2991, 48.5833],
               b=[2.33840, 0.95545, 1.14520, 0.791669, 0.791459],
               c=[-0.76284, 0.54039, 0.26809, 0.116226, 0.116479], m=-0.053739, c0=0.83433),
}


def _p838_fit(nome, f_ghz):
    p = P838[nome]
    x = math.log10(f_ghz)
    s = sum(a * math.exp(-((x - b) / c) ** 2) for a, b, c in zip(p["a"], p["b"], p["c"]))
    return s + p["m"] * x + p["c0"]


def p838_coef_hv(f_ghz):
    kH = 10 ** _p838_fit("kH", f_ghz)
    kV = 10 ** _p838_fit("kV", f_ghz)
    aH = _p838_fit("aH", f_ghz)
    aV = _p838_fit("aV", f_ghz)
    return kH, aH, kV, aV


def p838_coef(f_ghz, el_deg, tau_deg=45.0):
    kH, aH, kV, aV = p838_coef_hv(f_ghz)
    c2 = math.cos(math.radians(el_deg)) ** 2 * math.cos(math.radians(2 * tau_deg))
    k = (kH + kV + (kH - kV) * c2) / 2
    a = (kH * aH + kV * aV + (kH * aH - kV * aV) * c2) / (2 * k)
    return k, a


def gamma_chuva(f_ghz, R, el_deg, tau_deg=45.0):
    k, a = p838_coef(f_ghz, el_deg, tau_deg)
    return k * R ** a


# ----------------------------------------------------------------------------
# ITU-R P.618-14 §2.2.1.1 — 10 passos
# ----------------------------------------------------------------------------
def p618_beta(p, lat_deg, el_deg):
    if p >= 1.0 or abs(lat_deg) >= 36.0:
        return 0.0
    if el_deg >= 25.0:
        return -0.005 * (abs(lat_deg) - 36.0)
    return -0.005 * (abs(lat_deg) - 36.0) + 1.8 - 4.25 * math.sin(math.radians(el_deg))


def p618_escala_p(A001, p, lat_deg, el_deg):
    """Passo 10: A_p a partir de A_0,01."""
    if A001 <= 0:
        return 0.0, 0.0, 0.0
    beta = p618_beta(p, lat_deg, el_deg)
    expo = -(0.655 + 0.033 * math.log(p) - 0.045 * math.log(A001)
             - beta * (1 - p) * math.sin(math.radians(el_deg)))
    return A001 * (p / 0.01) ** expo, beta, expo


def atenuacao_chuva_p618(f_ghz, el_deg, lat_deg, hs_km, hR_km, R001, p=0.01,
                         tau_deg=45.0, detalhe=False):
    """Atenuação por chuva excedida em p% do ano (P.618-14 §2.2.1.1)."""
    d = dict(f=f_ghz, el=el_deg, lat=lat_deg, hs=hs_km, hR=hR_km, R001=R001, p=p, tau=tau_deg)
    e = math.radians(el_deg)
    if hR_km <= hs_km or R001 <= 0:
        d.update(sem_chuva=True, A001=0.0, Ap=0.0)
        return d if detalhe else 0.0
    d["sem_chuva"] = False
    # Passo 2
    LS = (hR_km - hs_km) / math.sin(e)
    # Passo 3
    LG = LS * math.cos(e)
    # Passo 5
    k, a = p838_coef(f_ghz, el_deg, tau_deg)
    gR = k * R001 ** a
    # Passo 6
    r001 = 1.0 / (1 + 0.78 * math.sqrt(LG * gR / f_ghz) - 0.38 * (1 - math.exp(-2 * LG)))
    # Passo 7
    zeta = math.degrees(math.atan2(hR_km - hs_km, LG * r001))
    if zeta > el_deg:
        LR = LG * r001 / math.cos(e)
    else:
        LR = (hR_km - hs_km) / math.sin(e)
    chi = 36.0 - abs(lat_deg) if abs(lat_deg) < 36.0 else 0.0
    nu = 1.0 / (1 + math.sqrt(math.sin(e)) *
                (31 * (1 - math.exp(-el_deg / (1 + chi))) * math.sqrt(LR * gR) / f_ghz ** 2 - 0.45))
    # Passo 8
    LE = LR * nu
    # Passo 9
    A001 = gR * LE
    # Passo 10
    Ap, beta, expo = p618_escala_p(A001, p, lat_deg, el_deg)
    d.update(LS=LS, LG=LG, k=k, alpha=a, gammaR=gR, r001=r001, zeta=zeta, LR=LR,
             chi=chi, nu001=nu, LE=LE, A001=A001, beta=beta, expo=expo, Ap=Ap)
    return d if detalhe else Ap


def p_para_atenuacao(A_alvo, A001, lat_deg, el_deg, pmin=0.001, pmax=5.0):
    """Inverte o passo 10: porcentagem do ano em que A_alvo é excedida."""
    f = lambda p: p618_escala_p(A001, p, lat_deg, el_deg)[0] - A_alvo
    if f(pmin) < 0:
        return pmin
    if f(pmax) > 0:
        return pmax
    lo, hi = math.log(pmin), math.log(pmax)
    for _ in range(100):
        mid = 0.5 * (lo + hi)
        if f(math.exp(mid)) > 0:
            lo = mid
        else:
            hi = mid
    return math.exp(0.5 * (lo + hi))


def atenuacao_total_p618(AG, AR, AC, AS):
    """P.618 eq. (65): A_T = A_G + sqrt((A_R + A_C)^2 + A_S^2)."""
    return AG + math.sqrt((AR + AC) ** 2 + AS ** 2)


def ganho_diversidade_p618(A_db, d_km, f_ghz, el_deg, psi_deg=90.0):
    """Ganho de diversidade de sítio (P.618 §2.2.4.2)."""
    a = 0.78 * A_db - 1.94 * (1 - math.exp(-0.11 * A_db))
    b = 0.59 * (1 - math.exp(-0.1 * A_db))
    Gd = a * (1 - math.exp(-b * d_km))
    Gf = math.exp(-0.025 * f_ghz)
    Gth = 1 + 0.006 * el_deg
    Gpsi = 1 + 0.002 * psi_deg
    return dict(a=a, b=b, Gd=Gd, Gf=Gf, Gth=Gth, Gpsi=Gpsi, G=Gd * Gf * Gth * Gpsi)


# ----------------------------------------------------------------------------
# Ionosfera (Eqs. 24-25)
# ----------------------------------------------------------------------------
def rotacao_faraday_rad(f_hz, tec, bav=5e-5):
    return 2.36e4 * bav * tec / f_hz ** 2


def atraso_ionosferico_s(f_hz, tec):
    return 40.3 * tec / (C0 * f_hz ** 2)


# ----------------------------------------------------------------------------
# Ruído (Eqs. 26-38, 42-43)
# ----------------------------------------------------------------------------
def t_from_nf(nf_db, t_ref=T0):
    return (10 ** (nf_db / 10) - 1) * t_ref


def nf_from_t(te, t_ref=T0):
    return 10 * math.log10(1 + te / t_ref)


def f_generalizado(te, ts):
    return 1 + te / ts


def t_atenuador(L_db, tf=T0):
    return (10 ** (L_db / 10) - 1) * tf


def t_cascata(estagios):
    """estagios: lista de (Te [K], G [dB]). Retorna Te total e contribuições."""
    te, g_acum, contrib = 0.0, 1.0, []
    for t, g_db in estagios:
        c = t / g_acum
        contrib.append(c)
        te += c
        g_acum *= 10 ** (g_db / 10)
    return te, contrib


def t_sistema(TA, L_guia_db, Tf, T_lna, G_lna_db, T_pos):
    """Eq. (38)."""
    L = 10 ** (L_guia_db / 10)
    return TA + (L - 1) * Tf + L * (T_lna + T_pos / 10 ** (G_lna_db / 10))


def g_over_t(g_db, tsys):
    return g_db - 10 * math.log10(tsys)


def tmr_de_ts(ts_kelvin):
    return 37.34 + 0.81 * ts_kelvin


def t_ceu(A_db, tmr=TMR):
    """Eq. (42) — P.618-14 eq. (69)."""
    x = 10 ** (-A_db / 10)
    return tmr * (1 - x) + 2.7 * x


def ruido_dbw(T, B_hz):
    return K_DB + 10 * math.log10(T) + 10 * math.log10(B_hz)


def planck_fator(f_hz, T):
    """Razão <E>/kT = x/(e^x - 1), x = hf/kT."""
    x = H_PLANCK * f_hz / (K_BOLTZ * T)
    return x, x / math.expm1(x)


# ----------------------------------------------------------------------------
# Desempenho (Eqs. 44-45, 51-53)
# ----------------------------------------------------------------------------
def cn0_db(eirp_dbw, perdas_db, gt_dbk):
    return eirp_dbw - perdas_db + gt_dbk - K_DB


def cn_db(cn0, b_hz):
    return cn0 - 10 * math.log10(b_hz)


def ebn0_db(cn0, rb):
    return cn0 - 10 * math.log10(rb)


def combina_cn(lista_db):
    inv = sum(10 ** (-x / 10) for x in lista_db)
    return -10 * math.log10(inv)


def ganho_s465_dbi(theta_deg):
    return 29 - 25 * math.log10(theta_deg)


def eirp_up_sat(sfd, d_km, latm_db, ibo_db):
    return sfd + db(4 * math.pi * (d_km * 1e3) ** 2) + latm_db - ibo_db


def degradacao_ruido_fase_db(cn_db_, sigma_deg):
    s = math.radians(sigma_deg)
    return 10 * math.log10(1 + 10 ** (cn_db_ / 10) * s ** 2)


# ----------------------------------------------------------------------------
# Modulação (Eqs. 46-52)
# ----------------------------------------------------------------------------
def qfunc(x):
    return 0.5 * math.erfc(x / math.sqrt(2))


def ber(modulacao, ebn0_db_):
    g = 10 ** (ebn0_db_ / 10)
    mod = modulacao.upper()
    if mod in ("BPSK", "QPSK"):
        return qfunc(math.sqrt(2 * g))
    if mod.endswith("PSK"):
        M = int(mod[:-3])
        m = math.log2(M)
        return (2 / m) * qfunc(math.sqrt(2 * m * g) * math.sin(math.pi / M))
    if mod.endswith("QAM"):
        M = int(mod[:-3])
        m = math.log2(M)
        return (4 / m) * (1 - 1 / math.sqrt(M)) * qfunc(math.sqrt(3 * m * g / (M - 1)))
    raise ValueError(modulacao)


def ebn0_para_ber(modulacao, pb_alvo, lo=-5.0, hi=40.0):
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if ber(modulacao, mid) > pb_alvo:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def bits_por_simbolo(modulacao):
    mod = modulacao.upper()
    if mod == "BPSK":
        return 1
    if mod == "QPSK":
        return 2
    return int(round(math.log2(int(mod.rstrip("PSKQAM")))))


# Tabela 7 — DVB-S2 (EN 302 307): (nome, Es/N0 [dB], eficiência [bit/s/Hz])
MODCODS = [
    ("QPSK 1/4", -2.35, 0.490), ("QPSK 1/3", -1.24, 0.656), ("QPSK 2/5", -0.30, 0.789),
    ("QPSK 1/2", 1.00, 0.989), ("QPSK 3/5", 2.23, 1.188), ("QPSK 2/3", 3.10, 1.322),
    ("QPSK 3/4", 4.03, 1.487), ("QPSK 4/5", 4.68, 1.587), ("QPSK 5/6", 5.18, 1.655),
    ("QPSK 8/9", 6.20, 1.767), ("QPSK 9/10", 6.42, 1.789),
    ("8PSK 3/5", 5.50, 1.780), ("8PSK 2/3", 6.62, 1.981), ("8PSK 3/4", 7.91, 2.228),
    ("8PSK 5/6", 9.35, 2.479), ("8PSK 8/9", 10.69, 2.646),
    ("16APSK 2/3", 8.97, 2.637), ("16APSK 3/4", 10.21, 2.967), ("16APSK 4/5", 11.03, 3.166),
    ("16APSK 5/6", 11.61, 3.300),
    ("32APSK 3/4", 12.73, 3.703), ("32APSK 4/5", 13.64, 3.951), ("32APSK 5/6", 14.28, 4.120),
    ("32APSK 9/10", 16.05, 4.453),
]


def modcod_por_nome(nome):
    for m in MODCODS:
        if m[0] == nome:
            return m
    raise KeyError(nome)


def escolhe_modcod(esn0, margem_db=1.0):
    """MODCOD de maior eficiência com limiar <= Es/N0 - margem. None se nenhum."""
    viaveis = [m for m in MODCODS if m[1] <= esn0 - margem_db]
    return max(viaveis, key=lambda m: m[2]) if viaveis else None

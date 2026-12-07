"""
calculos.py — Calculadoras do link budget com memória de cálculo.

Cada calculadora recebe um dicionário de entradas já convertidas e devolve um
objeto Relatorio contendo: dados de entrada, seções com passos (equação
simbólica, equação com números substituídos e resultado), tabelas, figuras,
avisos e um resumo. O mesmo Relatorio alimenta a interface e o PDF.
"""
import io
import math
import datetime as _dt

import numpy as np
import matplotlib
matplotlib.use("Agg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib import mathtext
from matplotlib.font_manager import FontProperties

import linkbudget as lb

# Paleta (categórica fixa) e tinta de texto
COR = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#6250d6"]
TXT, TXT2, GRADE = "#0b0b0b", "#52514e", "#e4e3df"


# ============================================================================
# Formatação de números
# ============================================================================
def _base(x, nd):
    if isinstance(x, (int, float)) and abs(x) < 1e-12:
        x = 0.0
    if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))):
        return None
    ax = abs(x)
    if ax != 0 and (ax >= 1e6 or ax < 10 ** (-max(nd, 3))):
        e = int(math.floor(math.log10(ax)))
        m = x / 10 ** e
        return ("sci", f"{m:.{max(nd, 2)}f}", e)
    return ("fix", f"{x:.{nd}f}", None)


def fm(x, nd=2):
    """Número para mathtext (vírgula decimal)."""
    b = _base(x, nd)
    if b is None:
        return r"\infty"
    if b[0] == "sci":
        return b[1].replace(".", "{,}") + r"\times10^{" + str(b[2]) + "}"
    s = b[1]
    ip, _, dp = s.partition(".")
    neg = ip.startswith("-")
    ip = ip.lstrip("-")
    if len(ip) > 4:
        ip = ip[:-3] + r"\," + ip[-3:]
    s = ("-" if neg else "") + ip + ("{,}" + dp if dp else "")
    return s


def ft(x, nd=2):
    """Número para texto (vírgula decimal)."""
    b = _base(x, nd)
    if b is None:
        return "∞"
    if b[0] == "sci":
        return b[1].replace(".", ",") + f"×10^{b[2]}"
    return b[1].replace(".", ",")


def _mtxt(t):
    """Texto simples dentro de mathtext."""
    return r"\mathrm{" + str(t).replace(" ", r"}\ \mathrm{") + "}"


def fp(x, nd=2):
    """Número entre parênteses se negativo (para substituição em equações)."""
    s = fm(x, nd)
    return f"({s})" if x < 0 else s


# ============================================================================
# Relatório
# ============================================================================
class Relatorio:
    def __init__(self, titulo, descricao=""):
        self.titulo = titulo
        self.descricao = descricao
        self.entradas = []
        self.secoes = []
        self.resumo = []
        self.avisos = []
        self.data = _dt.datetime.now()

    # -- construção
    def entrada(self, nome, valor, unidade=""):
        if isinstance(valor, float):
            valor = ft(valor, 4).rstrip("0").rstrip(",") if "×" not in ft(valor, 4) else ft(valor, 4)
        elif isinstance(valor, (list, tuple)):
            valor = "; ".join(ft(v, 4).rstrip("0").rstrip(",") for v in valor)
        self.entradas.append((nome, str(valor), unidade))

    def sec(self, titulo):
        self.secoes.append({"titulo": titulo, "itens": []})

    def _add(self, item):
        if not self.secoes:
            self.sec("Cálculo")
        self.secoes[-1]["itens"].append(item)

    def passo(self, titulo, simb=None, num=None, res=None, ref=""):
        self._add(("passo", dict(titulo=titulo, simb=simb, num=num, res=res, ref=ref)))

    def texto(self, t):
        self._add(("texto", t))

    def tabela(self, titulo, cab, linhas):
        self._add(("tabela", dict(titulo=titulo, cab=cab, linhas=linhas)))

    def figura(self, fig, legenda=""):
        buf = io.BytesIO()
        FigureCanvasAgg(fig)
        fig.savefig(buf, format="png", dpi=160, facecolor="white")
        self._add(("figura", dict(png=buf.getvalue(), legenda=legenda)))

    def res(self, nome, valor, unidade="", nd=2):
        v = ft(valor, nd) if isinstance(valor, (int, float)) else str(valor)
        self.resumo.append((nome, v, unidade))

    def aviso(self, t):
        self.avisos.append(t)


# ============================================================================
# Renderização de equações (mathtext)
# ============================================================================
_CACHE = {}


def render_eq(latex, tamanho=13, dpi=110):
    chave = (latex, tamanho, dpi)
    if chave in _CACHE:
        return _CACHE[chave]
    buf = io.BytesIO()
    try:
        mathtext.math_to_image("$" + latex.replace(r"\frac", r"\dfrac") + "$", buf,
                               prop=FontProperties(size=tamanho, math_fontfamily="cm"),
                               dpi=dpi, format="png", color=TXT)
        png = buf.getvalue()
    except Exception:
        png = None
    _CACHE[chave] = png
    return png


# ============================================================================
# Utilidades de gráfico
# ============================================================================
def nova_fig(w=6.4, h=3.6):
    fig = Figure(figsize=(w, h))
    ax = fig.add_subplot(111)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(TXT2)
    ax.tick_params(colors=TXT2, labelsize=9)
    ax.grid(True, color=GRADE, lw=0.8)
    ax.set_axisbelow(True)
    return fig, ax


def _fin(fig, ax, titulo, xl, yl):
    ax.set_title(titulo, fontsize=11, color=TXT, loc="left")
    ax.set_xlabel(xl, fontsize=9, color=TXT2)
    ax.set_ylabel(yl, fontsize=9, color=TXT2)
    fig.tight_layout()


# ============================================================================
# Blocos reutilizáveis de passos
# ============================================================================
def bloco_lambda(r, f_ghz, sub=""):
    lam = lb.lambda_m(f_ghz)
    r.passo("Comprimento de onda" + sub, r"\lambda = \frac{c}{f}",
            rf"\lambda = \frac{{299\,792\,458}}{{{fm(f_ghz * 1e9, 4)}}}",
            rf"\lambda = {fm(lam * 1e3, 3)}\ \mathrm{{mm}}")
    return lam


def bloco_ganho(r, d_m, f_ghz, eta, nome="G"):
    lam = lb.lambda_m(f_ghz)
    g = lb.ganho_parabolica_lin(d_m, f_ghz, eta)
    r.passo(f"Ganho da antena ({ft(d_m)} m, {ft(f_ghz, 3)} GHz)",
            rf"{nome} = \eta\left(\frac{{\pi D_a}}{{\lambda}}\right)^2",
            rf"{nome} = {fm(eta)}\left(\frac{{\pi\cdot {fm(d_m, 3)}}}{{{fm(lam, 5)}}}\right)^2 = {fm(g, 1)}",
            rf"{nome} = 10\log_{{10}}({fm(g, 1)}) = {fm(10 * math.log10(g))}\ \mathrm{{dBi}}", "Eq. (12)")
    return 10 * math.log10(g)


def bloco_p838(r, f, el, tau):
    kH, aH, kV, aV = lb.p838_coef_hv(f)
    x = math.log10(f)
    r.passo("Coeficientes de regressão da P.838-3 (para kH, kV: 4 termos; αH, αV: 5 termos)",
            r"\log_{10}k = \sum_{j} a_j \exp\left[-\left(\frac{\log_{10}f-b_j}{c_j}\right)^2\right]"
            r" + m_k\log_{10}f + c_k",
            rf"\log_{{10}}f = \log_{{10}}({fm(f, 3)}) = {fm(x, 5)}",
            rf"k_H = {fm(kH, 5)},\ \alpha_H = {fm(aH, 4)},\ k_V = {fm(kV, 5)},\ \alpha_V = {fm(aV, 4)}",
            "P.838-3")
    c2 = math.cos(math.radians(el)) ** 2 * math.cos(math.radians(2 * tau))
    k, a = lb.p838_coef(f, el, tau)
    r.passo("Combinação para polarização τ e elevação ε",
            r"\cos^2\varepsilon\,\cos 2\tau",
            rf"\cos^2({fm(el)}^\circ)\,\cos(2\cdot{fm(tau, 1)}^\circ) = {fm(c2, 5)}", None, "")
    r.passo("Coeficiente k",
            r"k = \frac{k_H + k_V + (k_H - k_V)\cos^2\varepsilon\cos 2\tau}{2}",
            rf"k = \frac{{{fm(kH, 5)} + {fm(kV, 5)} + ({fm(kH, 5)} - {fm(kV, 5)})\cdot{fp(c2, 5)}}}{{2}}",
            rf"k = {fm(k, 5)}", "Eq. (22)")
    r.passo("Coeficiente α",
            r"\alpha = \frac{k_H\alpha_H + k_V\alpha_V + (k_H\alpha_H - k_V\alpha_V)\cos^2\varepsilon\cos 2\tau}{2k}",
            rf"\alpha = \frac{{{fm(kH * aH, 5)} + {fm(kV * aV, 5)} + ({fm(kH * aH, 5)} - {fm(kV * aV, 5)})\cdot{fp(c2, 5)}}}"
            rf"{{2\cdot{fm(k, 5)}}}",
            rf"\alpha = {fm(a, 4)}", "Eq. (23)")
    return k, a


def bloco_chuva(r, f, el, lat, hs, hR, R001, tau, plist, titulo_sec=True, h0=None):
    """Os 10 passos da P.618-14 + passo 10 para cada p. Retorna (detalhe, [Ap])."""
    if titulo_sec:
        r.sec("Atenuação por chuva — ITU-R P.618-14 §2.2.1.1 (10 passos)")
    if f < 1.0:
        r.texto(f"f = {ft(f, 4)} GHz < 1 GHz: fora da validade da P.838/P.618. "
                "A atenuação por chuva é desprezível nessa faixa e foi tomada como 0 dB.")
        r.aviso("Frequência abaixo de 1 GHz: chuva considerada nula (fora da validade P.838-3).")
        return None, [0.0 for _ in plist]
    # Passo 1
    if h0 is not None:
        r.passo("Passo 1 — Altura de chuva (P.839)", r"h_R = h_0 + 0{,}36",
                rf"h_R = {fm(h0, 3)} + 0{{,}}36", rf"h_R = {fm(hR, 3)}\ \mathrm{{km}}", "P.839")
    else:
        r.passo("Passo 1 — Altura de chuva (P.839, valor informado)", r"h_R = h_0 + 0{,}36",
                None, rf"h_R = {fm(hR, 3)}\ \mathrm{{km}}", "P.839")
    if hR <= hs:
        r.texto("h_R ≤ h_s: a estação está acima da altura de chuva — não há atenuação por chuva.")
        return None, [0.0 for _ in plist]
    if el < 5:
        r.aviso("Elevação < 5°: o passo 2 da P.618 exige formulação com curvatura (Re = 8500 km); "
                "resultado com a forma ε ≥ 5° é apenas aproximado.")
    d = lb.atenuacao_chuva_p618(f, el, lat, hs, hR, R001, 0.01, tau, detalhe=True)
    r.passo("Passo 2 — Comprimento inclinado abaixo de h_R",
            r"L_S = \frac{h_R - h_s}{\sin\varepsilon}",
            rf"L_S = \frac{{{fm(hR, 3)} - {fm(hs, 3)}}}{{\sin({fm(el)}^\circ)}}",
            rf"L_S = {fm(d['LS'], 3)}\ \mathrm{{km}}", "P.618")
    r.passo("Passo 3 — Projeção horizontal", r"L_G = L_S\cos\varepsilon",
            rf"L_G = {fm(d['LS'], 3)}\cdot\cos({fm(el)}^\circ)",
            rf"L_G = {fm(d['LG'], 3)}\ \mathrm{{km}}", "P.618")
    r.passo("Passo 4 — Intensidade de chuva excedida em 0,01% do ano", r"R_{0{,}01}", None,
            rf"R_{{0{{,}}01}} = {fm(R001, 1)}\ \mathrm{{mm/h}}", "P.837 / dado local")
    r.texto("Passo 5 — atenuação específica (P.838-3):")
    k, a = bloco_p838(r, f, el, tau)
    r.passo("Passo 5 — Atenuação específica", r"\gamma_R = k\,R_{0{,}01}^{\alpha}",
            rf"\gamma_R = {fm(k, 5)}\cdot{fm(R001, 1)}^{{{fm(a, 4)}}}",
            rf"\gamma_R = {fm(d['gammaR'], 3)}\ \mathrm{{dB/km}}", "Eq. (21)")
    raiz = math.sqrt(d["LG"] * d["gammaR"] / f)
    r.passo("Passo 6 — Fator de redução horizontal",
            r"r_{0{,}01} = \left[1 + 0{,}78\sqrt{\frac{L_G\gamma_R}{f}} - 0{,}38\left(1-e^{-2L_G}\right)\right]^{-1}",
            rf"r_{{0{{,}}01}} = \left[1 + 0{{,}}78\sqrt{{\frac{{{fm(d['LG'], 3)}\cdot{fm(d['gammaR'], 3)}}}{{{fm(f, 3)}}}}}"
            rf" - 0{{,}}38\left(1-e^{{-2\cdot{fm(d['LG'], 3)}}}\right)\right]^{{-1}}"
            rf" = \left[1 + 0{{,}}78\cdot{fm(raiz, 4)} - 0{{,}}38\cdot{fm(1 - math.exp(-2 * d['LG']), 4)}\right]^{{-1}}",
            rf"r_{{0{{,}}01}} = {fm(d['r001'], 4)}", "P.618")
    r.passo("Passo 7a — Ângulo ζ",
            r"\zeta = \arctan\left(\frac{h_R - h_s}{L_G\,r_{0{,}01}}\right)",
            rf"\zeta = \arctan\left(\frac{{{fm(hR - hs, 3)}}}{{{fm(d['LG'], 3)}\cdot{fm(d['r001'], 4)}}}\right)",
            rf"\zeta = {fm(d['zeta'])}^\circ", "P.618")
    if d["zeta"] > el:
        r.passo(f"Passo 7b — Como ζ = {ft(d['zeta'])}° > ε = {ft(el)}°",
                r"L_R = \frac{L_G\,r_{0{,}01}}{\cos\varepsilon}",
                rf"L_R = \frac{{{fm(d['LG'], 3)}\cdot{fm(d['r001'], 4)}}}{{\cos({fm(el)}^\circ)}}",
                rf"L_R = {fm(d['LR'], 3)}\ \mathrm{{km}}", "P.618")
    else:
        r.passo(f"Passo 7b — Como ζ = {ft(d['zeta'])}° ≤ ε = {ft(el)}°",
                r"L_R = \frac{h_R - h_s}{\sin\varepsilon}",
                rf"L_R = \frac{{{fm(hR - hs, 3)}}}{{\sin({fm(el)}^\circ)}}",
                rf"L_R = {fm(d['LR'], 3)}\ \mathrm{{km}}", "P.618")
    if abs(lat) < 36:
        r.passo("Passo 7c — Parâmetro χ (|φ| < 36°)", r"\chi = 36 - |\varphi|",
                rf"\chi = 36 - {fm(abs(lat))}", rf"\chi = {fm(d['chi'])}^\circ", "P.618")
    else:
        r.passo("Passo 7c — Parâmetro χ (|φ| ≥ 36°)", r"\chi = 0", None, r"\chi = 0", "P.618")
    termo = 31 * (1 - math.exp(-el / (1 + d["chi"]))) * math.sqrt(d["LR"] * d["gammaR"]) / f ** 2
    r.passo("Passo 7d — Fator de ajuste vertical",
            r"\nu_{0{,}01} = \left[1 + \sqrt{\sin\varepsilon}\left(31\left(1-e^{-\varepsilon/(1+\chi)}\right)"
            r"\frac{\sqrt{L_R\gamma_R}}{f^2} - 0{,}45\right)\right]^{-1}",
            rf"\nu_{{0{{,}}01}} = \left[1 + \sqrt{{\sin {fm(el)}^\circ}}\left(31\left(1-e^{{-{fm(el)}/(1+{fm(d['chi'])})}}\right)"
            rf"\frac{{\sqrt{{{fm(d['LR'], 3)}\cdot{fm(d['gammaR'], 3)}}}}}{{{fm(f, 3)}^2}} - 0{{,}}45\right)\right]^{{-1}}"
            rf" = \left[1 + {fm(math.sqrt(math.sin(math.radians(el))), 4)}\cdot({fm(termo, 4)} - 0{{,}}45)\right]^{{-1}}",
            rf"\nu_{{0{{,}}01}} = {fm(d['nu001'], 4)}", "P.618")
    r.passo("Passo 8 — Comprimento efetivo", r"L_E = L_R\,\nu_{0{,}01}",
            rf"L_E = {fm(d['LR'], 3)}\cdot{fm(d['nu001'], 4)}",
            rf"L_E = {fm(d['LE'], 3)}\ \mathrm{{km}}", "P.618")
    r.passo("Passo 9 — Atenuação excedida em 0,01% do ano", r"A_{0{,}01} = \gamma_R L_E",
            rf"A_{{0{{,}}01}} = {fm(d['gammaR'], 3)}\cdot{fm(d['LE'], 3)}",
            rf"A_{{0{{,}}01}} = \mathbf{{{fm(d['A001'])}\ dB}}", "P.618")
    Aps = []
    for p in plist:
        if not (0.001 <= p <= 5):
            r.aviso(f"p = {ft(p, 3)}% fora da faixa 0,001–5% do passo 10.")
        Ap, beta, expo = lb.p618_escala_p(d["A001"], p, lat, el)
        if p >= 1 or abs(lat) >= 36:
            bsimb, bnum = r"\beta = 0\ \ (p \geq 1\%\ \mathrm{ou}\ |\varphi| \geq 36^\circ)", None
        elif el >= 25:
            bsimb = r"\beta = -0{,}005(|\varphi| - 36)\ \ (\varepsilon \geq 25^\circ)"
            bnum = rf"\beta = -0{{,}}005({fm(abs(lat))} - 36) = {fm(beta, 4)}"
        else:
            bsimb = r"\beta = -0{,}005(|\varphi| - 36) + 1{,}8 - 4{,}25\sin\varepsilon"
            bnum = (rf"\beta = -0{{,}}005({fm(abs(lat))} - 36) + 1{{,}}8 - 4{{,}}25\sin({fm(el)}^\circ)"
                    rf" = {fm(beta, 4)}")
        r.passo(f"Passo 10 — p = {ft(p, 3)}%: parâmetro β", bsimb, bnum, None, "P.618")
        r.passo(f"Passo 10 — p = {ft(p, 3)}%: atenuação excedida",
                r"A_p = A_{0{,}01}\left(\frac{p}{0{,}01}\right)^{-[0{,}655 + 0{,}033\ln p - 0{,}045\ln A_{0{,}01}"
                r" - \beta(1-p)\sin\varepsilon]}",
                rf"A_p = {fm(d['A001'])}\left(\frac{{{fm(p, 3)}}}{{0{{,}}01}}\right)^{{{fm(expo, 4)}}}",
                rf"A_{{{fm(p, 3)}\%}} = \mathbf{{{fm(Ap)}\ dB}}", "P.618")
        Aps.append(Ap)
    return d, Aps


def fig_ccdf_chuva(d, lat, el, plist, Aps, titulo):
    ps = np.logspace(-3, math.log10(5), 200)
    A = [lb.p618_escala_p(d["A001"], p, lat, el)[0] for p in ps]
    fig, ax = nova_fig()
    ax.plot(ps, A, color=COR[0], lw=2)
    ax.set_xscale("log")
    ax.scatter(plist, Aps, s=40, color=COR[1], zorder=3, edgecolor="white", lw=1.5)
    for p, a in zip(plist, Aps):
        ax.annotate(f"{ft(a, 1)} dB", (p, a), textcoords="offset points", xytext=(6, 6),
                    fontsize=8, color=TXT)
    ax.invert_xaxis()
    _fin(fig, ax, titulo, "p [% do ano] (excedência)", "A_p [dB]")
    return fig


def bloco_gases(r, f, el, rho, ho=lb.HO_KM, hw=lb.HW_KM):
    go, gw = lb.gamma_o2(f), lb.gamma_h2o(f, rho)
    if lb.gas_fora_da_faixa(f):
        r.aviso(f"f = {ft(f, 3)} GHz fora da tabela de gases (4–44 GHz): γ tomado no extremo mais próximo.")
    r.passo("Atenuação específica do O₂ e do H₂O (Tab. 2 interpolada; γw escalado por ρ/7,5)",
            r"\gamma_o(f),\quad \gamma_w(f,\rho) = \gamma_w(f)\frac{\rho}{7{,}5}",
            rf"\gamma_o = {fm(go, 4)}\ \mathrm{{dB/km}},\quad \gamma_w = {fm(lb.gamma_h2o(f), 4)}\cdot\frac{{{fm(rho, 1)}}}{{7{{,}}5}}",
            rf"\gamma_w = {fm(gw, 4)}\ \mathrm{{dB/km}}", "P.676 / Tab. 2")
    Az = go * ho + gw * hw
    r.passo("Atenuação zenital (alturas equivalentes)", r"A_z = \gamma_o h_o + \gamma_w h_w",
            rf"A_z = {fm(go, 4)}\cdot{fm(ho, 1)} + {fm(gw, 4)}\cdot{fm(hw, 1)}",
            rf"A_z = {fm(Az, 3)}\ \mathrm{{dB}}", "Eq. (19)")
    A = Az / math.sin(math.radians(el))
    r.passo("Lei da cossecante", r"A_{gases}(\varepsilon) = \frac{A_z}{\sin\varepsilon}",
            rf"A_{{gases}} = \frac{{{fm(Az, 3)}}}{{\sin({fm(el)}^\circ)}}",
            rf"A_{{gases}} = {fm(A, 3)}\ \mathrm{{dB}}", "Eq. (20)")
    if el < 5:
        r.aviso("Elevação < 5°: a lei da cossecante deixa de valer.")
    return A


def bloco_geo(r, lat, lon_est, lon_sat):
    dl = abs(lon_sat - lon_est)
    if dl > 180:
        dl = 360 - dl
    r.passo("Diferença de longitude", r"\Delta\ell = |\ell_{sat} - \ell_{est}|",
            rf"\Delta\ell = |{fp(lon_sat)} - {fp(lon_est)}|", rf"\Delta\ell = {fm(dl)}^\circ")
    cg = math.cos(math.radians(lat)) * math.cos(math.radians(dl))
    g = math.degrees(math.acos(cg))
    r.passo("Ângulo geocêntrico (GEO)", r"\cos\gamma = \cos\varphi\,\cos\Delta\ell",
            rf"\cos\gamma = \cos({fp(lat)}^\circ)\cos({fm(dl)}^\circ) = {fm(cg, 5)}",
            rf"\gamma = {fm(g)}^\circ", "Eq. (17)")
    el = lb.elevacao_de_gamma(g, lb.H_GEO)
    rr = lb.RE / (lb.RE + lb.H_GEO)
    r.passo("Elevação", r"\tan\varepsilon = \frac{\cos\gamma - R_E/(R_E+h)}{\sin\gamma}",
            rf"\tan\varepsilon = \frac{{{fm(cg, 5)} - {fm(rr, 5)}}}{{\sin({fm(g)}^\circ)}} = {fm(math.tan(math.radians(el)), 5)}",
            rf"\varepsilon = {fm(el)}^\circ", "Eq. (17)")
    if el < 0:
        r.aviso("Elevação negativa: o satélite está abaixo do horizonte.")
    d = bloco_slant(r, lb.H_GEO, el)
    return el, d, dl, g


def bloco_slant(r, h, el):
    d = float(lb.slant_range(h, el))
    r.passo("Distância inclinada",
            r"d = \sqrt{(R_E + h)^2 - (R_E\cos\varepsilon)^2} - R_E\sin\varepsilon",
            rf"d = \sqrt{{({fm(lb.RE, 0)} + {fm(h, 1)})^2 - ({fm(lb.RE, 0)}\cos {fm(el)}^\circ)^2}} - {fm(lb.RE, 0)}\sin {fm(el)}^\circ",
            rf"d = {fm(d, 1)}\ \mathrm{{km}}", "Eq. (16)")
    return d


def bloco_fspl(r, f, d):
    L = lb.fspl_db(f, d)
    r.passo("Perda em espaço livre",
            r"L_{fs} = 92{,}45 + 20\log_{10}f_{[GHz]} + 20\log_{10}d_{[km]}",
            rf"L_{{fs}} = 92{{,}}45 + 20\log_{{10}}({fm(f, 4)}) + 20\log_{{10}}({fm(d, 1)}) = 92{{,}}45 + {fp(20 * math.log10(f))} + {fm(20 * math.log10(d))}",
            rf"L_{{fs}} = {fm(L)}\ \mathrm{{dB}}", "Eq. (15)")
    return L


def bloco_cadeia(r, linhas):
    """linhas: lista de (tipo, nome, v1, v2). Retorna (Te_total, estagios_info)."""
    est = []
    for tipo, nome, v1, v2 in linhas:
        if tipo == "perda":
            te = lb.t_atenuador(v1, v2)
            L = 10 ** (v1 / 10)
            r.passo(f"{nome}: elemento passivo L = {ft(v1)} dB a T_f = {ft(v2, 1)} K",
                    r"T_e = (L-1)\,T_f,\quad G = 1/L",
                    rf"T_e = ({fm(L, 4)} - 1)\cdot{fm(v2, 1)}",
                    rf"T_e = {fm(te)}\ \mathrm{{K}},\ G = {fm(-v1)}\ \mathrm{{dB}}", "Eq. (37)")
            est.append((nome, te, -v1))
        elif tipo == "amp":
            te = lb.t_from_nf(v1)
            r.passo(f"{nome}: F = {ft(v1)} dB, G = {ft(v2)} dB",
                    r"T_e = (F-1)\,T_0",
                    rf"T_e = (10^{{{fm(v1)}/10}} - 1)\cdot 290",
                    rf"T_e = {fm(te)}\ \mathrm{{K}}", "Eq. (35)")
            est.append((nome, te, v2))
        else:  # te direto
            r.passo(f"{nome}: T_e informado", None, None,
                    rf"T_e = {fm(v1)}\ \mathrm{{K}},\ G = {fm(v2)}\ \mathrm{{dB}}")
            est.append((nome, v1, v2))
    te_tot, contrib = lb.t_cascata([(t, g) for _, t, g in est])
    termos_s, termos_n, gacc, gs = [], [], 1.0, []
    for i, (nome, t, g) in enumerate(est):
        if i == 0:
            termos_s.append("T_1")
            termos_n.append(fm(t))
        else:
            termos_s.append(rf"\frac{{T_{i + 1}}}{{{''.join(f'G_{j + 1}' for j in range(i))}}}")
            termos_n.append(rf"\frac{{{fm(t)}}}{{{fm(gacc, 4)}}}")
        gacc *= 10 ** (g / 10)
    r.passo("Fórmula de Friis do ruído (referida à entrada da cadeia)",
            "T_e = " + " + ".join(termos_s),
            "T_e = " + " + ".join(termos_n) + " = " + " + ".join(fm(c, 3) for c in contrib),
            rf"T_e = {fm(te_tot)}\ \mathrm{{K}}", "Eq. (36)")
    r.tabela("Contribuição de cada estágio (referida à entrada)",
             ["Estágio", "Te [K]", "G [dB]", "Te/G_acum [K]", "% do total"],
             [[n, ft(t), ft(g), ft(c, 3), ft(100 * c / te_tot if te_tot else 0, 1)]
              for (n, t, g), c in zip(est, contrib)])
    return te_tot, est, contrib


def bloco_tceu(r, A, tmr, nome="T_{céu}"):
    x = 10 ** (-A / 10)
    t = lb.t_ceu(A, tmr)
    r.passo("Temperatura de brilho do céu (meio que atenua A dB emite)",
            r"T_{ceu} = T_{mr}\left(1 - 10^{-A/10}\right) + 2{,}7\cdot10^{-A/10}",
            rf"T_{{ceu}} = {fm(tmr, 1)}\left(1 - 10^{{-{fm(A, 3)}/10}}\right) + 2{{,}}7\cdot10^{{-{fm(A, 3)}/10}}"
            rf" = {fm(tmr, 1)}\cdot{fm(1 - x, 4)} + 2{{,}}7\cdot{fm(x, 4)}",
            rf"T_{{ceu}} = {fm(t)}\ \mathrm{{K}}", "Eq. (42)")
    return t


# ============================================================================
# CALCULADORAS
# ============================================================================
def calc_db(v):
    r = Relatorio("Conversões e álgebra de decibéis", "Seção 2.4 — Exercício E1.")
    P, pdbm, fat, lst = v["P_w"], v["p_dbm"], v["fator"], v["lista"]
    r.entrada("Potência", P, "W"); r.entrada("Potência a converter", pdbm, "dBm")
    r.entrada("Fator linear", fat); r.entrada("Potências a somar", lst, "dBW")
    r.sec("Potência absoluta")
    pdbw = 10 * math.log10(P)
    r.passo("Watts → dBW", r"P_{dBW} = 10\log_{10}\left(\frac{P}{1\ \mathrm{W}}\right)",
            rf"P_{{dBW}} = 10\log_{{10}}({fm(P, 4)})", rf"P = {fm(pdbw)}\ \mathrm{{dBW}}")
    r.passo("dBW → dBm", r"P_{dBm} = P_{dBW} + 30", rf"P_{{dBm}} = {fp(pdbw)} + 30",
            rf"P = {fm(pdbw + 30)}\ \mathrm{{dBm}}")
    w = 10 ** (pdbm / 10) * 1e-3
    r.passo("dBm → Watts", r"P = 10^{P_{dBm}/10}\ \mathrm{mW}", rf"P = 10^{{{fp(pdbm)}/10}}\ \mathrm{{mW}}",
            rf"P = {fm(w, 3)}\ \mathrm{{W}}")
    r.sec("Razão de potência")
    r.passo("Fator → dB", r"L_{dB} = 10\log_{10}(L)", rf"L_{{dB}} = 10\log_{{10}}({fm(fat, 4)})",
            rf"L = {fm(10 * math.log10(fat))}\ \mathrm{{dB}}")
    r.sec("Soma de potências (obrigatório voltar ao linear)")
    soma = lb.soma_potencias_db(lst)
    r.passo("Soma no domínio linear", r"P_{tot} = 10\log_{10}\left(\sum_i 10^{P_i/10}\right)",
            r"P_{tot} = 10\log_{10}\left(" + " + ".join(rf"10^{{{fp(p)}/10}}" for p in lst) + r"\right)"
            + r" = 10\log_{10}\left(" + fm(sum(10 ** (p / 10) for p in lst), 4) + r"\right)",
            rf"P_{{tot}} = {fm(soma)}\ \mathrm{{dBW}}", "Seção 2.4")
    r.texto(f"Somar os valores em dB diretamente daria {ft(sum(lst))} dBW, o que é errado: "
            "decibéis são logaritmos, somam-se razões, não potências.")
    r.res("P", pdbw, "dBW"); r.res("P", pdbw + 30, "dBm"); r.res(f"{ft(pdbm)} dBm", ft(w, 3), "W")
    r.res("Fator", 10 * math.log10(fat), "dB"); r.res("Soma das potências", soma, "dBW")
    return r


def calc_antena(v):
    r = Relatorio("Antena refletora: ganho, feixe, abertura e apontamento",
                  "Seção 2.2 — Eqs. (6), (11), (12) e perda de apontamento. Pausa 1, E4.")
    D, f, ftx, eta, err = v["D"], v["f"], v["ftx"], v["eta"], v["erro"]
    r.entrada("Diâmetro D_a", D, "m"); r.entrada("Frequência (recepção)", f, "GHz")
    r.entrada("Frequência (transmissão)", ftx, "GHz"); r.entrada("Eficiência η", eta)
    r.entrada("Erro de apontamento", err, "°")
    r.sec("Recepção")
    lam = bloco_lambda(r, f)
    G = bloco_ganho(r, D, f, eta)
    th = lb.hpbw_deg(D, f)
    r.passo("Largura de feixe a −3 dB", r"\theta_{3dB} \approx 70\frac{\lambda}{D_a}",
            rf"\theta_{{3dB}} = 70\cdot\frac{{{fm(lam, 5)}}}{{{fm(D, 3)}}}", rf"\theta_{{3dB}} = {fm(th, 3)}^\circ", "Eq. (12)")
    r.passo("Verificação pela fórmula aproximada (η = 0,65)", r"G \approx \frac{31\,000}{\theta_{3dB}^2}",
            rf"G \approx \frac{{31\,000}}{{{fm(th, 3)}^2}} = {fm(31000 / th ** 2, 0)}",
            rf"G \approx {fm(10 * math.log10(31000 / th ** 2))}\ \mathrm{{dBi}}", "Eq. (12)")
    Ae = lb.area_efetiva(G, f)
    Af = math.pi * D ** 2 / 4
    r.passo("Abertura efetiva", r"A_e = \frac{G\lambda^2}{4\pi}",
            rf"A_e = \frac{{{fm(10 ** (G / 10), 1)}\cdot{fm(lam, 5)}^2}}{{4\pi}}", rf"A_e = {fm(Ae, 4)}\ \mathrm{{m^2}}", "Eq. (11)")
    r.passo("Área física e razão", r"A_f = \frac{\pi D_a^2}{4},\quad \frac{A_e}{A_f} = \eta",
            rf"A_f = \frac{{\pi\cdot{fm(D, 3)}^2}}{{4}} = {fm(Af, 4)}\ \mathrm{{m^2}}",
            rf"A_e/A_f = {fm(Ae / Af, 3)}")
    Lap = lb.perda_apontamento_db(err, th)
    r.passo("Perda por erro de apontamento", r"L_{ap} \approx 12\left(\frac{\Delta\theta}{\theta_{3dB}}\right)^2",
            rf"L_{{ap}} = 12\left(\frac{{{fm(err, 3)}}}{{{fm(th, 3)}}}\right)^2", rf"L_{{ap}} = {fm(Lap, 3)}\ \mathrm{{dB}}")
    dF = lb.fraunhofer_m(D, f)
    r.passo("Início do campo distante (Fraunhofer)", r"d > \frac{2D_a^2}{\lambda}",
            rf"d > \frac{{2\cdot{fm(D, 3)}^2}}{{{fm(lam, 5)}}}", rf"d > {fm(dF, 1)}\ \mathrm{{m}}", "Eq. (6)")
    r.res("λ", lam * 1e3, "mm", 3); r.res("G (Rx)", G, "dBi"); r.res("θ3dB", th, "°", 3)
    r.res("A_e", Ae, "m²", 3); r.res("A_f", Af, "m²", 3); r.res("L_ap", Lap, "dB", 3)
    r.res("Campo distante", dF, "m", 1)
    if ftx > 0:
        r.sec("Transmissão")
        bloco_lambda(r, ftx, " (Tx)")
        Gt = bloco_ganho(r, D, ftx, eta)
        r.passo("Diferença de ganho entre as frequências", r"\Delta G = 20\log_{10}(f_{tx}/f_{rx})",
                rf"\Delta G = 20\log_{{10}}({fm(ftx, 3)}/{fm(f, 3)})", rf"\Delta G = {fm(Gt - G)}\ \mathrm{{dB}}")
        r.res("G (Tx)", Gt, "dBi"); r.res("θ3dB (Tx)", lb.hpbw_deg(D, ftx), "°", 3)
    return r


def calc_pol(v):
    r = Relatorio("Polarização e efeitos ionosféricos", "Eqs. (7), (24), (25) — E5.")
    modo, psi, fmhz, tec, bav = v["modo"], v["psi"], v["f_mhz"], v["tec"], v["bav"]
    r.entrada("Configuração", modo); r.entrada("Desalinhamento ψ", psi, "°")
    r.entrada("Frequência", fmhz, "MHz"); r.entrada("TEC", tec, "el/m²"); r.entrada("B_av", bav, "T")
    r.sec("Perda por descasamento de polarização")
    if modo.startswith("Linear ↔ circular"):
        Lp = 10 * math.log10(2)
        r.passo("Linear ↔ circular: metade da potência está na componente ortogonal",
                r"L_{pol} = 10\log_{10}2", None, rf"L_{{pol}} = {fm(Lp)}\ \mathrm{{dB}}", "Eq. (7)")
    elif modo.startswith("Circular"):
        Lp = 0.0
        r.passo("Circular ↔ circular de mesmo sentido", None, None, r"L_{pol} = 0\ \mathrm{dB}")
    else:
        Lp = lb.perda_polarizacao_db(psi)
        r.passo("Duas lineares defasadas de ψ", r"L_{pol} = -20\log_{10}|\cos\psi|",
                rf"L_{{pol}} = -20\log_{{10}}|\cos({fm(psi, 1)}^\circ)|", rf"L_{{pol}} = {fm(Lp)}\ \mathrm{{dB}}", "Eq. (7)")
    r.res("L_pol", Lp, "dB")
    r.sec("Ionosfera")
    fhz = fmhz * 1e6
    th = lb.rotacao_faraday_rad(fhz, tec, bav)
    r.passo("Rotação de Faraday", r"\theta \approx \frac{2{,}36\times10^4\,B_{av}\,TEC}{f^2}",
            rf"\theta = \frac{{2{{,}}36\times10^4\cdot{fm(bav, 3)}\cdot{fm(tec, 3)}}}{{({fm(fhz, 3)})^2}}",
            rf"\theta = {fm(th, 3)}\ \mathrm{{rad}} = {fm(math.degrees(th), 1)}^\circ = {fm(th / (2 * math.pi), 3)}\ \mathrm{{voltas}}", "Eq. (24)")
    dt = lb.atraso_ionosferico_s(fhz, tec)
    r.passo("Atraso de grupo extra", r"\Delta t = \frac{40{,}3\,TEC}{c\,f^2}",
            rf"\Delta t = \frac{{40{{,}}3\cdot{fm(tec, 3)}}}{{299\,792\,458\cdot({fm(fhz, 3)})^2}}",
            rf"\Delta t = {fm(dt * 1e9, 2)}\ \mathrm{{ns}}\ \Rightarrow\ c\Delta t = {fm(dt * lb.C0, 2)}\ \mathrm{{m}}", "Eq. (25)")
    if modo.startswith("Linear ↔ linear") and math.degrees(th) > 10:
        r.texto("Com rotação de Faraday desta ordem, um enlace linear–linear terá ψ imprevisível; "
                "use polarização circular nos dois extremos.")
    r.res("Rotação de Faraday", math.degrees(th), "°", 1); r.res("Atraso ionosférico", dt * 1e9, "ns")
    r.res("Erro de distância", dt * lb.C0, "m")
    return r


def calc_geo(v):
    modo = v["modo"]
    r = Relatorio("Geometria do enlace", "Seção 2.5 — Eqs. (16)–(18); E6, E16, Caso A4.")
    r.entrada("Modo", modo)
    if modo.startswith("GEO"):
        lat, le, ls = v["lat"], v["lon_est"], v["lon_sat"]
        r.entrada("Latitude da estação", lat, "°"); r.entrada("Longitude da estação", le, "°")
        r.entrada("Longitude do satélite", ls, "°")
        r.sec("Satélite geoestacionário")
        el, d, dl, g = bloco_geo(r, lat, le, ls)
        r.res("Δℓ", dl, "°"); r.res("γ", g, "°"); r.res("Elevação", el, "°"); r.res("Distância", d, "km", 1)
        return r
    h, el, emin, f = v["h"], v["el"], v["el_min"], v["f"]
    r.entrada("Altitude", h, "km"); r.entrada("Elevação", el, "°"); r.entrada("Elevação mínima", emin, "°")
    r.entrada("Frequência (Doppler)", f, "GHz")
    r.sec("Distância e ângulos")
    dz = float(lb.slant_range(h, 90))
    d = bloco_slant(r, h, el)
    r.passo("Distância no zênite (ε = 90°)", r"d_{zen} = h", None, rf"d_{{zen}} = {fm(dz, 1)}\ \mathrm{{km}}")
    g = lb.gamma_de_elevacao(h, el)
    r.passo("Ângulo geocêntrico", r"\gamma = \arccos\left(\frac{R_E}{R_E + h}\cos\varepsilon\right) - \varepsilon",
            rf"\gamma = \arccos\left(\frac{{{fm(lb.RE, 0)}}}{{{fm(lb.RE + h, 1)}}}\cos {fm(el)}^\circ\right) - {fm(el)}^\circ",
            rf"\gamma = {fm(g, 3)}^\circ", "Eqs. (17)–(18)")
    gm = lb.gamma_max(h, emin)
    r.passo("Raio de visibilidade", r"\gamma_{max} = \arccos\left(\frac{R_E}{R_E + h}\cos\varepsilon_{min}\right) - \varepsilon_{min}",
            rf"\gamma_{{max}} = \arccos\left(\frac{{{fm(lb.RE, 0)}}}{{{fm(lb.RE + h, 1)}}}\cos {fm(emin)}^\circ\right) - {fm(emin)}^\circ",
            rf"\gamma_{{max}} = {fm(gm, 3)}^\circ\ \Rightarrow\ R_E\gamma_{{max}} = {fm(lb.RE * math.radians(gm), 0)}\ \mathrm{{km}}", "Eq. (18)")
    r.sec("Órbita e Doppler (órbita circular)")
    a = lb.RE + h
    vel = math.sqrt(lb.MU / a)
    r.passo("Velocidade orbital", r"v = \sqrt{\frac{\mu}{R_E + h}}",
            rf"v = \sqrt{{\frac{{3{{,}}986\times10^5}}{{{fm(a, 1)}}}}}", rf"v = {fm(vel, 3)}\ \mathrm{{km/s}}")
    T = 2 * math.pi * math.sqrt(a ** 3 / lb.MU)
    r.passo("Período orbital", r"T_{orb} = 2\pi\sqrt{\frac{a^3}{\mu}}",
            rf"T_{{orb}} = 2\pi\sqrt{{\frac{{{fm(a, 1)}^3}}{{3{{,}}986\times10^5}}}}",
            rf"T_{{orb}} = {fm(T, 0)}\ \mathrm{{s}} = {fm(T / 60, 2)}\ \mathrm{{min}}")
    tp = 2 * gm / 360 * T
    r.passo("Duração máxima de passagem (passagem pelo zênite, sem rotação da Terra)",
            r"t_{pass} \approx \frac{2\gamma_{max}}{360^\circ}T_{orb}",
            rf"t_{{pass}} = \frac{{2\cdot{fm(gm, 3)}}}{{360}}\cdot{fm(T, 0)}",
            rf"t_{{pass}} \approx {fm(tp, 0)}\ \mathrm{{s}} = {fm(tp / 60, 2)}\ \mathrm{{min}}")
    dd = vel * lb.RE / a
    r.passo("Taxa máxima de variação da distância (horizonte)", r"\dot d_{max} \approx v\frac{R_E}{R_E + h}",
            rf"\dot d_{{max}} = {fm(vel, 3)}\cdot\frac{{{fm(lb.RE, 0)}}}{{{fm(a, 1)}}}", rf"\dot d_{{max}} = {fm(dd, 3)}\ \mathrm{{km/s}}")
    fd = dd * 1e3 * f * 1e9 / lb.C0
    r.passo("Desvio Doppler máximo", r"f_d = \frac{\dot d\,f}{c}",
            rf"f_d = \frac{{{fm(dd * 1e3, 0)}\cdot{fm(f * 1e9, 4)}}}{{299\,792\,458}}", rf"f_d = \pm{fm(fd / 1e3, 2)}\ \mathrm{{kHz}}")
    els = np.linspace(max(emin, 1), 90, 200)
    ds = lb.slant_range(h, els)
    fig, ax = nova_fig()
    ax.plot(els, ds, color=COR[0], lw=2)
    ax.scatter([el], [d], color=COR[1], s=40, zorder=3, edgecolor="white", lw=1.5)
    ax.annotate(f"{ft(d, 0)} km", (el, d), textcoords="offset points", xytext=(6, 6), fontsize=8)
    _fin(fig, ax, f"Distância inclinada × elevação (h = {ft(h, 0)} km)", "Elevação ε [°]", "d [km]")
    r.figura(fig, "Distância inclinada ao longo da passagem.")
    r.res("d (ε informado)", d, "km", 1); r.res("d (zênite)", dz, "km", 1); r.res("γ", g, "°", 3)
    r.res("γ_max", gm, "°", 3); r.res("v", vel, "km/s", 3); r.res("T_orb", T / 60, "min")
    r.res("Passagem máx.", tp / 60, "min"); r.res("Doppler máx.", fd / 1e3, "kHz")
    r.res("Variação de L_fs zênite → ε", 20 * math.log10(d / dz), "dB")
    return r


def calc_fspl(v):
    r = Relatorio("Espaço livre, equação de Friis e PFD", "Seção 2.3 — Eqs. (13)–(15); E2, E3, Pausa 2.")
    f, d, pt, gt, gr, bw = v["f"], v["d"], v["pt"], v["gt"], v["gr"], v["bw"]
    r.entrada("Frequência", f, "GHz"); r.entrada("Distância", d, "km"); r.entrada("P_t", pt, "dBW")
    r.entrada("G_t", gt, "dBi"); r.entrada("G_r", gr, "dBi"); r.entrada("Banda para PFD", bw, "MHz")
    r.sec("Perda em espaço livre")
    lam = bloco_lambda(r, f)
    Llin = lb.fspl_lin(f, d)
    r.passo("Forma linear", r"L_{fs} = \left(\frac{4\pi d}{\lambda}\right)^2",
            rf"L_{{fs}} = \left(\frac{{4\pi\cdot{fm(d * 1e3, 0)}}}{{{fm(lam, 5)}}}\right)^2", rf"L_{{fs}} = {fm(Llin, 3)}", "Eq. (14)")
    L = bloco_fspl(r, f, d)
    r.sec("Potência recebida (Friis)")
    eirp = pt + gt
    r.passo("EIRP", r"EIRP = P_t + G_t", rf"EIRP = {fp(pt)} + {fp(gt)}", rf"EIRP = {fm(eirp)}\ \mathrm{{dBW}}", "Eq. (10)")
    pr = eirp + gr - L
    r.passo("Potência recebida", r"P_r = P_t + G_t + G_r - L_{fs}",
            rf"P_r = {fp(pt)} + {fp(gt)} + {fp(gr)} - {fm(L)}",
            rf"P_r = {fm(pr)}\ \mathrm{{dBW}} = {fm(pr + 30)}\ \mathrm{{dBm}} = {fm(10 ** (pr / 10), 3)}\ \mathrm{{W}}", "Eq. (13)")
    r.sec("Densidade de fluxo de potência")
    a4 = 10 * math.log10(4 * math.pi * (d * 1e3) ** 2)
    pfd = eirp - a4
    r.passo("PFD na banda total", r"PFD = EIRP - 10\log_{10}(4\pi d^2)",
            rf"PFD = {fp(eirp)} - 10\log_{{10}}(4\pi\cdot({fm(d * 1e3, 0)})^2) = {fp(eirp)} - {fm(a4)}",
            rf"PFD = {fm(pfd)}\ \mathrm{{dBW/m^2}}", "Apêndice A")
    r.res("λ", lam * 1e3, "mm", 3); r.res("L_fs", L, "dB"); r.res("EIRP", eirp, "dBW")
    r.res("P_r", pr, "dBW"); r.res("P_r", pr + 30, "dBm"); r.res("PFD", pfd, "dBW/m²")
    if bw > 0:
        p4 = pfd - 10 * math.log10(bw * 1e6 / 4e3)
        r.passo("PFD referida a 4 kHz (para comparar com o Art. 21 do RR)",
                r"PFD_{4kHz} = PFD - 10\log_{10}\left(\frac{B}{4\ \mathrm{kHz}}\right)",
                rf"PFD_{{4kHz}} = {fp(pfd)} - 10\log_{{10}}\left(\frac{{{fm(bw * 1e6, 0)}}}{{4000}}\right)",
                rf"PFD_{{4kHz}} = {fm(p4)}\ \mathrm{{dBW/m^2/4kHz}}")
        r.res("PFD (4 kHz)", p4, "dBW/m²/4kHz")
    return r


def calc_gases(v):
    r = Relatorio("Atenuação por gases atmosféricos", "Seção 3.1 — Eqs. (19)–(20); Pausa 3, E7.")
    f, el, rho = v["f"], v["el"], v["rho"]
    r.entrada("Frequência", f, "GHz"); r.entrada("Elevação", el, "°"); r.entrada("ρ (vapor)", rho, "g/m³")
    r.entrada("h_o", v["ho"], "km"); r.entrada("h_w", v["hw"], "km")
    r.sec("Cálculo")
    A = bloco_gases(r, f, el, rho, v["ho"], v["hw"])
    els = np.linspace(5, 90, 200)
    Az = lb.atenuacao_gasosa_zenital(f, rho, v["ho"], v["hw"])
    fig, ax = nova_fig()
    ax.plot(els, Az / np.sin(np.radians(els)), color=COR[0], lw=2, label=f"ρ = {ft(rho, 1)} g/m³")
    ax.scatter([el], [A], color=COR[1], s=40, zorder=3, edgecolor="white", lw=1.5)
    _fin(fig, ax, f"Atenuação gasosa × elevação ({ft(f, 2)} GHz)", "Elevação ε [°]", "A_gases [dB]")
    r.figura(fig, "Lei da cossecante.")
    r.res("γ_o", lb.gamma_o2(f), "dB/km", 4); r.res("γ_w", lb.gamma_h2o(f, rho), "dB/km", 4)
    r.res("A_z", Az, "dB", 3); r.res("A_gases", A, "dB", 3)
    r.aviso("Curva de referência interpolada da P.676 (±20% fora das ressonâncias): uso didático, "
            "não para coordenação junto à Anatel/UIT.")
    return r


def calc_p838(v):
    r = Relatorio("Atenuação específica por chuva — ITU-R P.838-3", "Seção 3.2.1 — Eqs. (21)–(23); E8.")
    f, el, tau, R = v["f"], v["el"], v["tau"], v["R"]
    r.entrada("Frequência", f, "GHz"); r.entrada("Elevação", el, "°"); r.entrada("τ", tau, "°")
    r.entrada("R", R, "mm/h")
    if not (1 <= f <= 1000):
        r.aviso("A P.838-3 vale de 1 a 1000 GHz.")
    r.sec("Coeficientes")
    k, a = bloco_p838(r, f, el, tau)
    r.sec("Atenuação específica")
    g = k * R ** a
    r.passo("Lei de potência", r"\gamma_R = k\,R^{\alpha}", rf"\gamma_R = {fm(k, 5)}\cdot{fm(R, 1)}^{{{fm(a, 4)}}}",
            rf"\gamma_R = {fm(g, 3)}\ \mathrm{{dB/km}}", "Eq. (21)")
    kH, aH, kV, aV = lb.p838_coef_hv(f)
    r.res("k_H", ft(kH, 5)); r.res("α_H", ft(aH, 4)); r.res("k_V", ft(kV, 5)); r.res("α_V", ft(aV, 4))
    r.res("k", ft(k, 5)); r.res("α", ft(a, 4)); r.res("γ_R", g, "dB/km", 3)
    return r


def _hR(v):
    if v["modo_h"].startswith("h0"):
        return v["h0"] + 0.36, v["h0"]
    return v["hR"], None


def calc_chuva(v):
    r = Relatorio("Atenuação por chuva — ITU-R P.618-14 (10 passos)",
                  "Seção 3.2.2 — Pausa 4, E9, E10, Casos B1 e C1.")
    f, el, tau, lat, hs, R001, plist, marg = v["f"], v["el"], v["tau"], v["lat"], v["hs"], v["R001"], v["p"], v["margem"]
    hR, h0 = _hR(v)
    for n, x, u in [("Frequência", f, "GHz"), ("Elevação", el, "°"), ("τ", tau, "°"), ("Latitude φ", lat, "°"),
                    ("h_s", hs, "km"), ("h_R", hR, "km"), ("R_0,01", R001, "mm/h"), ("p", plist, "%")]:
        r.entrada(n, x, u)
    d, Aps = bloco_chuva(r, f, el, lat, hs, hR, R001, tau, plist, h0=h0)
    if d is None:
        for p, A in zip(plist, Aps):
            r.res(f"A ({ft(p, 3)}%)", A, "dB")
        return r
    r.sec("Resumo e distribuição")
    r.tabela("Atenuação excedida por porcentagem do ano",
             ["p [%]", "Disponibilidade [%]", "β", "A_p [dB]"],
             [[ft(p, 3), ft(100 - p, 3), ft(lb.p618_beta(p, lat, el), 3), ft(A)] for p, A in zip(plist, Aps)])
    r.figura(fig_ccdf_chuva(d, lat, el, plist, Aps, f"Atenuação por chuva — {ft(f, 2)} GHz, ε = {ft(el, 1)}°"),
             "Distribuição cumulativa complementar (P.618).")
    if marg > 0:
        pm = lb.p_para_atenuacao(marg, d["A001"], lat, el)
        r.passo("Disponibilidade para uma margem de chuva dada (inversão numérica do passo 10)",
                r"A_p(p^*) = M_{chuva}", rf"A_p(p^*) = {fm(marg)}\ \mathrm{{dB}}",
                rf"p^* = {fm(pm, 4)}\%\ \Rightarrow\ \mathrm{{disponibilidade}} = {fm(100 - pm, 3)}\%")
        r.res("Disponibilidade com margem", 100 - pm, "%", 3)
    for k_, n_, u_ in [("LS", "L_S", "km"), ("LG", "L_G", "km"), ("gammaR", "γ_R", "dB/km"), ("r001", "r_0,01", ""),
                       ("zeta", "ζ", "°"), ("LR", "L_R", "km"), ("nu001", "ν_0,01", ""), ("LE", "L_E", "km"),
                       ("A001", "A_0,01", "dB")]:
        r.res(n_, d[k_], u_, 3)
    for p, A in zip(plist, Aps):
        r.res(f"A ({ft(p, 3)}%)", A, "dB")
    r.aviso("Erro rms do método P.618 ≈ 30%. Teste a sensibilidade a ±20% em R_0,01.")
    return r


def calc_diversidade(v):
    r = Relatorio("Diversidade de sítio — ITU-R P.618 §2.2.4.2", "Caso C3.")
    f, el, tau, lat, hs, R001, plist = v["f"], v["el"], v["tau"], v["lat"], v["hs"], v["R001"], v["p"]
    hR, h0 = _hR(v)
    dsep, psi = v["dsep"], v["psi"]
    for n, x, u in [("Frequência", f, "GHz"), ("Elevação", el, "°"), ("τ", tau, "°"), ("Latitude", lat, "°"),
                    ("h_s", hs, "km"), ("h_R", hR, "km"), ("R_0,01", R001, "mm/h"), ("p", plist, "%"),
                    ("Separação dos sítios", dsep, "km"), ("Ângulo da linha de base ψ", psi, "°")]:
        r.entrada(n, x, u)
    d, Aps = bloco_chuva(r, f, el, lat, hs, hR, R001, tau, plist, h0=h0)
    r.sec("Ganho de diversidade")
    linhas = []
    for p, A in zip(plist, Aps):
        g = lb.ganho_diversidade_p618(A, dsep, f, el, psi)
        r.passo(f"p = {ft(p, 3)}%: coeficientes a e b (A = {ft(A)} dB)",
                r"a = 0{,}78A - 1{,}94\left(1 - e^{-0{,}11A}\right),\quad b = 0{,}59\left(1 - e^{-0{,}1A}\right)",
                rf"a = 0{{,}}78\cdot{fm(A)} - 1{{,}}94(1 - e^{{-0{{,}}11\cdot{fm(A)}}}),\ b = 0{{,}}59(1 - e^{{-0{{,}}1\cdot{fm(A)}}})",
                rf"a = {fm(g['a'], 3)},\ b = {fm(g['b'], 4)}", "P.618")
        r.passo(f"p = {ft(p, 3)}%: fatores do ganho",
                r"G_d = a(1 - e^{-bd}),\ G_f = e^{-0{,}025f},\ G_\theta = 1 + 0{,}006\varepsilon,\ G_\psi = 1 + 0{,}002\psi",
                rf"G_d = {fm(g['Gd'], 3)},\ G_f = {fm(g['Gf'], 4)},\ G_\theta = {fm(g['Gth'], 3)},\ G_\psi = {fm(g['Gpsi'], 3)}",
                None, "P.618")
        r.passo(f"p = {ft(p, 3)}%: ganho e atenuação com diversidade",
                r"G = G_d G_f G_\theta G_\psi,\quad A_{div} = A - G",
                rf"G = {fm(g['Gd'], 3)}\cdot{fm(g['Gf'], 4)}\cdot{fm(g['Gth'], 3)}\cdot{fm(g['Gpsi'], 3)} = {fm(g['G'])}\ \mathrm{{dB}}",
                rf"A_{{div}} = {fm(A)} - {fm(g['G'])} = {fm(A - g['G'])}\ \mathrm{{dB}}", "P.618")
        linhas.append([ft(p, 3), ft(A), ft(g["G"]), ft(A - g["G"])])
        r.res(f"Ganho de diversidade ({ft(p, 3)}%)", g["G"], "dB")
        r.res(f"A com diversidade ({ft(p, 3)}%)", A - g["G"], "dB")
    r.tabela("Resumo", ["p [%]", "A sítio único [dB]", "Ganho G [dB]", "A diversidade [dB]"], linhas)
    return r


def calc_kTB(v):
    r = Relatorio("Ruído térmico N = kTB e validade da aproximação de Planck", "Seção 4.1 — Eqs. (26)–(30); E17.")
    T, B, f = v["T"], v["B"], v["f"]
    r.entrada("T", T, "K"); r.entrada("B", B, "Hz"); r.entrada("f", f, "GHz")
    r.sec("Potência de ruído")
    N = lb.ruido_dbw(T, B)
    r.passo("Constante de Boltzmann em dB", r"k_{dB} = 10\log_{10}(1{,}380649\times10^{-23})", None,
            rf"k_{{dB}} = {fm(lb.K_DB, 2)}\ \mathrm{{dBW/(K\,Hz)}}", "Eq. (30)")
    r.passo("Densidade espectral e potência de ruído", r"N = kTB\ \Rightarrow\ N_{dBW} = k_{dB} + 10\log_{10}T + 10\log_{10}B",
            rf"N = {fm(lb.K_DB)} + 10\log_{{10}}({fm(T, 1)}) + 10\log_{{10}}({fm(B, 0)}) = {fm(lb.K_DB)} + {fm(10 * math.log10(T))} + {fm(10 * math.log10(B))}",
            rf"N = {fm(N)}\ \mathrm{{dBW}},\ N_0 = {fm(lb.K_DB + 10 * math.log10(T))}\ \mathrm{{dBW/Hz}}", "Eq. (29)")
    r.sec("Regime de validade (Planck → Rayleigh–Jeans)")
    x, fat = lb.planck_fator(f * 1e9, T)
    r.passo("Parâmetro adimensional", r"x = \frac{hf}{kT}",
            rf"x = \frac{{6{{,}}626\times10^{{-34}}\cdot{fm(f * 1e9, 4)}}}{{1{{,}}381\times10^{{-23}}\cdot{fm(T, 1)}}}",
            rf"x = {fm(x, 4)}", "Eq. (27)")
    r.passo("Fator de correção quântica", r"\frac{\langle E\rangle}{kT} = \frac{x}{e^x - 1}",
            rf"\frac{{\langle E\rangle}}{{kT}} = \frac{{{fm(x, 4)}}}{{e^{{{fm(x, 4)}}} - 1}} = {fm(fat, 5)}",
            rf"\mathrm{{erro}} = -10\log_{{10}}({fm(fat, 5)}) = {fm(-10 * math.log10(fat), 3)}\ \mathrm{{dB}}", "Eq. (26)")
    fl = lb.K_BOLTZ * T / lb.H_PLANCK
    r.passo("Frequência-limite (hf = kT)", r"f_{lim} = \frac{kT}{h}", rf"f_{{lim}} = \frac{{1{{,}}381\times10^{{-23}}\cdot{fm(T, 1)}}}{{6{{,}}626\times10^{{-34}}}}",
            rf"f_{{lim}} = {fm(fl / 1e12, 3)}\ \mathrm{{THz}}")
    r.res("N", N, "dBW"); r.res("N_0", lb.K_DB + 10 * math.log10(T), "dBW/Hz"); r.res("hf/kT", ft(x, 4))
    r.res("Erro de usar kT", -10 * math.log10(fat), "dB", 3); r.res("f_lim", fl / 1e12, "THz", 3)
    return r


def calc_nf(v):
    r = Relatorio("Figura de ruído de catálogo × degradação real (Fgen)", "Seções 4.1.3–4.1.5 — Eqs. (32)–(35); E19.")
    nf, ts, snr, alvo = v["nf"], v["ts"], v["snr"], v["alvo"]
    r.entrada("NF de catálogo (IEEE)", nf, "dB"); r.entrada("T_s da fonte real", ts, "K")
    r.entrada("SNR na entrada", snr, "dB"); r.entrada("Degradação máxima desejada", alvo, "dB")
    r.sec("Temperatura equivalente")
    te = lb.t_from_nf(nf)
    r.passo("A partir do catálogo (T_0 = 290 K)", r"T_e = (F_{IEEE} - 1)\,T_0",
            rf"T_e = (10^{{{fm(nf)}/10}} - 1)\cdot 290", rf"T_e = {fm(te)}\ \mathrm{{K}}", "Eq. (35)")
    r.sec("Degradação real com a fonte a T_s")
    fg = lb.f_generalizado(te, ts)
    r.passo("Fator de ruído generalizado", r"F_{gen} = 1 + \frac{T_e}{T_s}",
            rf"F_{{gen}} = 1 + \frac{{{fm(te)}}}{{{fm(ts, 1)}}}", rf"F_{{gen}} = {fm(fg, 4)}", "Eq. (32)")
    nfg = 10 * math.log10(fg)
    r.passo("Em decibéis", r"NF_{gen} = 10\log_{10}F_{gen}", rf"NF_{{gen}} = 10\log_{{10}}({fm(fg, 4)})",
            rf"NF_{{gen}} = {fm(nfg)}\ \mathrm{{dB}}\ (\mathrm{{catálogo:}}\ {fm(nf)}\ \mathrm{{dB}})", "Eq. (33)")
    r.passo("SNR na saída", r"SNR_{out} = SNR_{in} - NF_{gen}", rf"SNR_{{out}} = {fm(snr)} - {fm(nfg)}",
            rf"SNR_{{out}} = {fm(snr - nfg)}\ \mathrm{{dB}}", "Eq. (33)")
    r.res("T_e", te, "K"); r.res("F_gen", ft(fg, 4)); r.res("NF_gen", nfg, "dB"); r.res("SNR_out", snr - nfg, "dB")
    if alvo > 0:
        r.sec("Requisito: degradação máxima")
        te_max = ts * (10 ** (alvo / 10) - 1)
        r.passo("T_e máximo admissível", r"T_e = (F_{gen} - 1)\,T_s",
                rf"T_e = (10^{{{fm(alvo)}/10}} - 1)\cdot{fm(ts, 1)}", rf"T_e = {fm(te_max)}\ \mathrm{{K}}", "Eq. (34)")
        nf_req = lb.nf_from_t(te_max)
        r.passo("NF de catálogo equivalente", r"NF_{IEEE} = 10\log_{10}\left(1 + \frac{T_e}{290}\right)",
                rf"NF_{{IEEE}} = 10\log_{{10}}\left(1 + \frac{{{fm(te_max)}}}{{290}}\right)", rf"NF_{{IEEE}} = {fm(nf_req, 3)}\ \mathrm{{dB}}")
        r.res("T_e máximo", te_max, "K"); r.res("NF de catálogo exigido", nf_req, "dB", 3)
        if nf_req < 0.3:
            r.texto("NF de catálogo abaixo de ~0,3 dB está fora do alcance de LNAs não refrigerados: "
                    "especifique T_e diretamente e orce a degradação no link budget.")
    return r


def calc_cadeia(v):
    r = Relatorio("Cadeia de recepção: T_sys e G/T (com evento de chuva)",
                  "Seções 4.2 e 4.4 — Eqs. (36)–(38), (42), (43); Pausa 5, E11, E12, E21.")
    modo_ta = v["modo_ta"]
    r.entrada("Temperatura de antena", modo_ta)
    linhas = v["cadeia"]
    for t, n, a, b in linhas:
        r.entrada(f"Estágio {n}", f"{t}: {ft(a)}; {ft(b)}")
    r.sec("Temperatura de antena (céu limpo)")
    if modo_ta.startswith("Calcular"):
        A, tsolo, tmr = v["A_ceu"], v["tsolo"], v["tmr"]
        r.entrada("A (céu limpo)", A, "dB"); r.entrada("T_solo", tsolo, "K"); r.entrada("T_mr", tmr, "K")
        tc = bloco_tceu(r, A, tmr)
        TA = tc + tsolo
        r.passo("Temperatura de antena", r"T_A = T_{ceu} + T_{solo}", rf"T_A = {fm(tc)} + {fm(tsolo, 1)}",
                rf"T_A = {fm(TA)}\ \mathrm{{K}}")
    else:
        TA = v["TA"]
        r.entrada("T_A", TA, "K")
        r.passo("Temperatura de antena informada", None, None, rf"T_A = {fm(TA)}\ \mathrm{{K}}")
    r.sec("Temperatura equivalente da cadeia")
    te, est, contrib = bloco_cadeia(r, linhas)
    r.sec("Temperatura de sistema e figura de mérito")
    tsys = TA + te
    r.passo("Temperatura de sistema", r"T_{sys} = T_A + T_e", rf"T_{{sys}} = {fm(TA)} + {fm(te)}",
            rf"T_{{sys}} = {fm(tsys)}\ \mathrm{{K}} = {fm(10 * math.log10(tsys))}\ \mathrm{{dBK}}", "Eq. (38)")
    if v["modo_g"].startswith("Diâmetro"):
        r.entrada("D", v["D"], "m"); r.entrada("f", v["f"], "GHz"); r.entrada("η", v["eta"])
        G = bloco_ganho(r, v["D"], v["f"], v["eta"])
    else:
        G = v["G"]
        r.entrada("G", G, "dBi")
    gt = lb.g_over_t(G, tsys)
    r.passo("Figura de mérito", r"G/T = G_{dBi} - 10\log_{10}T_{sys}", rf"G/T = {fm(G)} - 10\log_{{10}}({fm(tsys)})",
            rf"G/T = {fm(gt)}\ \mathrm{{dB/K}}", "Eq. (43)")
    r.res("T_A", TA, "K"); r.res("T_e (cadeia)", te, "K"); r.res("T_sys", tsys, "K"); r.res("G", G, "dBi")
    r.res("G/T", gt, "dB/K")
    fig, ax = nova_fig(6.4, 0.6 + 0.45 * (len(est) + 1))
    nomes = ["Antena (T_A)"] + [n for n, _, _ in est]
    vals = [TA] + list(contrib)
    ax.barh(nomes[::-1], vals[::-1], color=COR[0], height=0.6)
    for i, val in enumerate(vals[::-1]):
        ax.annotate(f"{ft(val, 1)} K", (val, i), textcoords="offset points", xytext=(4, -3), fontsize=8)
    ax.grid(axis="y", visible=False)
    _fin(fig, ax, "Contribuições para T_sys (referidas à antena)", "K", "")
    r.figura(fig, "Tudo o que vem depois do LNA é dividido pelo ganho dele.")
    if modo_ta.startswith("Calcular") and v["A_chuva"] > 0:
        r.sec("Evento de chuva: acoplamento atenuação ↔ ruído")
        Ae = v["A_ceu"] + v["A_chuva"]
        r.passo("Atenuação total do meio durante o evento", r"A_{ev} = A_{limpo} + A_{chuva}",
                rf"A_{{ev}} = {fm(v['A_ceu'], 3)} + {fm(v['A_chuva'], 3)}", rf"A_{{ev}} = {fm(Ae, 3)}\ \mathrm{{dB}}")
        tc2 = bloco_tceu(r, Ae, v["tmr"])
        TA2 = tc2 + v["tsolo"]
        tsys2 = TA2 + te
        r.passo("Nova T_sys", r"T_{sys,ev} = T_{ceu,ev} + T_{solo} + T_e",
                rf"T_{{sys,ev}} = {fm(tc2)} + {fm(v['tsolo'], 1)} + {fm(te)}", rf"T_{{sys,ev}} = {fm(tsys2)}\ \mathrm{{K}}")
        gt2 = lb.g_over_t(G, tsys2)
        dn = 10 * math.log10(tsys2 / tsys)
        r.passo("G/T no evento e perda de G/T", r"\Delta(G/T) = 10\log_{10}\frac{T_{sys,ev}}{T_{sys}}",
                rf"\Delta(G/T) = 10\log_{{10}}\frac{{{fm(tsys2)}}}{{{fm(tsys)}}}",
                rf"G/T_{{ev}} = {fm(gt2)}\ \mathrm{{dB/K}},\ \Delta = {fm(dn)}\ \mathrm{{dB}}")
        r.passo("Degradação total de C/N", r"\Delta(C/N) = A_{chuva} + \Delta(G/T)",
                rf"\Delta(C/N) = {fm(v['A_chuva'])} + {fm(dn)}", rf"\Delta(C/N) = \mathbf{{{fm(v['A_chuva'] + dn)}\ dB}}")
        r.res("T_sys no evento", tsys2, "K"); r.res("G/T no evento", gt2, "dB/K"); r.res("Perda de G/T", dn, "dB")
        r.res("Degradação total de C/N", v["A_chuva"] + dn, "dB")
    return r


def calc_conversao(v):
    r = Relatorio("Conversão de frequência, frequência imagem e ruído de fase", "Seção 4.3 — Eqs. (39)–(41); E20, E21c.")
    f1, f2, fif, inj, sig, cns = v["f1"], v["f2"], v["fif"], v["inj"], v["sigma"], v["cn_list"]
    r.entrada("Banda de RF", f"{ft(f1, 4)} – {ft(f2, 4)}", "GHz"); r.entrada("IF central", fif, "GHz")
    r.entrada("Injeção", inj); r.entrada("Jitter de fase σφ", sig, "° rms"); r.entrada("C/N avaliados", cns, "dB")
    r.sec("Plano de frequências")
    fc = (f1 + f2) / 2
    r.passo("Centro da banda de RF", r"f_{RF,c} = \frac{f_1 + f_2}{2}", rf"f_{{RF,c}} = \frac{{{fm(f1, 4)} + {fm(f2, 4)}}}{{2}}",
            rf"f_{{RF,c}} = {fm(fc, 4)}\ \mathrm{{GHz}}")
    baixa = inj.startswith("Baixa")
    if baixa:
        flo = fc - fif
        r.passo("Oscilador local (injeção baixa)", r"f_{LO} = f_{RF,c} - f_{IF}", rf"f_{{LO}} = {fm(fc, 4)} - {fm(fif, 4)}",
                rf"f_{{LO}} = {fm(flo, 4)}\ \mathrm{{GHz}}", "Eq. (40)")
    else:
        flo = fc + fif
        r.passo("Oscilador local (injeção alta — espectro invertido)", r"f_{LO} = f_{RF,c} + f_{IF}",
                rf"f_{{LO}} = {fm(fc, 4)} + {fm(fif, 4)}", rf"f_{{LO}} = {fm(flo, 4)}\ \mathrm{{GHz}}", "Eq. (40)")
    i1, i2 = sorted([abs(f1 - flo), abs(f2 - flo)])
    r.passo("Faixa de IF", r"f_{IF} = |f_{RF} - f_{LO}|", rf"f_{{IF}} = |[{fm(f1, 4)};\ {fm(f2, 4)}] - {fm(flo, 4)}|",
            rf"f_{{IF}} \in [{fm(i1, 4)};\ {fm(i2, 4)}]\ \mathrm{{GHz}}", "Eq. (40)")
    im1, im2 = sorted([2 * flo - f1, 2 * flo - f2])
    r.passo("Banda imagem", r"f_{im} = 2f_{LO} - f_{RF}", rf"f_{{im}} = 2\cdot{fm(flo, 4)} - [{fm(f1, 4)};\ {fm(f2, 4)}]",
            rf"f_{{im}} \in [{fm(im1, 4)};\ {fm(im2, 4)}]\ \mathrm{{GHz}}", "Seção 4.3.3")
    sep = (f1 - im2) if baixa else (im1 - f2)
    r.passo("Separação entre a banda útil e a imagem", None,
            rf"\Delta f = {fm(f1, 4)} - {fm(im2, 4)}" if baixa else rf"\Delta f = {fm(im1, 4)} - {fm(f2, 4)}",
            rf"\Delta f = {fm(sep * 1e3, 1)}\ \mathrm{{MHz}}\ ({fm(100 * sep / fc, 2)}\%\ \mathrm{{de}}\ f_{{RF}})")
    if f1 <= flo <= f2:
        r.aviso("O LO cai dentro da banda recebida.")
    if sep / fc < 0.05:
        r.aviso("Imagem a menos de 5% da portadora: rejeição por filtro de RF é impraticável — use dupla conversão.")
    r.sec("Ruído de fase do LO")
    s = math.radians(sig)
    linhas = []
    for cn in cns:
        dlt = lb.degradacao_ruido_fase_db(cn, sig)
        r.passo(f"C/N = {ft(cn)} dB", r"\Delta \approx 10\log_{10}\left(1 + \frac{C}{N}\sigma_\varphi^2\right)",
                rf"\Delta = 10\log_{{10}}\left(1 + {fm(10 ** (cn / 10), 2)}\cdot{fm(s, 4)}^2\right)",
                rf"\Delta = {fm(dlt, 3)}\ \mathrm{{dB}}", "Eq. (41)")
        linhas.append([ft(cn), ft(10 ** (cn / 10), 2), ft(dlt, 3)])
        r.res(f"Degradação de fase (C/N {ft(cn)} dB)", dlt, "dB", 3)
    r.tabela("Ruído de fase", ["C/N [dB]", "C/N linear", "Δ [dB]"], linhas)
    r.res("f_LO", flo, "GHz", 4); r.res("IF", f"{ft(i1, 4)} – {ft(i2, 4)}", "GHz")
    r.res("Imagem", f"{ft(im1, 4)} – {ft(im2, 4)}", "GHz"); r.res("Separação", sep * 1e3, "MHz", 1)
    return r


def _bloco_desempenho(r, cn0, Rs, ro, margem, impl):
    B = Rs * (1 + ro)
    r.passo("Banda ocupada", r"B = R_s(1 + \alpha_{ro})", rf"B = {fm(Rs / 1e6, 3)}\times10^6\cdot(1 + {fm(ro)})",
            rf"B = {fm(B / 1e6, 3)}\ \mathrm{{MHz}}", "Eq. (51)")
    cn = cn0 - 10 * math.log10(B)
    r.passo("C/N na banda ocupada", r"\frac{C}{N} = \frac{C}{N_0} - 10\log_{10}B",
            rf"\frac{{C}}{{N}} = {fm(cn0)} - 10\log_{{10}}({fm(B, 0)}) = {fm(cn0)} - {fm(10 * math.log10(B))}",
            rf"C/N = {fm(cn)}\ \mathrm{{dB}}", "Eq. (45)")
    esn0 = cn0 - 10 * math.log10(Rs) - impl
    r.passo("Es/N0" + (" (descontada a perda de implementação)" if impl else ""),
            r"\frac{E_s}{N_0} = \frac{C}{N_0} - 10\log_{10}R_s - L_{impl}",
            rf"\frac{{E_s}}{{N_0}} = {fm(cn0)} - {fm(10 * math.log10(Rs))} - {fm(impl)}",
            rf"E_s/N_0 = {fm(esn0)}\ \mathrm{{dB}}", "Eq. (45)")
    mc = lb.escolhe_modcod(esn0, margem)
    if mc:
        r.passo("Seleção do MODCOD DVB-S2 (maior eficiência com limiar ≤ Es/N0 − margem)",
                r"E_s/N_0|_{req} \leq E_s/N_0 - M", rf"E_s/N_0 - M = {fm(esn0)} - {fm(margem)} = {fm(esn0 - margem)}",
                _mtxt(mc[0]) + rf":\ E_s/N_0|_{{req}} = {fm(mc[1])}\ \mathrm{{dB}},\ \eta_{{esp}} = {fm(mc[2], 3)}",
                "Tab. 7")
        Rb = Rs * mc[2]
        r.passo("Taxa útil", r"R_b = R_s\,\eta_{esp}", rf"R_b = {fm(Rs / 1e6, 3)}\cdot{fm(mc[2], 3)}",
                rf"R_b = {fm(Rb / 1e6, 2)}\ \mathrm{{Mbit/s}}", "Tab. 7")
        r.passo("Margem sobre o limiar", r"M_{real} = E_s/N_0 - E_s/N_0|_{req}", rf"M_{{real}} = {fm(esn0)} - {fm(mc[1])}",
                rf"M_{{real}} = {fm(esn0 - mc[1])}\ \mathrm{{dB}}")
        ebn0 = esn0 - 10 * math.log10(mc[2])
        r.passo("Eb/N0 equivalente (por bit útil)", r"\frac{E_b}{N_0} = \frac{E_s}{N_0} - 10\log_{10}\eta_{esp}",
                rf"\frac{{E_b}}{{N_0}} = {fm(esn0)} - 10\log_{{10}}({fm(mc[2], 3)})", rf"E_b/N_0 = {fm(ebn0)}\ \mathrm{{dB}}", "Eq. (48)")
    else:
        r.texto("Nenhum MODCOD DVB-S2 fecha com a margem pedida: o enlace não fecha.")
        Rb = 0.0
    cap = math.log2(1 + 10 ** (cn / 10))
    r.passo("Limite de Shannon", r"\frac{C_{cap}}{B} = \log_2\left(1 + \frac{C}{N}\right)",
            rf"\frac{{C_{{cap}}}}{{B}} = \log_2(1 + {fm(10 ** (cn / 10), 3)})",
            rf"{fm(cap, 3)}\ \mathrm{{bit/s/Hz}} \Rightarrow C_{{cap}} = {fm(cap * B / 1e6, 1)}\ \mathrm{{Mbit/s}}", "Eq. (52)")
    tab = [[m[0], ft(m[1]), ft(m[2], 3), ft(esn0 - m[1]), "sim" if m[1] <= esn0 - margem else "não"] for m in lb.MODCODS]
    r.tabela("MODCODs DVB-S2 e margem disponível", ["MODCOD", "Es/N0 req [dB]", "η [bit/s/Hz]", "Margem [dB]", "Viável"], tab)
    return dict(B=B, cn=cn, esn0=esn0, mc=mc, Rb=Rb, cap=cap)


def calc_desempenho(v):
    r = Relatorio("Desempenho: C/N0, C/N, Es/N0, Eb/N0 e MODCOD", "Seções 4.5–4.6 — Eqs. (44), (45), (48), (51), (52); E13.")
    eirp, L, gt, Rs, ro, M, impl = v["eirp"], v["L"], v["gt"], v["Rs"] * 1e6, v["ro"], v["margem"], v["impl"]
    for n, x, u in [("EIRP", eirp, "dBW"), ("Perdas totais", L, "dB"), ("G/T", gt, "dB/K"), ("R_s", v["Rs"], "Mbaud"),
                    ("Roll-off", ro, ""), ("Margem", M, "dB"), ("Perda de implementação", impl, "dB")]:
        r.entrada(n, x, u)
    r.sec("Densidade de portadora/ruído")
    cn0 = lb.cn0_db(eirp, L, gt)
    r.passo("C/N0", r"\frac{C}{N_0} = EIRP - L_{total} + G/T - k_{dB}",
            rf"\frac{{C}}{{N_0}} = {fp(eirp)} - {fm(L)} + {fp(gt)} + 228{{,}}6", rf"C/N_0 = {fm(cn0)}\ \mathrm{{dBHz}}", "Eq. (44)")
    r.sec("Figuras de qualidade e MODCOD")
    o = _bloco_desempenho(r, cn0, Rs, ro, M, impl)
    r.res("C/N0", cn0, "dBHz"); r.res("B", o["B"] / 1e6, "MHz", 3); r.res("C/N", o["cn"], "dB")
    r.res("Es/N0", o["esn0"], "dB"); r.res("MODCOD", o["mc"][0] if o["mc"] else "nenhum")
    r.res("Taxa útil", o["Rb"] / 1e6, "Mbit/s"); r.res("Shannon", o["cap"] * o["B"] / 1e6, "Mbit/s", 1)
    if v["rb"] > 0:
        r.sec("Enlace com Eb/N0 requerido (fora do DVB-S2)")
        eb = lb.ebn0_db(cn0, v["rb"])
        r.passo("Eb/N0 disponível", r"\frac{E_b}{N_0} = \frac{C}{N_0} - 10\log_{10}R_b - L_{impl}",
                rf"\frac{{E_b}}{{N_0}} = {fm(cn0)} - 10\log_{{10}}({fm(v['rb'], 0)}) - {fm(impl)}",
                rf"E_b/N_0 = {fm(eb - impl)}\ \mathrm{{dB}}", "Eq. (45)")
        r.passo("Margem", r"M = E_b/N_0 - E_b/N_0|_{req}", rf"M = {fm(eb - impl)} - {fm(v['ebreq'])}",
                rf"M = {fm(eb - impl - v['ebreq'])}\ \mathrm{{dB}}")
        r.res("Eb/N0", eb - impl, "dB"); r.res("Margem (Eb/N0)", eb - impl - v["ebreq"], "dB")
    return r


def calc_modulacao(v):
    r = Relatorio("Modulação digital: BER, banda, codificação e Shannon", "Seção 4.6 — Eqs. (48)–(52); E22.")
    mod, eb, pb, Rs, ro, mcn, unc = v["mod"], v["ebn0"], v["pb"], v["Rs"] * 1e6, v["ro"], v["modcod"], v["mod_unc"]
    for n, x, u in [("Modulação (BER)", mod, ""), ("Eb/N0", eb, "dB"), ("Pb alvo", pb, ""), ("R_s", v["Rs"], "Mbaud"),
                    ("Roll-off", ro, ""), ("MODCOD", mcn, ""), ("Referência sem codificação", unc, "")]:
        r.entrada(n, x, u)
    r.sec("Probabilidade de erro sem codificação (AWGN)")
    m = lb.bits_por_simbolo(mod)
    g = 10 ** (eb / 10)
    if mod in ("BPSK", "QPSK"):
        arg = math.sqrt(2 * g)
        r.passo(f"{mod}", r"P_b = Q\left(\sqrt{\frac{2E_b}{N_0}}\right),\quad Q(x) = \frac{1}{2}\mathrm{erfc}\left(\frac{x}{\sqrt{2}}\right)",
                rf"P_b = Q\left(\sqrt{{2\cdot{fm(g, 3)}}}\right) = \frac{{1}}{{2}}\mathrm{{erfc}}\left(\frac{{{fm(arg, 4)}}}{{\sqrt{{2}}}}\right)",
                rf"P_b = {fm(lb.ber(mod, eb), 3)}", "Eq. (49)")
    elif mod.endswith("PSK"):
        M = 2 ** m
        arg = math.sqrt(2 * m * g) * math.sin(math.pi / M)
        r.passo(f"{mod} (aproximação)", r"P_b \approx \frac{2}{m}Q\left(\sqrt{\frac{2mE_b}{N_0}}\sin\frac{\pi}{M}\right)",
                rf"P_b \approx \frac{{2}}{{{m}}}Q\left(\sqrt{{2\cdot{m}\cdot{fm(g, 3)}}}\sin\frac{{\pi}}{{{M}}}\right) = \frac{{2}}{{{m}}}Q({fm(arg, 4)})",
                rf"P_b = {fm(lb.ber(mod, eb), 3)}", "Seção 4.6.2")
    else:
        M = 2 ** m
        arg = math.sqrt(3 * m * g / (M - 1))
        r.passo(f"{mod} (aproximação)", r"P_b \approx \frac{4}{m}\left(1 - \frac{1}{\sqrt{M}}\right)Q\left(\sqrt{\frac{3m}{M-1}\frac{E_b}{N_0}}\right)",
                rf"P_b \approx \frac{{4}}{{{m}}}\left(1 - \frac{{1}}{{\sqrt{{{M}}}}}\right)Q({fm(arg, 4)})",
                rf"P_b = {fm(lb.ber(mod, eb), 3)}", "Proakis")
    ebr = lb.ebn0_para_ber(mod, pb)
    r.passo(f"Eb/N0 necessário para Pb = {ft(pb, 2)} (inversão numérica)", r"P_b(E_b/N_0) = P_{b,alvo}", None,
            rf"E_b/N_0 = {fm(ebr)}\ \mathrm{{dB}}")
    r.sec("Banda e taxa (DVB-S2)")
    mc = lb.modcod_por_nome(mcn)
    B = Rs * (1 + ro)
    r.passo("Banda ocupada", r"B = R_s(1 + \alpha_{ro})", rf"B = {fm(Rs / 1e6, 3)}(1 + {fm(ro)})", rf"B = {fm(B / 1e6, 3)}\ \mathrm{{MHz}}", "Eq. (51)")
    Rb = Rs * mc[2]
    r.passo(f"Taxa útil com {mcn}", r"R_b = R_s\,\eta_{esp}", rf"R_b = {fm(Rs / 1e6, 3)}\cdot{fm(mc[2], 3)}",
            rf"R_b = {fm(Rb / 1e6, 2)}\ \mathrm{{Mbit/s}}", "Tab. 7")
    mm = {"QPSK": 2, "8PSK": 3, "16APSK": 4, "32APSK": 5}[mcn.split()[0]]
    ebc = mc[1] - 10 * math.log10(mm)
    r.passo("Es/N0 → Eb/N0 (por bit de canal, m bits/símbolo)", r"\frac{E_b}{N_0} = \frac{E_s}{N_0} - 10\log_{10}m",
            rf"\frac{{E_b}}{{N_0}} = {fm(mc[1])} - 10\log_{{10}}({mm})", rf"E_b/N_0 = {fm(ebc)}\ \mathrm{{dB}}", "Eq. (48)")
    ebu = lb.ebn0_para_ber(unc, 1e-6)
    r.passo(f"Ganho de codificação (referência {unc} sem FEC, Pb = 10⁻⁶)", r"G_c = E_b/N_0|_{sem\ FEC} - E_b/N_0|_{FEC}",
            rf"G_c = {fm(ebu)} - {fm(ebc)}", rf"G_c \approx {fm(ebu - ebc, 1)}\ \mathrm{{dB}}")
    cn = mc[1] + 10 * math.log10(Rs / B)
    cap = math.log2(1 + 10 ** (cn / 10))
    r.passo("Shannon no limiar do MODCOD", r"\frac{C}{N} = \frac{E_s}{N_0} - 10\log_{10}(1+\alpha_{ro}),\ \frac{C_{cap}}{B} = \log_2(1 + C/N)",
            rf"\frac{{C}}{{N}} = {fm(mc[1])} - {fm(10 * math.log10(1 + ro))} = {fm(cn)}\ \mathrm{{dB}}",
            rf"C_{{cap}}/B = {fm(cap, 3)}\ \mathrm{{bit/s/Hz}}\ (\mathrm{{MODCOD:}}\ {fm(Rb / B, 3)})", "Eq. (52)")
    xs = np.linspace(0, 25, 300)
    fig, ax = nova_fig()
    for i, mo in enumerate(["BPSK", "8PSK", "16QAM", "16PSK", "32PSK"]):
        ax.semilogy(xs, [lb.ber(mo, x) for x in xs], lw=2, color=COR[i], label=mo + (" / QPSK" if mo == "BPSK" else ""))
    ax.scatter([eb], [lb.ber(mod, eb)], color=TXT, s=36, zorder=4, edgecolor="white", lw=1.5)
    ax.scatter([ebc], [1e-7], marker="*", s=120, color=COR[1], zorder=4)
    ax.annotate(mcn + " (FEC)", (ebc, 1e-7), textcoords="offset points", xytext=(6, 4), fontsize=8)
    ax.set_ylim(1e-9, 0.5)
    ax.legend(fontsize=8, frameon=False)
    _fin(fig, ax, "Probabilidade de erro de bit sem codificação", "Eb/N0 [dB]", "Pb")
    r.figura(fig, "A estrela marca onde o MODCOD codificado opera; a distância horizontal é o ganho de codificação.")
    r.res("Pb", ft(lb.ber(mod, eb), 3)); r.res(f"Eb/N0 p/ Pb={ft(pb, 2)}", ebr, "dB")
    r.res("B", B / 1e6, "MHz", 3); r.res("R_b", Rb / 1e6, "Mbit/s"); r.res("Es/N0 req", mc[1], "dB")
    r.res("Eb/N0 req (FEC)", ebc, "dB"); r.res("Ganho de codificação", ebu - ebc, "dB", 1)
    return r


def calc_fm(v):
    r = Relatorio("Modulação analógica: FM (Carson, ganho e limiar) e AM", "Seção 4.6.1 — Eqs. (46)–(47); E18.")
    fmod, df, cn, fade = v["fm"], v["df"], v["cn"], v["fade"]
    r.entrada("f_m", fmod, "MHz"); r.entrada("Δf", df, "MHz"); r.entrada("C/N na banda de Carson", cn, "dB")
    r.entrada("Desvanecimento", fade, "dB")
    r.sec("FM")
    b = df / fmod
    r.passo("Índice de modulação", r"\beta = \frac{\Delta f}{f_m}", rf"\beta = \frac{{{fm(df, 3)}}}{{{fm(fmod, 3)}}}", rf"\beta = {fm(b, 3)}")
    B = 2 * (df + fmod)
    r.passo("Banda de Carson", r"B \approx 2(\Delta f + f_m) = 2(\beta + 1)f_m", rf"B = 2({fm(df, 3)} + {fm(fmod, 3)})",
            rf"B = {fm(B, 2)}\ \mathrm{{MHz}}", "Eq. (46)")
    gl = 3 * b ** 2 * (b + 1)
    gdb = 10 * math.log10(gl)
    r.passo("Ganho de FM (acima do limiar)", r"\frac{SNR_{saida}}{C/N} \approx 3\beta^2(\beta + 1)",
            rf"3\cdot{fm(b, 3)}^2({fm(b, 3)} + 1) = {fm(gl, 2)}", rf"G_{{FM}} = {fm(gdb)}\ \mathrm{{dB}}", "Eq. (47)")
    r.passo("SNR entregue", r"SNR_{saida} = C/N + G_{FM}", rf"SNR_{{saida}} = {fm(cn)} + {fm(gdb)}",
            rf"SNR_{{saida}} = {fm(cn + gdb)}\ \mathrm{{dB}}")
    c2 = cn - fade
    r.passo("Após desvanecimento", r"C/N' = C/N - A", rf"C/N' = {fm(cn)} - {fm(fade)}", rf"C/N' = {fm(c2)}\ \mathrm{{dB}}")
    if c2 < 10:
        r.texto("C/N abaixo do limiar de ≈10 dB: o demodulador perde o travamento e a SNR desaba (efeito limiar).")
    else:
        r.texto(f"Acima do limiar: SNR = {ft(c2 + gdb)} dB.")
    r.sec("AM (comparação)")
    r.passo("Banda AM-DSB e SSB", r"B_{AM} = 2f_m,\quad B_{SSB} = f_m", rf"B_{{AM}} = 2\cdot{fm(fmod, 3)}",
            rf"B_{{AM}} = {fm(2 * fmod, 2)}\ \mathrm{{MHz}},\ B_{{SSB}} = {fm(fmod, 2)}\ \mathrm{{MHz}}")
    r.res("β", b, "", 3); r.res("B (Carson)", B, "MHz"); r.res("Ganho FM", gdb, "dB"); r.res("SNR saída", cn + gdb, "dB")
    r.res("C/N após fade", c2, "dB"); r.res("Acima do limiar?", "sim" if c2 >= 10 else "NÃO")
    return r


def calc_combina(v):
    r = Relatorio("Combinação de C/N e C/I (ramos em série)", "Seção 4.7 — Eq. (53); E14, Discussão 3.")
    itens, ganho = v["itens"], v["ganho"]
    for n, x in itens:
        r.entrada(n, x, "dB")
    r.sec("Combinação")
    tot = lb.combina_cn([x for _, x in itens])
    r.passo("Soma dos inversos lineares", r"\left(\frac{C}{N}\right)_T^{-1} = \sum_i \left(\frac{C}{N}\right)_i^{-1}",
            r"\left(\frac{C}{N}\right)_T^{-1} = " + " + ".join(rf"10^{{-{fm(x)}/10}}" for _, x in itens)
            + " = " + fm(sum(10 ** (-x / 10) for _, x in itens), 5),
            rf"(C/N)_T = {fm(tot)}\ \mathrm{{dB}}", "Eq. (53)")
    r.sec(f"Sensibilidade: +{ft(ganho)} dB em cada ramo")
    linhas = []
    for i, (n, x) in enumerate(itens):
        nova = [y + (ganho if j == i else 0) for j, (_, y) in enumerate(itens)]
        t2 = lb.combina_cn(nova)
        r.passo(f"Melhorando {n} em {ft(ganho)} dB", None,
                r"(C/N)_T = -10\log_{10}\left(" + " + ".join(rf"10^{{-{fm(y)}/10}}" for y in nova) + r"\right)",
                rf"(C/N)_T = {fm(t2)}\ \mathrm{{dB}}\ (+{fm(t2 - tot)})")
        linhas.append([n, ft(x), ft(t2), ft(t2 - tot)])
    r.tabela("Retorno do investimento em cada ramo", ["Ramo", "C/N [dB]", "Novo total [dB]", "Ganho [dB]"], linhas)
    pior = min(itens, key=lambda t: t[1])
    r.texto(f"Ramo dominante (gargalo): {pior[0]}. Investir nos demais rende pouco.")
    r.res("(C/N)_T", tot, "dB"); r.res("Gargalo", pior[0])
    return r


def calc_asi(v):
    r = Relatorio("Interferência de satélite adjacente — ITU-R S.465", "Seção 4.7.1 — Eqs. (53), (54); E15.")
    D, f, eta, th, n, deirp, cn = v["D"], v["f"], v["eta"], v["theta"], v["n"], v["deirp"], v["cn"]
    for a, b, c in [("D", D, "m"), ("f", f, "GHz"), ("η", eta, ""), ("Espaçamento θ", th, "°"), ("Vizinhos", n, ""),
                    ("EIRP do vizinho − EIRP desejado", deirp, "dB"), ("C/N térmico", cn, "dB")]:
        r.entrada(a, b, c)
    r.sec("Discriminação angular")
    G0 = bloco_ganho(r, D, f, eta, "G_0")
    if not (1 <= th < 20):
        r.aviso("O envelope 29 − 25 log θ vale para 1° ≤ θ < 20°.")
    Gt = lb.ganho_s465_dbi(th)
    r.passo("Envelope de referência", r"G(\theta) = 29 - 25\log_{10}\theta", rf"G = 29 - 25\log_{{10}}({fm(th)})",
            rf"G(\theta) = {fm(Gt)}\ \mathrm{{dBi}}", "Eq. (54)")
    disc = G0 - Gt
    r.passo("Discriminação", r"D = G_0 - G(\theta)", rf"D = {fm(G0)} - {fm(Gt)}", rf"D = {fm(disc)}\ \mathrm{{dB}}")
    ci = disc - 10 * math.log10(n) - deirp
    r.passo("C/I com N vizinhos", r"C/I = D - 10\log_{10}N - \Delta EIRP",
            rf"C/I = {fm(disc)} - 10\log_{{10}}({fm(n, 0)}) - {fp(deirp)}", rf"C/I = {fm(ci)}\ \mathrm{{dB}}")
    tot = lb.combina_cn([cn, ci])
    r.passo("C/N total", r"\left(\frac{C}{N}\right)_T^{-1} = \left(\frac{C}{N}\right)^{-1} + \left(\frac{C}{I}\right)^{-1}",
            rf"(C/N)_T = -10\log_{{10}}(10^{{-{fm(cn)}/10}} + 10^{{-{fm(ci)}/10}})",
            rf"(C/N)_T = {fm(tot)}\ \mathrm{{dB}}\ (\mathrm{{custo:}}\ {fm(cn - tot)}\ \mathrm{{dB}})", "Eq. (53)")
    r.res("G_0", G0, "dBi"); r.res("G(θ)", Gt, "dBi"); r.res("Discriminação", disc, "dB"); r.res("C/I", ci, "dB")
    r.res("(C/N)_T", tot, "dB"); r.res("Custo da interferência", cn - tot, "dB")
    return r


def calc_sfd(v):
    r = Relatorio("EIRP de saturação do uplink (SFD)", "Seção 5.1.2 — Eq. (55).")
    sfd, d, la, ibo = v["sfd"], v["d"], v["latm"], v["ibo"]
    r.entrada("SFD", sfd, "dBW/m²"); r.entrada("d", d, "km"); r.entrada("L_atm", la, "dB"); r.entrada("IBO", ibo, "dB")
    r.sec("Cálculo")
    a4 = 10 * math.log10(4 * math.pi * (d * 1e3) ** 2)
    e = lb.eirp_up_sat(sfd, d, la, ibo)
    r.passo("Fator de espalhamento", r"10\log_{10}(4\pi d^2)", rf"10\log_{{10}}(4\pi\cdot({fm(d * 1e3, 0)})^2)", rf"{fm(a4)}\ \mathrm{{dB\,m^2}}")
    r.passo("EIRP necessária na estação", r"EIRP_{up} = SFD + 10\log_{10}(4\pi d^2) + L_{atm} - IBO",
            rf"EIRP_{{up}} = {fp(sfd)} + {fm(a4)} + {fm(la)} - {fm(ibo)}", rf"EIRP_{{up}} = {fm(e)}\ \mathrm{{dBW}}", "Eq. (55)")
    r.res("EIRP_up", e, "dBW")
    return r


# ----------------------------------------------------------------------------
# Link budget completo
# ----------------------------------------------------------------------------
def calc_linkbudget(v):
    r = Relatorio(f"Link budget completo — {v['nome']}",
                  "Seções 5.1–5.2: premissas, transmissor, percurso, receptor e desempenho (estrutura canônica).")
    f, plist = v["f"], v["p"]
    p = plist[0]
    tab = []  # (item, valor, unidade, origem)
    r.entrada("Enlace", v["nome"]); r.entrada("Frequência", f, "GHz"); r.entrada("p (disponibilidade)", plist, "%")

    # 1. Geometria
    r.sec("1. Geometria")
    gm = v["geo_modo"]
    r.entrada("Geometria", gm)
    if gm.startswith("GEO"):
        r.entrada("Lat/Lon estação", f"{ft(v['lat'])}; {ft(v['lon_est'])}", "°"); r.entrada("Lon satélite", v["lon_sat"], "°")
        el, d, dl, g = bloco_geo(r, v["lat"], v["lon_est"], v["lon_sat"])
        tab += [("Diferença de longitude", ft(dl, 1), "graus", "|ℓsat − ℓest|")]
    elif gm.startswith("Órbita"):
        el = v["el"]
        r.entrada("Altitude", v["h"], "km"); r.entrada("Elevação", el, "°")
        d = bloco_slant(r, v["h"], el)
    else:
        el, d = v["el"], v["d"]
        r.entrada("Distância", d, "km"); r.entrada("Elevação", el, "°")
        r.passo("Distância e elevação informadas", None, None, rf"d = {fm(d, 1)}\ \mathrm{{km}},\ \varepsilon = {fm(el)}^\circ")
    tab += [("Elevação", ft(el, 1), "graus", "Eq. (17)"), ("Distância inclinada", ft(d, 0), "km", "Eq. (16)")]

    # 2. Transmissor
    r.sec("2. Transmissor")
    tm = v["tx_modo"]
    r.entrada("Transmissor", tm)
    Gt = None
    if tm.startswith("EIRP"):
        eirp = v["eirp"]
        r.entrada("EIRP", eirp, "dBW")
        r.passo("EIRP informada (dado do operador)", None, None, rf"EIRP = {fm(eirp)}\ \mathrm{{dBW}}")
        pt_dbw = None
    else:
        ptw = v["pt_w"]
        pt_dbw = 10 * math.log10(ptw)
        r.entrada("P_t", ptw, "W"); r.entrada("Perdas de alimentação Tx", v["l_tx"], "dB"); r.entrada("OBO", v["obo"], "dB")
        r.passo("Potência do amplificador", r"P_t = 10\log_{10}P_{t[W]}", rf"P_t = 10\log_{{10}}({fm(ptw, 3)})",
                rf"P_t = {fm(pt_dbw)}\ \mathrm{{dBW}}")
        if tm.startswith("Pt + antena parabólica"):
            r.entrada("D_tx", v["D_tx"], "m"); r.entrada("η_tx", v["eta_tx"])
            Gt = bloco_ganho(r, v["D_tx"], f, v["eta_tx"], "G_t")
        else:
            Gt = v["Gt"]
            r.entrada("G_t", Gt, "dBi")
        eirp = pt_dbw - v["obo"] - v["l_tx"] + Gt
        r.passo("EIRP", r"EIRP = P_t - OBO - L_{alim} + G_t", rf"EIRP = {fp(pt_dbw)} - {fm(v['obo'])} - {fm(v['l_tx'])} + {fm(Gt)}",
                rf"EIRP = {fm(eirp)}\ \mathrm{{dBW}}", "Eq. (10)")
        tab += [("Potência do HPA", ft(pt_dbw), "dBW", f"{ft(ptw, 3)} W"), ("Back-off (OBO)", ft(-v["obo"]), "dB", "premissa"),
                ("Perdas de alimentação", ft(-v["l_tx"]), "dB", "premissa"), ("Ganho Tx", ft(Gt), "dBi", "Eq. (12)" if tm.startswith("Pt + antena") else "dado")]
    tab.append(("EIRP", ft(eirp), "dBW", "Eq. (10)" if pt_dbw is not None else "dado do operador"))

    # 3. Percurso
    rm = v["rx_modo"]
    r.sec("3. Percurso — espaço livre")
    Lfs = bloco_fspl(r, f, d)
    r.sec("3. Percurso — gases")
    AG = bloco_gases(r, f, el, v["rho"]) if v["usa_gas"] == "Sim" else 0.0
    if v["usa_gas"] != "Sim":
        r.texto("Atenuação gasosa desconsiderada.")
    hR, h0 = _hR(v)
    r.entrada("Latitude (chuva)", v["lat"], "°"); r.entrada("h_s", v["hs"], "km"); r.entrada("h_R", hR, "km")
    r.entrada("R_0,01", v["R001"], "mm/h"); r.entrada("τ", v["tau"], "°")
    if v["usa_chuva"] == "Sim":
        dch, Aps = bloco_chuva(r, f, el, v["lat"], v["hs"], hR, v["R001"], v["tau"], plist, h0=h0)
    else:
        r.sec("Atenuação por chuva — desconsiderada")
        dch, Aps = None, [0.0] * len(plist)
    AR = Aps[0]
    AC, AS = v["A_nuvem"], v["A_cint"]
    r.entrada("A_nuvens", AC, "dB"); r.entrada("A_cintilação", AS, "dB")
    r.sec("3. Percurso — combinação atmosférica e perdas adicionais")
    AT = lb.atenuacao_total_p618(AG, AR, AC, AS)
    r.passo("Combinação das fontes simultâneas (chuva e cintilação não têm pico simultâneo)",
            r"A_T = A_G + \sqrt{(A_R + A_C)^2 + A_S^2}",
            rf"A_T = {fm(AG, 3)} + \sqrt{{({fm(AR)} + {fm(AC)})^2 + {fm(AS)}^2}}", rf"A_T = {fm(AT)}\ \mathrm{{dB}}", "P.618 eq. (65)")
    # Ganho Rx (necessário para apontamento por erro angular)
    r.entrada("Receptor", rm)
    if rm.startswith("Estação") or rm.startswith("G + Tsys"):
        if v["D_rx"] > 0:
            r.entrada("D_rx", v["D_rx"], "m"); r.entrada("η_rx", v["eta_rx"])
    if v["ap_modo"].startswith("Erro"):
        Drx = v["D_tx"] if (rm.startswith("G/T") or v["D_rx"] <= 0) else v["D_rx"]
        th = lb.hpbw_deg(Drx, f)
        Lap = lb.perda_apontamento_db(v["ap_erro"], th)
        r.passo("Perda de apontamento (θ3dB da antena da estação)", r"L_{ap} = 12\left(\frac{\Delta\theta}{70\lambda/D_a}\right)^2",
                rf"L_{{ap}} = 12\left(\frac{{{fm(v['ap_erro'], 3)}}}{{{fm(th, 3)}}}\right)^2", rf"L_{{ap}} = {fm(Lap, 3)}\ \mathrm{{dB}}")
    else:
        Lap = v["ap_db"]
        r.passo("Perda de apontamento informada", None, None, rf"L_{{ap}} = {fm(Lap)}\ \mathrm{{dB}}")
    Lpol, Lout = v["l_pol"], v["l_outras"]
    Ltot = Lfs + AT + Lap + Lpol + Lout
    r.passo("Perdas totais", r"L_{total} = L_{fs} + A_T + L_{ap} + L_{pol} + L_{outras}",
            rf"L_{{total}} = {fm(Lfs)} + {fm(AT)} + {fm(Lap)} + {fm(Lpol)} + {fm(Lout)}", rf"L_{{total}} = {fm(Ltot)}\ \mathrm{{dB}}")
    tab += [("Perda em espaço livre", ft(-Lfs), "dB", "Eq. (15)"), ("Atenuação por gases", ft(-AG), "dB", "Eqs. (19)–(20)"),
            ("Atenuação por nuvens", ft(-AC), "dB", "P.840, estimativa"),
            (f"Atenuação por chuva (p = {ft(p, 3)}%)", ft(-AR), "dB", "P.618, 10 passos"),
            ("Cintilação", ft(-AS), "dB", "P.618 §2.4"), ("→ total atmosférico combinado", ft(-AT), "dB", "P.618 eq. (65)"),
            ("Erro de apontamento", ft(-Lap), "dB", "12(Δθ/θ3dB)²"), ("Descasamento de polarização", ft(-Lpol), "dB", "Eq. (7)"),
            ("Outras perdas", ft(-Lout), "dB", "premissa"), ("→ perdas totais", ft(-Ltot), "dB", "")]

    # 4. Receptor
    r.sec("4. Receptor")

    def receptor(A_meio, mostrar=True):
        rr = r if mostrar else Relatorio("tmp")
        if rm.startswith("G/T"):
            return None, None, v["gt"], None
        if v["D_rx"] > 0:
            G = bloco_ganho(rr, v["D_rx"], f, v["eta_rx"], "G_r")
        else:
            G = v["G_rx"]
            rr.passo("Ganho de recepção informado", None, None, rf"G_r = {fm(G)}\ \mathrm{{dBi}}")
        if rm.startswith("G + Tsys"):
            ts = v["tsys"]
            rr.passo("T_sys informada", None, None, rf"T_{{sys}} = {fm(ts, 1)}\ \mathrm{{K}}")
            tc = None
        else:
            tc = bloco_tceu(rr, A_meio, v["tmr"])
            TA = tc + v["tsolo"]
            rr.passo("Temperatura de antena", r"T_A = T_{ceu} + T_{solo}", rf"T_A = {fm(tc)} + {fm(v['tsolo'], 1)}",
                     rf"T_A = {fm(TA)}\ \mathrm{{K}}")
            Tl, Tp = lb.t_from_nf(v["nf_lna"]), lb.t_from_nf(v["nf_pos"])
            L = 10 ** (v["l_guia"] / 10)
            ts = lb.t_sistema(TA, v["l_guia"], v["tf"], Tl, v["g_lna"], Tp)
            rr.passo("Temperaturas dos estágios", r"T_{LNA} = (F_{LNA}-1)T_0,\quad T_{pos} = (F_{pos}-1)T_0",
                     rf"T_{{LNA}} = (10^{{{fm(v['nf_lna'])}/10}}-1)290,\ T_{{pos}} = (10^{{{fm(v['nf_pos'])}/10}}-1)290",
                     rf"T_{{LNA}} = {fm(Tl)}\ \mathrm{{K}},\ T_{{pos}} = {fm(Tp, 1)}\ \mathrm{{K}}", "Eq. (35)")
            rr.passo("Temperatura de sistema", r"T_{sys} = T_A + (L-1)T_f + L\left(T_{LNA} + \frac{T_{pos}}{G_{LNA}}\right)",
                     rf"T_{{sys}} = {fm(TA)} + ({fm(L, 4)}-1){fm(v['tf'], 0)} + {fm(L, 4)}\left({fm(Tl)} + \frac{{{fm(Tp, 1)}}}{{10^{{{fm(v['g_lna'], 1)}/10}}}}\right)",
                     rf"T_{{sys}} = {fm(ts)}\ \mathrm{{K}} = {fm(10 * math.log10(ts))}\ \mathrm{{dBK}}", "Eq. (38)")
        gt = lb.g_over_t(G, ts)
        rr.passo("Figura de mérito", r"G/T = G_r - 10\log_{10}T_{sys}", rf"G/T = {fm(G)} - 10\log_{{10}}({fm(ts)})",
                 rf"G/T = {fm(gt)}\ \mathrm{{dB/K}}", "Eq. (43)")
        return G, ts, gt, tc

    if rm.startswith("G/T"):
        Gr, ts, gt, tc = None, None, v["gt"], None
        r.entrada("G/T", gt, "dB/K")
        r.passo("G/T informado (p. ex., G/T do satélite no uplink)", None, None, rf"G/T = {fm(gt)}\ \mathrm{{dB/K}}")
    else:
        if rm.startswith("Estação"):
            for a, b, c in [("T_solo", v["tsolo"], "K"), ("T_mr", v["tmr"], "K"), ("Guia", v["l_guia"], "dB"),
                            ("F_LNA", v["nf_lna"], "dB"), ("G_LNA", v["g_lna"], "dB"), ("F pós-LNA", v["nf_pos"], "dB")]:
                r.entrada(a, b, c)
            r.texto(f"Durante o evento (p = {ft(p, 3)}%), o meio que atenua A_T = {ft(AT)} dB também emite:")
        else:
            r.entrada("T_sys", v["tsys"], "K")
        Gr, ts, gt, tc = receptor(AT)
        tab.append(("Ganho da antena Rx", ft(Gr, 1), "dBi", "Eq. (12)" if v["D_rx"] > 0 else "dado"))
        if tc is not None:
            tab.append(("T_céu durante o evento", ft(tc, 1), "K", "Eq. (42)"))
        tab.append(("T_sys", ft(ts, 1), "K", "Eq. (38)" if tc is not None else "dado"))
    tab += [("G/T", ft(gt, 1), "dB/K", "Eq. (43)"), ("−k", "+228,6", "dBW/K/Hz", "Eq. (30)")]

    # 5. Desempenho
    r.sec("5. Desempenho")
    cn0 = lb.cn0_db(eirp, Ltot, gt)
    r.passo("Densidade portadora/ruído", r"\frac{C}{N_0} = EIRP - L_{total} + G/T - k_{dB}",
            rf"\frac{{C}}{{N_0}} = {fp(eirp)} - {fm(Ltot)} + {fp(gt)} + 228{{,}}6", rf"C/N_0 = \mathbf{{{fm(cn0)}\ dBHz}}", "Eq. (44)")
    tab.append(("C/N0", ft(cn0, 1), "dBHz", "Eq. (44)"))
    impl, M = v["impl"], v["margem"]
    pm = v["perf_modo"]
    req_cn0 = None
    if pm.startswith("DVB"):
        Rs = v["Rs"] * 1e6
        r.entrada("R_s", v["Rs"], "Mbaud"); r.entrada("Roll-off", v["ro"]); r.entrada("Margem", M, "dB")
        r.entrada("Perda de implementação", impl, "dB")
        o = _bloco_desempenho(r, cn0, Rs, v["ro"], M, impl)
        tab += [(f"C/N em {ft(o['B'] / 1e6, 1)} MHz", ft(o["cn"], 1), "dB", "Eq. (45)"), ("Es/N0", ft(o["esn0"], 1), "dB", "Eq. (45)"),
                (f"MODCOD viável (margem {ft(M, 1)} dB)", o["mc"][0] if o["mc"] else "nenhum", "", "Tab. 7"),
                ("Taxa útil resultante", ft(o["Rb"] / 1e6, 1), "Mbit/s", "Rs × ηesp")]
        r.res("C/N", o["cn"], "dB"); r.res("Es/N0", o["esn0"], "dB")
        r.res("MODCOD", o["mc"][0] if o["mc"] else "nenhum"); r.res("Taxa útil", o["Rb"] / 1e6, "Mbit/s")
        alvo = v["modcod_alvo"]
        if alvo and alvo != "(automático)":
            mca = lb.modcod_por_nome(alvo)
            req_cn0 = mca[1] + 10 * math.log10(Rs) + impl + M
            r.passo(f"C/N0 exigido para {alvo} com margem", r"C/N_0|_{req} = E_s/N_0|_{req} + 10\log_{10}R_s + L_{impl} + M",
                    rf"C/N_0|_{{req}} = {fm(mca[1])} + {fm(10 * math.log10(Rs))} + {fm(impl)} + {fm(M)}",
                    rf"C/N_0|_{{req}} = {fm(req_cn0)}\ \mathrm{{dBHz}}")
    else:
        rb = v["rb"]
        r.entrada("R_b", rb, "bit/s"); r.entrada("Eb/N0 requerido", v["ebreq"], "dB")
        eb = cn0 - 10 * math.log10(rb) - impl
        r.passo("Eb/N0 disponível", r"\frac{E_b}{N_0} = \frac{C}{N_0} - 10\log_{10}R_b - L_{impl}",
                rf"\frac{{E_b}}{{N_0}} = {fm(cn0)} - 10\log_{{10}}({fm(rb, 0)}) - {fm(impl)}", rf"E_b/N_0 = {fm(eb)}\ \mathrm{{dB}}", "Eq. (45)")
        mg = eb - v["ebreq"]
        r.passo("Margem sobre o limiar", r"M = E_b/N_0 - E_b/N_0|_{req}", rf"M = {fm(eb)} - {fm(v['ebreq'])}",
                rf"M = \mathbf{{{fm(mg)}\ dB}}")
        rbmax = 10 ** ((cn0 - impl - v["ebreq"] - M) / 10)
        r.passo(f"Taxa máxima com margem de {ft(M)} dB", r"R_{b,max} = 10^{(C/N_0 - L_{impl} - E_b/N_0|_{req} - M)/10}",
                rf"R_{{b,max}} = 10^{{({fm(cn0)} - {fm(impl)} - {fm(v['ebreq'])} - {fm(M)})/10}}", rf"R_{{b,max}} = {fm(rbmax, 0)}\ \mathrm{{bit/s}}")
        tab += [("Eb/N0", ft(eb, 1), "dB", "Eq. (45)"), ("Eb/N0 requerido", ft(v["ebreq"], 1), "dB", "premissa"),
                ("Margem", ft(mg, 1), "dB", ""), (f"R_b máx. (margem {ft(M, 1)} dB)", ft(rbmax, 0), "bit/s", "")]
        r.res("Eb/N0", eb, "dB"); r.res("Margem", mg, "dB"); r.res("R_b máx.", rbmax, "bit/s", 0)
        req_cn0 = v["ebreq"] + 10 * math.log10(rb) + impl + M
    r.res("C/N0", cn0, "dBHz"); r.res("G/T", gt, "dB/K"); r.res("L_total", Ltot, "dB"); r.res("EIRP", eirp, "dBW")

    # Céu limpo
    if AR > 0 or AC > 0 or AS > 0:
        r.sec("6. Comparação com céu limpo (somente gases)")
        Ltot_c = Lfs + AG + Lap + Lpol + Lout
        if rm.startswith("Estação"):
            r.texto("Recalculando o receptor com A = A_G:")
            _, ts_c, gt_c, _ = receptor(AG, mostrar=True)
        else:
            gt_c = gt
        cn0_c = lb.cn0_db(eirp, Ltot_c, gt_c)
        r.passo("C/N0 com céu limpo", r"(C/N_0)_{limpo} = EIRP - (L_{fs} + A_G + L_{ap} + L_{pol} + L_{outras}) + G/T_{limpo} + 228{,}6",
                rf"(C/N_0)_{{limpo}} = {fp(eirp)} - {fm(Ltot_c)} + {fp(gt_c)} + 228{{,}}6", rf"C/N_0|_{{limpo}} = {fm(cn0_c)}\ \mathrm{{dBHz}}")
        datt, druido = AT - AG, gt_c - gt
        r.passo("Degradação no evento", r"\Delta = (A_T - A_G) + \Delta(G/T)", rf"\Delta = {fm(datt)} + {fm(druido)}",
                rf"\Delta = \mathbf{{{fm(cn0_c - cn0)}\ dB}}")
        tab += [("C/N0 com céu limpo", ft(cn0_c, 1), "dBHz", "comparação"),
                ("Degradação total no evento", ft(cn0_c - cn0, 1), "dB", f"{ft(datt, 1)} dB atenuação + {ft(druido, 1)} dB ruído")]
        r.res("C/N0 céu limpo", cn0_c, "dBHz"); r.res("Degradação no evento", cn0_c - cn0, "dB")
        if rm.startswith("Estação") and datt > 0:
            r.texto(f"Uma chuva que atenua {ft(datt, 1)} dB degrada {ft(cn0_c - cn0, 1)} dB de C/N0: "
                    f"{ft(100 * druido / (cn0_c - cn0), 0)}% do prejuízo vem do aquecimento do receptor.")

    # Dimensionamento de potência
    if req_cn0 is not None:
        r.sec("7. Dimensionamento: potência necessária para fechar o enlace")
        falta = req_cn0 - cn0
        r.passo("Déficit (positivo) ou sobra (negativo) de C/N0", r"\Delta P = C/N_0|_{req} - C/N_0",
                rf"\Delta P = {fm(req_cn0)} - {fm(cn0)}", rf"\Delta P = {fm(falta)}\ \mathrm{{dB}}")
        eirp_req = eirp + falta
        r.passo("EIRP necessária", r"EIRP_{req} = EIRP + \Delta P", rf"EIRP_{{req}} = {fp(eirp)} + {fp(falta)}",
                rf"EIRP_{{req}} = {fm(eirp_req)}\ \mathrm{{dBW}}")
        r.res("EIRP necessária", eirp_req, "dBW")
        if pt_dbw is not None:
            preq = pt_dbw + falta
            r.passo("Potência de HPA necessária", r"P_{t,req} = EIRP_{req} - G_t + L_{alim} + OBO",
                    rf"P_{{t,req}} = {fp(eirp_req)} - {fm(Gt)} + {fm(v['l_tx'])} + {fm(v['obo'])}",
                    rf"P_{{t,req}} = {fm(preq)}\ \mathrm{{dBW}} = {fm(10 ** (preq / 10), 2)}\ \mathrm{{W}}")
            r.res("P_t necessária", 10 ** (preq / 10), "W"); r.res("P_t necessária", preq, "dBW")
            tab.append(("HPA necessário", ft(10 ** (preq / 10), 1), "W", "dimensionamento"))

    # Varredura em p
    if len(plist) > 1 and v["usa_chuva"] == "Sim" and dch is not None:
        r.sec("8. Desempenho em função da porcentagem do ano")
        linhas = []
        for pp, A in zip(plist, Aps):
            ATp = lb.atenuacao_total_p618(AG, A, AC, AS)
            if rm.startswith("Estação"):
                _, _, gtp, _ = receptor(ATp, mostrar=False)
            else:
                gtp = gt
            c = lb.cn0_db(eirp, Lfs + ATp + Lap + Lpol + Lout, gtp)
            lin = [ft(pp, 3), ft(100 - pp, 3), ft(A), ft(ATp), ft(gtp), ft(c)]
            if pm.startswith("DVB"):
                es = c - 10 * math.log10(Rs) - impl
                mc = lb.escolhe_modcod(es, M)
                lin += [ft(es), mc[0] if mc else "—", ft(Rs * mc[2] / 1e6, 1) if mc else "0"]
            else:
                lin += [ft(c - 10 * math.log10(v["rb"]) - impl - v["ebreq"])]
            linhas.append(lin)
        cab = ["p [%]", "Disp. [%]", "A_chuva [dB]", "A_T [dB]", "G/T [dB/K]", "C/N0 [dBHz]"]
        cab += ["Es/N0 [dB]", "MODCOD", "Taxa [Mbit/s]"] if pm.startswith("DVB") else ["Margem [dB]"]
        r.tabela("Varredura em p (ACM)", cab, linhas)

    # Tabela canônica + cascata
    r.sec("Tabela de link budget (formato canônico)")
    r.tabela("Link budget", ["Item", "Valor", "Un.", "Origem"], [list(t) for t in tab])
    fig, ax = nova_fig(6.8, 3.8)
    etapas = [("EIRP", eirp), ("−L_fs", -Lfs), ("−A_T", -AT), ("−outras", -(Lap + Lpol + Lout)), ("+G/T", gt), ("+228,6", -lb.K_DB)]
    acc = 0
    for i, (n, val) in enumerate(etapas):
        base = acc if val >= 0 else acc + val
        ax.bar(i, abs(val), bottom=base, color=COR[0] if val >= 0 else COR[1], width=0.6)
        acc += val
        ax.annotate(ft(val, 1), (i, base + abs(val)), textcoords="offset points", xytext=(0, 3), ha="center", fontsize=8)
    ax.bar(len(etapas), acc, color=COR[2], width=0.6)
    ax.annotate(f"C/N0 = {ft(acc, 1)}", (len(etapas), acc), textcoords="offset points", xytext=(0, 3), ha="center", fontsize=8)
    ax.set_xticks(range(len(etapas) + 1), [n for n, _ in etapas] + ["C/N0"], fontsize=8)
    ax.axhline(0, color=TXT2, lw=0.8)
    ax.grid(axis="x", visible=False)
    _fin(fig, ax, "Link budget como soma acumulada", "", "dB / dBW / dBHz")
    r.figura(fig, "Azul: ganhos; laranja: perdas; verde: resultado.")
    if dch is not None and len(plist) >= 1:
        r.figura(fig_ccdf_chuva(dch, v["lat"], el, plist, Aps, f"Atenuação por chuva — {ft(f, 2)} GHz, ε = {ft(el, 1)}°"))
    return r


# ============================================================================
# Especificação dos formulários
# ============================================================================
def F(chave, rotulo, padrao="", tipo="f", opcoes=None, mostrar=None):
    return dict(chave=chave, rotulo=rotulo, padrao=padrao, tipo=tipo, opcoes=opcoes, mostrar=mostrar)


def H(rotulo, mostrar=None):
    return dict(chave=None, rotulo=rotulo, tipo="h", mostrar=mostrar)


MODO_H = ["hR informado", "h0 (isoterma 0 °C) → hR = h0 + 0,36"]
CHUVA_CAMPOS = [
    F("lat", "Latitude da estação φ [°]", "-15.8"),
    F("hs", "Altitude da estação h_s [km]", "1.10"),
    F("modo_h", "Altura de chuva", MODO_H[0], "c", MODO_H),
    F("hR", "h_R [km]", "4.60", mostrar=("modo_h", [MODO_H[0]])),
    F("h0", "h_0 [km]", "4.24", mostrar=("modo_h", [MODO_H[1]])),
    F("R001", "R_0,01 [mm/h]", "65"),
    F("tau", "Inclinação da polarização τ [°] (45 = circular, 0 = H, 90 = V)", "45"),
]
CADEIA_PADRAO = "perda; Guia; 0.4; 290\namp; LNB; 0.8; 55\namp; Receptor; 10; 0"
GEO_M = ["GEO (lat/lon)", "Órbita (h, ε)", "Distância direta"]
TX_M = ["EIRP direta", "Pt + antena parabólica", "Pt + ganho em dBi"]
RX_M = ["Estação (cadeia: céu, solo, guia, LNA)", "G + Tsys direto", "G/T direto"]
PERF_M = ["DVB-S2 (MODCOD)", "Eb/N0 requerido (Rb)"]
AP_M = ["Perda em dB", "Erro angular Δθ (antena da estação)"]
MODS = ["BPSK", "QPSK", "8PSK", "16PSK", "32PSK", "16QAM", "64QAM"]

CALCULADORAS = [
    dict(id="db", nome="1. Conversões em dB", func=calc_db, campos=[
        F("P_w", "Potência [W]", "400"), F("p_dbm", "Potência a converter [dBm]", "-115"),
        F("fator", "Fator linear de perda/ganho", "250"),
        F("lista", "Potências a somar [dBW] (separe por ;)", "-120; -123", "l")]),
    dict(id="ant", nome="2. Antena parabólica (G, θ3dB, Ae, apontamento)", func=calc_antena, campos=[
        F("D", "Diâmetro D_a [m]", "1.2"), F("f", "Frequência de recepção [GHz]", "12"),
        F("ftx", "Frequência de transmissão [GHz] (0 = não calcular)", "14"),
        F("eta", "Eficiência de abertura η", "0.65"), F("erro", "Erro de apontamento rms Δθ [°]", "0.15")]),
    dict(id="pol", nome="3. Polarização e ionosfera", func=calc_pol, campos=[
        F("modo", "Configuração", "Linear ↔ linear (ψ)", "c", ["Linear ↔ linear (ψ)", "Linear ↔ circular", "Circular ↔ circular"]),
        F("psi", "Desalinhamento ψ [°]", "30", mostrar=("modo", ["Linear ↔ linear (ψ)"])),
        F("f_mhz", "Frequência [MHz]", "437.5"), F("tec", "TEC [el/m²]", "1e18"),
        F("bav", "Campo magnético médio B_av [T]", "5e-5")]),
    dict(id="geo", nome="4. Geometria (elevação, distância, Doppler)", func=calc_geo, campos=[
        F("modo", "Tipo de órbita", GEO_M[0], "c", GEO_M[:2]),
        F("lat", "Latitude da estação [°]", "-3.7", mostrar=("modo", [GEO_M[0]])),
        F("lon_est", "Longitude da estação [°]", "-38.5", mostrar=("modo", [GEO_M[0]])),
        F("lon_sat", "Longitude do satélite [°]", "-70", mostrar=("modo", [GEO_M[0]])),
        F("h", "Altitude [km]", "550", mostrar=("modo", [GEO_M[1]])),
        F("el", "Elevação ε [°]", "10", mostrar=("modo", [GEO_M[1]])),
        F("el_min", "Elevação mínima operacional [°]", "10", mostrar=("modo", [GEO_M[1]])),
        F("f", "Frequência para Doppler [GHz]", "0.4375", mostrar=("modo", [GEO_M[1]]))]),
    dict(id="fspl", nome="5. Espaço livre, Friis e PFD", func=calc_fspl, campos=[
        F("f", "Frequência [GHz]", "12"), F("d", "Distância [km]", "36000"),
        F("pt", "Potência transmitida P_t [dBW]", "20"), F("gt", "Ganho Tx G_t [dBi]", "30"),
        F("gr", "Ganho Rx G_r [dBi]", "41.7"), F("bw", "Banda para PFD/4 kHz [MHz] (0 = não)", "36")]),
    dict(id="gas", nome="6. Atenuação por gases", func=calc_gases, campos=[
        F("f", "Frequência [GHz]", "30"), F("el", "Elevação ε [°]", "25"),
        F("rho", "Densidade de vapor ρ [g/m³]", "7.5"), F("ho", "h_o [km]", "6.0"), F("hw", "h_w [km]", "2.1")]),
    dict(id="p838", nome="7. Atenuação específica γR (P.838-3)", func=calc_p838, campos=[
        F("f", "Frequência [GHz]", "30"), F("el", "Elevação ε [°]", "25"),
        F("tau", "τ [°] (45 = circular, 0 = H, 90 = V)", "45"), F("R", "Taxa de chuva R [mm/h]", "50")]),
    dict(id="chuva", nome="8. Chuva — P.618 (10 passos)", func=calc_chuva, campos=[
        F("f", "Frequência [GHz]", "12"), F("el", "Elevação ε [°]", "40")] + CHUVA_CAMPOS + [
        F("p", "Porcentagens do ano p [%] (separe por ;)", "0.01; 0.1; 0.3; 1", "l"),
        F("margem", "Margem de chuva para estimar disponibilidade [dB] (0 = não)", "0")]),
    dict(id="div", nome="9. Diversidade de sítio (P.618)", func=calc_diversidade, campos=[
        F("f", "Frequência [GHz]", "29.5"), F("el", "Elevação ε [°]", "45")] + CHUVA_CAMPOS + [
        F("p", "Porcentagens do ano p [%]", "0.5; 0.1; 0.05", "l"),
        F("dsep", "Separação entre sítios [km]", "15"), F("psi", "Ângulo da linha de base ψ [°]", "90")]),
    dict(id="ktb", nome="10. Ruído térmico kTB e Planck", func=calc_kTB, campos=[
        F("T", "Temperatura T [K]", "290"), F("B", "Banda B [Hz]", "1e6"), F("f", "Frequência [GHz]", "30")]),
    dict(id="nf", nome="11. Figura de ruído × degradação real (Fgen)", func=calc_nf, campos=[
        F("nf", "NF de catálogo [dB]", "0.9"), F("ts", "T_s da fonte real [K]", "45"),
        F("snr", "SNR na entrada [dB]", "12"), F("alvo", "Degradação máxima admissível [dB] (0 = não)", "1.0")]),
    dict(id="cad", nome="12. Cadeia de recepção: Tsys e G/T", func=calc_cadeia, campos=[
        F("modo_ta", "Temperatura de antena", "Calcular (T_céu + T_solo)", "c", ["Calcular (T_céu + T_solo)", "T_A informada"]),
        F("A_ceu", "Atenuação do meio, céu limpo [dB]", "0.09", mostrar=("modo_ta", ["Calcular (T_céu + T_solo)"])),
        F("tsolo", "Captação do solo T_solo [K]", "25", mostrar=("modo_ta", ["Calcular (T_céu + T_solo)"])),
        F("tmr", "Temperatura média do meio T_mr [K]", "275", mostrar=("modo_ta", ["Calcular (T_céu + T_solo)"])),
        F("A_chuva", "Evento de chuva A_chuva [dB] (0 = não)", "6.0", mostrar=("modo_ta", ["Calcular (T_céu + T_solo)"])),
        F("TA", "T_A [K]", "60", mostrar=("modo_ta", ["T_A informada"])),
        F("cadeia", "Cadeia (uma linha por estágio, na ordem):\n  perda; nome; L[dB]; Tf[K]\n  amp; nome; F[dB]; G[dB]\n  te; nome; Te[K]; G[dB]",
          CADEIA_PADRAO, "m"),
        F("modo_g", "Ganho da antena", "Diâmetro e frequência", "c", ["Diâmetro e frequência", "Ganho em dBi"]),
        F("D", "Diâmetro [m]", "1.2", mostrar=("modo_g", ["Diâmetro e frequência"])),
        F("f", "Frequência [GHz]", "12", mostrar=("modo_g", ["Diâmetro e frequência"])),
        F("eta", "η", "0.65", mostrar=("modo_g", ["Diâmetro e frequência"])),
        F("G", "G [dBi]", "47.7", mostrar=("modo_g", ["Ganho em dBi"]))]),
    dict(id="conv", nome="13. Conversão de frequência e imagem", func=calc_conversao, campos=[
        F("f1", "Borda inferior da banda de RF [GHz]", "8.025"), F("f2", "Borda superior da banda de RF [GHz]", "8.4"),
        F("fif", "IF central [GHz]", "1.2125"), F("inj", "Injeção do LO", "Baixa (f_LO < f_RF)", "c", ["Baixa (f_LO < f_RF)", "Alta (f_LO > f_RF)"]),
        F("sigma", "Jitter de fase do LO σφ [° rms]", "4"), F("cn_list", "C/N para ruído de fase [dB] (;)", "14.28; 10.21", "l")]),
    dict(id="perf", nome="14. Desempenho: C/N0, Es/N0, MODCOD", func=calc_desempenho, campos=[
        F("eirp", "EIRP [dBW]", "48"), F("L", "Perdas totais [dB]", "208.5"), F("gt", "G/T [dB/K]", "18"),
        F("Rs", "Taxa de símbolos R_s [Mbaud]", "22.5"), F("ro", "Roll-off α", "0.20"),
        F("margem", "Margem sobre o limiar [dB]", "1.0"), F("impl", "Perda de implementação [dB]", "0"),
        F("rb", "Opcional: R_b para Eb/N0 [bit/s] (0 = não)", "0"), F("ebreq", "Eb/N0 requerido [dB]", "4.4")]),
    dict(id="mod", nome="15. Modulação digital, BER e codificação", func=calc_modulacao, campos=[
        F("mod", "Modulação (sem codificação)", "QPSK", "c", MODS), F("ebn0", "Eb/N0 [dB]", "10.5"),
        F("pb", "Pb alvo", "1e-6"), F("Rs", "R_s [Mbaud]", "27.5"), F("ro", "Roll-off", "0.20"),
        F("modcod", "MODCOD DVB-S2", "16APSK 3/4", "c", [m[0] for m in lb.MODCODS]),
        F("mod_unc", "Referência sem FEC (mesmo nº de pontos)", "16QAM", "c", MODS)]),
    dict(id="fm", nome="16. Modulação analógica (FM/AM)", func=calc_fm, campos=[
        F("fm", "Frequência moduladora f_m [MHz]", "4.2"), F("df", "Desvio de pico Δf [MHz]", "10.5"),
        F("cn", "C/N na banda de Carson [dB]", "14"), F("fade", "Desvanecimento por chuva [dB]", "5")]),
    dict(id="comb", nome="17. Combinação de C/N (uplink, downlink, IM, C/I)", func=calc_combina, campos=[
        F("itens", "Contribuições (nome = valor em dB; uma por linha)", "Uplink = 20\nDownlink = 14\nIntermodulação = 22", "m"),
        F("ganho", "Melhoria a testar em cada ramo [dB]", "3")]),
    dict(id="asi", nome="18. Interferência de satélite adjacente (S.465)", func=calc_asi, campos=[
        F("D", "Diâmetro [m]", "1.8"), F("f", "Frequência [GHz]", "12"), F("eta", "η", "0.65"),
        F("theta", "Espaçamento orbital θ [°]", "2"), F("n", "Número de vizinhos", "2"),
        F("deirp", "EIRP vizinho − desejado [dB]", "0"), F("cn", "C/N térmico [dB]", "12")]),
    dict(id="sfd", nome="19. EIRP de uplink pela SFD", func=calc_sfd, campos=[
        F("sfd", "SFD [dBW/m²]", "-90"), F("d", "Distância [km]", "37000"),
        F("latm", "Atenuação atmosférica [dB]", "0.5"), F("ibo", "Back-off de entrada IBO [dB]", "3")]),
    dict(id="lb", nome="20. LINK BUDGET COMPLETO (+ potência necessária)", func=calc_linkbudget, campos=[
        H("Premissas"),
        F("nome", "Nome do enlace", "Downlink DTH Ku — Brasília", "s"), F("f", "Frequência [GHz]", "11.7"),
        F("p", "p [% do ano] (1º = condição de projeto; demais = varredura)", "0.3; 1; 0.1", "l"),
        H("Geometria"),
        F("geo_modo", "Geometria", GEO_M[0], "c", GEO_M),
        F("lon_est", "Longitude da estação [°]", "-47.9", mostrar=("geo_modo", [GEO_M[0]])),
        F("lon_sat", "Longitude do satélite [°]", "-70", mostrar=("geo_modo", [GEO_M[0]])),
        F("h", "Altitude do satélite [km]", "35786", mostrar=("geo_modo", [GEO_M[1]])),
        F("d", "Distância [km]", "36000", mostrar=("geo_modo", [GEO_M[2]])),
        F("el", "Elevação ε [°]", "45", mostrar=("geo_modo", GEO_M[1:])),
        H("Transmissor"),
        F("tx_modo", "Transmissor", TX_M[0], "c", TX_M),
        F("eirp", "EIRP [dBW]", "51", mostrar=("tx_modo", [TX_M[0]])),
        F("pt_w", "Potência do HPA [W]", "100", mostrar=("tx_modo", TX_M[1:])),
        F("obo", "Back-off de saída OBO [dB]", "0", mostrar=("tx_modo", TX_M[1:])),
        F("l_tx", "Perdas de alimentação Tx [dB]", "1.0", mostrar=("tx_modo", TX_M[1:])),
        F("D_tx", "Diâmetro antena Tx [m]", "6.3", mostrar=("tx_modo", [TX_M[1]])),
        F("eta_tx", "η Tx", "0.68", mostrar=("tx_modo", [TX_M[1]])),
        F("Gt", "Ganho Tx [dBi]", "0", mostrar=("tx_modo", [TX_M[2]])),
        H("Atmosfera (localidade)"),
        F("usa_gas", "Incluir gases?", "Sim", "c", ["Sim", "Não"]),
        F("rho", "ρ vapor [g/m³]", "7.5", mostrar=("usa_gas", ["Sim"])),
        F("usa_chuva", "Incluir chuva (P.618)?", "Sim", "c", ["Sim", "Não"])] + [
        dict(c) for c in CHUVA_CAMPOS] + [
        F("A_nuvem", "Atenuação por nuvens [dB]", "0.5"), F("A_cint", "Cintilação [dB]", "0.3"),
        H("Perdas adicionais"),
        F("ap_modo", "Apontamento", AP_M[0], "c", AP_M),
        F("ap_db", "Perda de apontamento [dB]", "0.3", mostrar=("ap_modo", [AP_M[0]])),
        F("ap_erro", "Erro de apontamento Δθ [°]", "0.1", mostrar=("ap_modo", [AP_M[1]])),
        F("l_pol", "Descasamento de polarização [dB]", "0.2"), F("l_outras", "Outras perdas [dB]", "0"),
        H("Receptor"),
        F("rx_modo", "Receptor", RX_M[0], "c", RX_M),
        F("D_rx", "Diâmetro antena Rx [m] (0 = usar ganho em dBi)", "0.90", mostrar=("rx_modo", RX_M[:2])),
        F("eta_rx", "η Rx", "0.65", mostrar=("rx_modo", RX_M[:2])),
        F("G_rx", "Ganho Rx [dBi] (se D = 0)", "15", mostrar=("rx_modo", RX_M[:2])),
        F("tsolo", "T_solo [K]", "30", mostrar=("rx_modo", [RX_M[0]])),
        F("tmr", "T_mr [K]", "275", mostrar=("rx_modo", [RX_M[0]])),
        F("l_guia", "Guia/alimentador antes do LNA [dB]", "0.3", mostrar=("rx_modo", [RX_M[0]])),
        F("tf", "Temperatura física da guia [K]", "290", mostrar=("rx_modo", [RX_M[0]])),
        F("nf_lna", "F do LNA/LNB [dB]", "0.8", mostrar=("rx_modo", [RX_M[0]])),
        F("g_lna", "G do LNA/LNB [dB]", "55", mostrar=("rx_modo", [RX_M[0]])),
        F("nf_pos", "F do receptor pós-LNA [dB]", "10", mostrar=("rx_modo", [RX_M[0]])),
        F("tsys", "T_sys [K]", "350", mostrar=("rx_modo", [RX_M[1]])),
        F("gt", "G/T [dB/K]", "18", mostrar=("rx_modo", [RX_M[2]])),
        H("Desempenho"),
        F("perf_modo", "Critério", PERF_M[0], "c", PERF_M),
        F("Rs", "R_s [Mbaud]", "30", mostrar=("perf_modo", [PERF_M[0]])),
        F("ro", "Roll-off", "0.20", mostrar=("perf_modo", [PERF_M[0]])),
        F("modcod_alvo", "MODCOD alvo p/ dimensionar potência", "(automático)", "c",
          ["(automático)"] + [m[0] for m in lb.MODCODS], mostrar=("perf_modo", [PERF_M[0]])),
        F("rb", "R_b [bit/s]", "9600", mostrar=("perf_modo", [PERF_M[1]])),
        F("ebreq", "Eb/N0 requerido [dB]", "4.4", mostrar=("perf_modo", [PERF_M[1]])),
        F("margem", "Margem sobre o limiar [dB]", "1.0"), F("impl", "Perda de implementação [dB]", "0")]),
]

# Exemplos prontos (preenchem o formulário do link budget)
EXEMPLOS_LB = {
    "Tab. 4 — DTH Ku em Brasília": {},
    "Caso A — CubeSat UHF (10°)": dict(
        nome="Caso A — CubeSat 437,5 MHz, ε = 10°", f="0.4375", p="1", geo_modo=GEO_M[1], h="550", el="10",
        tx_modo=TX_M[2], pt_w="1", obo="0", l_tx="0.5", Gt="0", usa_chuva="Não", A_nuvem="0", A_cint="0",
        ap_modo=AP_M[0], ap_db="0", l_pol="0", rx_modo=RX_M[1], D_rx="0", G_rx="15", tsys="350",
        perf_modo=PERF_M[1], rb="9600", ebreq="4.4", margem="3", impl="0"),
    "Caso B — Escolas Ka 19,7 GHz": dict(
        nome="Caso B — proposta Ka", f="19.7", p="0.3; 1; 0.1", geo_modo=GEO_M[1], h="35786", el="60",
        tx_modo=TX_M[0], eirp="56", A_nuvem="0", A_cint="0", ap_modo=AP_M[0], ap_db="0.5", l_pol="0",
        rx_modo=RX_M[0], D_rx="0.74", eta_rx="0.65", tsolo="30", l_guia="0.3", nf_lna="1.2", g_lna="55", nf_pos="10",
        perf_modo=PERF_M[0], Rs="20", ro="0.20", margem="1"),
    "Caso B — Escolas Ku 11,9 GHz": dict(
        nome="Caso B — proposta Ku", f="11.9", p="0.3; 1; 0.1", geo_modo=GEO_M[1], h="35786", el="60",
        tx_modo=TX_M[0], eirp="50", A_nuvem="0", A_cint="0", ap_modo=AP_M[0], ap_db="0.5", l_pol="0",
        rx_modo=RX_M[0], D_rx="1.2", eta_rx="0.65", tsolo="30", l_guia="0.3", nf_lna="1.2", g_lna="55", nf_pos="10",
        perf_modo=PERF_M[0], Rs="20", ro="0.20", margem="1"),
    "Caso C — Feeder Ka 29,5 GHz (uplink)": dict(
        nome="Caso C — feeder link uplink", f="29.5", p="0.05; 0.5; 0.1", geo_modo=GEO_M[1], h="35786", el="45",
        tx_modo=TX_M[1], pt_w="100", obo="0", l_tx="1.0", D_tx="6.3", eta_tx="0.68", A_nuvem="0", A_cint="0",
        ap_modo=AP_M[0], ap_db="0.5", l_pol="0", rx_modo=RX_M[2], gt="18", perf_modo=PERF_M[0], Rs="250", ro="0.20",
        modcod_alvo="QPSK 1/2", margem="0", impl="0"),
}


# ============================================================================
# Conversão de entradas
# ============================================================================
def num(s):
    s = str(s).strip().replace(" ", "")
    if "," in s and "." not in s:
        s = s.replace(",", ".")
    return float(s)


def lista(s):
    s = str(s).strip()
    if ";" in s:
        partes = s.split(";")
    elif "." in s and "," in s:
        partes = s.split(",")
    else:
        partes = s.split()
    out = [num(p) for p in partes if p.strip()]
    if not out:
        raise ValueError("lista vazia")
    return out


def visivel(campo, raw):
    m = campo.get("mostrar")
    return True if not m else raw.get(m[0]) in m[1]


def converter(calc, raw):
    v, erros = {}, []
    for c in calc["campos"]:
        k = c["chave"]
        if k is None:
            continue
        if not visivel(c, raw):
            s = raw.get(k, c["padrao"])
            try:
                v[k] = num(s) if c["tipo"] == "f" else (lista(s) if c["tipo"] == "l" else s)
            except Exception:
                v[k] = 0.0
            continue
        s = raw.get(k, c["padrao"])
        try:
            if c["tipo"] == "f":
                v[k] = num(s)
            elif c["tipo"] == "l":
                v[k] = lista(s)
            elif c["tipo"] == "m":
                v[k] = _multilinha(calc["id"], k, s)
            else:
                v[k] = str(s)
        except Exception as e:
            erros.append(f"• {c['rotulo'].splitlines()[0]}: valor inválido ({s!r})")
    if erros:
        raise ValueError("Corrija os campos:\n" + "\n".join(erros))
    return v


def _multilinha(cid, k, s):
    linhas = [l.strip() for l in str(s).splitlines() if l.strip() and not l.strip().startswith("#")]
    if k == "cadeia":
        out = []
        for l in linhas:
            p = [x.strip() for x in l.split(";")]
            tipo = p[0].lower()
            if tipo not in ("perda", "amp", "te") or len(p) != 4:
                raise ValueError(l)
            out.append((tipo, p[1], num(p[2]), num(p[3])))
        if not out:
            raise ValueError("cadeia vazia")
        return out
    if k == "itens":
        out = []
        for l in linhas:
            n, _, x = l.partition("=")
            out.append((n.strip(), num(x)))
        if not out:
            raise ValueError("vazio")
        return out
    return linhas


def executar(calc, raw):
    v = converter(calc, raw)
    return calc["func"](v)


# ============================================================================
# PDF
# ============================================================================
def _registrar_fontes():
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    import os
    base = os.path.join(matplotlib.get_data_path(), "fonts", "ttf")
    try:
        pdfmetrics.getFont("DejaVu")
    except KeyError:
        pdfmetrics.registerFont(TTFont("DejaVu", os.path.join(base, "DejaVuSans.ttf")))
        pdfmetrics.registerFont(TTFont("DejaVu-B", os.path.join(base, "DejaVuSans-Bold.ttf")))
        from reportlab.lib.fonts import addMapping
        addMapping("DejaVu", 0, 0, "DejaVu"); addMapping("DejaVu", 1, 0, "DejaVu-B")
        addMapping("DejaVu", 0, 1, "DejaVu"); addMapping("DejaVu", 1, 1, "DejaVu-B")


def _esc(t):
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def gerar_pdf(relatorios, caminho):
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import cm
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image,
                                    PageBreak, KeepTogether)
    from PIL import Image as PILImage

    _registrar_fontes()
    st = {
        "t": ParagraphStyle("t", fontName="DejaVu-B", fontSize=16, leading=20, spaceAfter=4, textColor=colors.HexColor(TXT)),
        "d": ParagraphStyle("d", fontName="DejaVu", fontSize=9, leading=12, textColor=colors.HexColor(TXT2), spaceAfter=8),
        "h": ParagraphStyle("h", fontName="DejaVu-B", fontSize=12, leading=15, spaceBefore=10, spaceAfter=4,
                            textColor=colors.HexColor("#1c5cab")),
        "p": ParagraphStyle("p", fontName="DejaVu-B", fontSize=9.5, leading=12, spaceBefore=6, textColor=colors.HexColor(TXT)),
        "n": ParagraphStyle("n", fontName="DejaVu", fontSize=9, leading=12, textColor=colors.HexColor(TXT)),
        "c": ParagraphStyle("c", fontName="DejaVu", fontSize=8, leading=10, textColor=colors.HexColor(TXT)),
        "a": ParagraphStyle("a", fontName="DejaVu", fontSize=9, leading=12, textColor=colors.HexColor("#8a3b12")),
    }
    W = A4[0] - 3.6 * cm

    def img(png, dpi, maxw=W, escala=1.0):
        im = PILImage.open(io.BytesIO(png))
        w, h = im.size
        wpt, hpt = w * 72 / dpi * escala, h * 72 / dpi * escala
        if wpt > maxw:
            hpt *= maxw / wpt
            wpt = maxw
        i = Image(io.BytesIO(png), width=wpt, height=hpt)
        i.hAlign = "LEFT"
        return i

    def tabela(cab, linhas, larg=None):
        dados = [[Paragraph(f"<b>{_esc(c)}</b>", st["c"]) for c in cab]] + \
                [[Paragraph(_esc(x), st["c"]) for x in l] for l in linhas]
        t = Table(dados, colWidths=larg, repeatRows=1, hAlign="LEFT")
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e9f1fc")),
            ("LINEBELOW", (0, 0), (-1, 0), 0.8, colors.HexColor("#2a78d6")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f6f6f4")]),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ]))
        return t

    story = []
    for n_rel, r in enumerate(relatorios):
        if n_rel:
            story.append(PageBreak())
        story.append(Paragraph(_esc(r.titulo), st["t"]))
        story.append(Paragraph(_esc(r.descricao) + f" — gerado em {r.data:%d/%m/%Y %H:%M}", st["d"]))
        if r.resumo:
            story.append(Paragraph("Resultados principais", st["h"]))
            story.append(tabela(["Grandeza", "Valor", "Unidade"], r.resumo, [W * 0.5, W * 0.3, W * 0.2]))
        if r.avisos:
            story.append(Spacer(1, 6))
            for a in r.avisos:
                story.append(Paragraph("⚠ " + _esc(a), st["a"]))
        story.append(Paragraph("Dados de entrada", st["h"]))
        story.append(tabela(["Parâmetro", "Valor", "Unidade"], r.entradas, [W * 0.5, W * 0.3, W * 0.2]))
        story.append(Paragraph("Memória de cálculo", st["h"]))
        for s in r.secoes:
            story.append(Paragraph(_esc(s["titulo"]), st["h"]))
            for tipo, it in s["itens"]:
                if tipo == "passo":
                    bloco = [Paragraph(_esc(it["titulo"]) + (f"  <font color='{TXT2}' size=8>[{_esc(it['ref'])}]</font>" if it["ref"] else ""), st["p"])]
                    for k in ("simb", "num", "res"):
                        if it[k]:
                            png = render_eq(it[k], 11, 220)
                            if png:
                                bloco.append(Spacer(1, 3))
                                bloco.append(img(png, 220))
                            else:
                                bloco.append(Paragraph(_esc(it[k]), st["n"]))
                    story.append(KeepTogether(bloco))
                elif tipo == "texto":
                    story.append(Paragraph(_esc(it), st["n"]))
                elif tipo == "tabela":
                    story.append(Paragraph(_esc(it["titulo"]), st["p"]))
                    story.append(tabela(it["cab"], it["linhas"]))
                elif tipo == "figura":
                    story.append(Spacer(1, 4))
                    story.append(img(it["png"], 160, escala=0.85))
                    if it["legenda"]:
                        story.append(Paragraph(_esc(it["legenda"]), st["d"]))

    def rodape(c, doc):
        c.saveState()
        c.setFont("DejaVu", 7.5)
        c.setFillColor(colors.HexColor(TXT2))
        c.drawString(1.8 * cm, 1.1 * cm, "FGA0300 — Telecomunicações Espaciais · Calculadora de enlaces (ITU-R P.618/P.838/P.676)")
        c.drawRightString(A4[0] - 1.8 * cm, 1.1 * cm, f"Página {doc.page}")
        c.restoreState()

    doc = SimpleDocTemplate(caminho, pagesize=A4, leftMargin=1.8 * cm, rightMargin=1.8 * cm,
                            topMargin=1.6 * cm, bottomMargin=1.8 * cm, title="Relatório de enlace")
    doc.build(story, onFirstPage=rodape, onLaterPages=rodape)
    return caminho

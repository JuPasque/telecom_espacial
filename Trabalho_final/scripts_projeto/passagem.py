"""Link budget ao longo da passagem das 10h usando as funções do linkbudget.py."""
import sys, os, json, math, datetime as dt
ENL = r"c:\Users\jupas\OneDrive - unb.br\Faculdade UnB (FGA)\8° Semestre\TELECOM\Trabalho_final\enlace"
FIG = r"c:\Users\jupas\OneDrive - unb.br\Faculdade UnB (FGA)\8° Semestre\TELECOM\Trabalho_final\Latex\Fotos"
sys.path.insert(0, ENL)
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import linkbudget as lb

o = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "orbita.json")))
S = o["serie"]
BRT = dt.timedelta(hours=-3)
t = [dt.datetime.fromisoformat(s["t"]) + BRT for s in S]
el = np.array([s["el"] for s in S]); d = np.array([s["d"] for s in S]); rdot = np.array([s["rdot"] for s in S])

LAT, HS, HR, R001, TAU, P = -15.99, 1.10, 4.60, 65, 45, 0.1


def enlace(f, el_, d_, eirp, Gr_D=None, eta=0.55, Gr=None, tsys_fix=None, rb=2e6, ebreq=4.4, impl=1.0, Dst=1.2):
    Lfs = lb.fspl_db(f, d_)
    AG = lb.atenuacao_gasosa_slant(f, el_, 12)
    AR = lb.atenuacao_chuva_p618(f, el_, LAT, HS, HR, R001, P, TAU)
    AT = lb.atenuacao_total_p618(AG, AR, 0.1, 0.3)
    Lap = lb.perda_apontamento_db(0.5, lb.hpbw_deg(Dst, f))
    Ltot = Lfs + AT + Lap + 0.3 + 1.0
    if tsys_fix is None:
        G = lb.ganho_parabolica_db(Gr_D, f, eta)
        TA = lb.t_ceu(AT) + 30
        ts = lb.t_sistema(TA, 0.2, 290, lb.t_from_nf(0.7), 30, lb.t_from_nf(8))
    else:
        G, ts = Gr, tsys_fix
    gt = lb.g_over_t(G, ts)
    cn0 = lb.cn0_db(eirp, Ltot, gt)
    eb = cn0 - 10 * math.log10(rb) - impl
    rbmax = 10 ** ((cn0 - impl - ebreq - 3) / 10)
    return dict(cn0=cn0, eb=eb, M=eb - ebreq, rbmax=rbmax, Lfs=Lfs, AT=AT, gt=gt)


mask = el >= 5
down = [enlace(2.25, e, x, 5.0, Gr_D=1.2) if m else None for e, x, m in zip(el, d, mask)]
eirp_up = 10 * math.log10(5) - 1.5 + lb.ganho_parabolica_db(1.2, 2.075, 0.55)
up = [enlace(2.075, e, x, eirp_up, Gr=0.0, tsys_fix=600, rb=64e3) if m else None for e, x, m in zip(el, d, mask)]
Mdown = np.array([q["M"] if q else np.nan for q in down])
Mup = np.array([q["M"] if q else np.nan for q in up])
fd = -rdot * 1e3 * 2.25e9 / lb.C0 / 1e3  # kHz

# volumes
m10 = el >= 10
dur10 = m10.sum()  # s (passo 1 s)
vol_fix = 2e6 * dur10 / 8 / 1e6
rbm = np.array([q["rbmax"] if q else 0 for q in down])
vol_acm = np.sum(rbm[m10]) / 8 / 1e6
i10 = np.where(m10)[0]
res = dict(dur10_s=int(dur10), vol_fix_MB=vol_fix, vol_acm_MB=vol_acm,
           Mdown_min=float(np.nanmin(Mdown[m10])), Mdown_max=float(np.nanmax(Mdown)),
           Mup_min=float(np.nanmin(Mup[m10])), Mup_max=float(np.nanmax(Mup)),
           fd_max_kHz=float(np.max(np.abs(fd))), fd_rate_max_Hz_s=float(np.max(np.abs(np.diff(fd))) * 1e3),
           d_min=float(d.min()), d_10=float(d[i10[0]]),
           aos10=(t[i10[0]]).strftime("%H:%M:%S"), los10=(t[i10[-1]]).strftime("%H:%M:%S"),
           aos=t[0].strftime("%H:%M:%S"), los=t[-1].strftime("%H:%M:%S"),
           az_aos=S[0]["az"], az_los=S[-1]["az"],
           cn0_10=down[i10[0]]["cn0"], cn0_90=max(q["cn0"] for q in down if q))
print(json.dumps(res, indent=1))
json.dump(res, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "passagem.json"), "w"), indent=1)

# ---------------- figuras
AZUL, LAR, TX1, TX2, GR = "#257de0", "#f47230", "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.size": 9, "axes.edgecolor": TX2, "axes.labelcolor": TX1, "xtick.color": TX2,
                     "ytick.color": TX2, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": GR, "grid.linewidth": 0.8, "axes.axisbelow": True})
fmt = mdates.DateFormatter("%H:%M")
t10a, t10b = t[i10[0]], t[i10[-1]]


def base(ax, titulo, yl):
    ax.set_title(titulo, loc="left", fontsize=10, color=TX1)
    ax.set_ylabel(yl, color=TX2)
    ax.xaxis.set_major_formatter(fmt)
    ax.axvspan(t10a, t10b, color="#f2f2f2", zorder=0, lw=0)


fig, axs = plt.subplots(2, 2, figsize=(7.2, 5.2), sharex=True)
ax = axs[0, 0]; base(ax, "Elevação", "ε [°]")
ax.plot(t, el, color=AZUL, lw=2); ax.axhline(10, color=TX2, lw=1, ls="--")
ax.annotate("ε = 10°", (t[5], 10), xytext=(0, 4), textcoords="offset points", fontsize=8, color=TX2)
ax = axs[0, 1]; base(ax, "Distância inclinada", "d [km]")
ax.plot(t, d, color=AZUL, lw=2)
ax = axs[1, 0]; base(ax, "Desvio Doppler em 2,25 GHz", "f_d [kHz]")
ax.plot(t, fd, color=AZUL, lw=2); ax.axhline(0, color=TX2, lw=0.8)
ax = axs[1, 1]; base(ax, "Azimute", "az [°]")
az = np.array([s["az"] for s in S]); az_plot = np.where(el > 89.5, np.nan, az)
ax.plot(t, az_plot, color=AZUL, lw=2)
for a in axs[1]:
    a.set_xlabel("Hora local (BRT), 25/12/2026", color=TX2)
fig.tight_layout()
fig.savefig(os.path.join(FIG, "passagem_geometria.png"), dpi=200)

fig, ax = plt.subplots(figsize=(7.2, 3.6))
base(ax, "Margem sobre o limiar de Eb/N0 ao longo da passagem", "Margem [dB]")
ax.plot(t, Mdown, color=AZUL, lw=2, label="Downlink 2,25 GHz, 2 Mbit/s")
ax.plot(t, Mup, color=LAR, lw=2, label="Uplink 2,075 GHz, 64 kbit/s")
ax.axhline(3, color=TX2, lw=1, ls="--")
ax.annotate("margem exigida = 3 dB", (t[2], 3), xytext=(0, 4), textcoords="offset points", fontsize=8, color=TX2)
k = int(np.nanargmax(Mdown))
ax.annotate(f"{Mdown[k]:.1f} dB".replace(".", ","), (t[k], Mdown[k]), xytext=(6, -12), textcoords="offset points", fontsize=8, color=TX1)
for j in (i10[0], i10[-1]):
    ax.scatter([t[j]], [Mdown[j]], s=28, color=AZUL, edgecolor="white", lw=1.5, zorder=3)
    ax.annotate(f"ε = 10°: {Mdown[j]:.1f} dB".replace(".", ","), (t[j], Mdown[j]), xytext=(6 if j == i10[0] else -78, 8), textcoords="offset points", fontsize=8, color=TX1)
ax.legend(frameon=False, loc="upper left", fontsize=8)
ax.set_xlabel("Hora local (BRT), 25/12/2026", color=TX2)
fig.tight_layout()
fig.savefig(os.path.join(FIG, "passagem_margem.png"), dpi=200)
print("figuras ok")

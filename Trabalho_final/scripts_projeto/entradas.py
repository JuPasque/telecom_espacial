"""Entradas do projeto (valores digitados nos formulários do app_enlace.py)."""

COMUM_CHUVA = dict(lat="-15.99", hs="1.10", modo_h="hR informado", hR="4.60", R001="65", tau="45")

DOWN = dict(
    nome="Downlink banda S — CubeSat → FCTE",
    f="2.25", p="0.1; 1; 0.01",
    geo_modo="Órbita (h, ε)", h="550", el="10",
    tx_modo="Pt + ganho em dBi", pt_w="1", obo="0", l_tx="1.0", Gt="6",
    usa_gas="Sim", rho="12", usa_chuva="Sim", **COMUM_CHUVA,
    A_nuvem="0.1", A_cint="0.3",
    ap_modo="Erro angular Δθ (antena da estação)", ap_erro="0.5",
    l_pol="0.3", l_outras="1.0",
    rx_modo="Estação (cadeia: céu, solo, guia, LNA)", D_rx="1.2", eta_rx="0.55",
    tsolo="30", tmr="275", l_guia="0.2", tf="290", nf_lna="0.7", g_lna="30", nf_pos="8",
    perf_modo="Eb/N0 requerido (Rb)", rb="2e6", ebreq="4.4", margem="3", impl="1",
)

DOWN_ZEN = dict(DOWN, nome="Downlink banda S — culminação às 10h (ε = 90°)", el="90")

UP = dict(
    nome="Uplink banda S — FCTE → CubeSat (telecomando)",
    f="2.075", p="0.1; 1; 0.01",
    geo_modo="Órbita (h, ε)", h="550", el="10",
    tx_modo="Pt + antena parabólica", pt_w="5", obo="0", l_tx="1.5", D_tx="1.2", eta_tx="0.55",
    usa_gas="Sim", rho="12", usa_chuva="Sim", **COMUM_CHUVA,
    A_nuvem="0.1", A_cint="0.3",
    ap_modo="Erro angular Δθ (antena da estação)", ap_erro="0.5",
    l_pol="0.3", l_outras="1.0",
    rx_modo="G + Tsys direto", D_rx="0", eta_rx="0.55", G_rx="0", tsys="600",
    perf_modo="Eb/N0 requerido (Rb)", rb="64000", ebreq="4.4", margem="3", impl="1",
)

GEO = dict(modo="Órbita (h, ε)", h="550", el="10", el_min="10", f="2.25")
ANT = dict(D="1.2", f="2.25", ftx="2.075", eta="0.55", erro="0.5")
POL = dict(modo="Circular ↔ circular", psi="0", f_mhz="2250", tec="1e18", bav="5e-5")
CHUVA = dict(f="2.25", el="10", **COMUM_CHUVA, p="0.01; 0.1; 1", margem="0")
CADEIA = dict(modo_ta="Calcular (T_céu + T_solo)", A_ceu="0.3", tsolo="30", tmr="275", A_chuva="0",
              cadeia="perda; Cabo antena-LNA; 0.2; 290\namp; LNA banda S; 0.7; 30\namp; Receptor SDR; 8; 0",
              modo_g="Diâmetro e frequência", D="1.2", f="2.25", eta="0.55")
FSPL_10 = dict(f="2.25", d="1806.8", pt="-1", gt="6", gr="0", bw="2.7")
FSPL_90 = dict(f="2.25", d="550.5", pt="-1", gt="6", gr="0", bw="2.7")

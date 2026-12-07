"""Abre o app_enlace.py, preenche as calculadoras com as entradas do projeto,
calcula e salva capturas de tela da janela."""
import ctypes, os, sys, time
from ctypes import wintypes

ENL = r"c:\Users\jupas\OneDrive - unb.br\Faculdade UnB (FGA)\8° Semestre\TELECOM\Trabalho_final\enlace"
OUT = r"c:\Users\jupas\OneDrive - unb.br\Faculdade UnB (FGA)\8° Semestre\TELECOM\Trabalho_final\Latex\Fotos\software"
os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, ENL)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass
from PIL import ImageGrab
import app_enlace as A
import calculos as C
import entradas as E

app = A.App()
app.auto_pdf.set(False)
app.geometry("1366x728+0+0")
app.attributes("-topmost", True)


def sashes():
    app.pw.sashpos(0, 215)
    app.pw.sashpos(1, 215 + 420)


app._sashes = sashes
calc = {c["id"]: c for c in C.CALCULADORAS}


def grab(nome):
    app.update(); time.sleep(0.6); app.update()
    hwnd = int(app.wm_frame(), 16)
    r = wintypes.RECT()
    ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(r))
    img = ImageGrab.grab(bbox=(max(r.left, 0), max(r.top, 0), min(r.right, 1366), min(r.bottom, 768)))
    img.save(os.path.join(OUT, nome + ".png"))
    print("salvo", nome)


def prepara(cid, vals):
    app.lista.selection_set(cid)
    app.lista.see(cid)
    app.update()
    app._seleciona()
    base = {c["chave"]: c["padrao"] for c in calc[cid]["campos"] if c["chave"]}
    base.update(vals)
    app.valores[cid] = base
    app._montar_form()
    app.update()
    app.calcular()
    app.update()
    sashes()


def aba(i):
    app.nb.select(i)
    app.update()


def rola_mem(texto, ocorrencia=1):
    t = app.txt
    idx = "1.0"
    for _ in range(ocorrencia):
        idx = t.search(texto, idx if idx == "1.0" else idx + "+1c", stopindex="end")
        if not idx:
            print("não achou", texto); return
    t.yview(idx)


def rola_form(frac):
    app.form.canvas.yview_moveto(frac)


roteiro = []


def passo(f):
    roteiro.append(f)
    return f


def run():
    # 1. Geometria
    prepara("geo", E.GEO); aba(0); grab("01_geo_resultados")
    aba(2); grab("02_geo_grafico")
    # 2. Antena
    prepara("ant", E.ANT); aba(0); grab("03_antena_resultados")
    # 3. Polarização/ionosfera
    prepara("pol", E.POL); aba(0); grab("04_pol_resultados")
    # 4. Chuva
    prepara("chuva", E.CHUVA); aba(0); grab("05_chuva_resultados")
    aba(1); rola_mem("Passo 9"); grab("06_chuva_memoria")
    # 5. Cadeia
    prepara("cad", E.CADEIA); aba(0); grab("07_cadeia_resultados")
    aba(2); grab("08_cadeia_grafico")
    # 6. PFD
    prepara("fspl", E.FSPL_10); aba(0); grab("09_pfd_10graus")
    prepara("fspl", E.FSPL_90); aba(0); grab("10_pfd_90graus")
    # 7. Link budget downlink 10 graus
    prepara("lb", E.DOWN); aba(0); grab("11_lb_down10_resultados")
    rola_form(0.42); grab("12_lb_down10_form_meio")
    rola_form(1.0); grab("13_lb_down10_form_fim")
    rola_form(0.0)
    aba(1); rola_mem("4. Receptor"); grab("14_lb_down10_mem_receptor")
    rola_mem("5. Desempenho"); grab("15_lb_down10_mem_desempenho")
    rola_mem("Tabela de link budget"); grab("16_lb_down10_tabela")
    aba(2); grab("17_lb_down10_grafico")
    # 8. Downlink no zênite
    prepara("lb", E.DOWN_ZEN); aba(0); grab("18_lb_down90_resultados")
    aba(1); rola_mem("Tabela de link budget"); grab("19_lb_down90_tabela")
    # 9. Uplink
    prepara("lb", E.UP); aba(0); grab("20_lb_up_resultados")
    aba(1); rola_mem("Tabela de link budget"); grab("21_lb_up_tabela")
    # PDF da sessão (memória de cálculo completa)
    pdf = os.path.join(ENL, "relatorios", "memoria_calculo_projeto_cubesat.pdf")
    os.makedirs(os.path.dirname(pdf), exist_ok=True)
    C.gerar_pdf(app.sessao, pdf)
    print("PDF", pdf)
    app.destroy()


app.after(800, run)
app.mainloop()

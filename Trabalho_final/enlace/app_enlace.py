"""
app_enlace.py — Interface gráfica da calculadora de enlaces (FGA0300, Módulo 3)

Execute este arquivo no VS Code (Run Python File) ou no terminal:
    python app_enlace.py

Dependências: numpy, matplotlib, reportlab  (pip install numpy matplotlib reportlab)
Os arquivos linkbudget.py e calculos.py devem estar na mesma pasta.
"""
import base64
import datetime as dt
import os
import subprocess
import sys
import traceback
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import calculos as C  # noqa: E402

PASTA_PDF = os.path.join(os.path.dirname(os.path.abspath(__file__)), "relatorios")
AZUL, TXT, TXT2, FUNDO = "#1c5cab", "#0b0b0b", "#52514e", "#fcfcfb"


def abrir_arquivo(caminho):
    try:
        if sys.platform.startswith("win"):
            os.startfile(caminho)  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", caminho])
        else:
            subprocess.Popen(["xdg-open", caminho])
    except Exception as e:
        messagebox.showerror("Erro", f"Não foi possível abrir o arquivo:\n{e}")


class FormScroll(ttk.Frame):
    """Frame rolável para o formulário."""

    def __init__(self, master):
        super().__init__(master)
        self.canvas = tk.Canvas(self, highlightthickness=0, background=FUNDO)
        sb = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.inner = ttk.Frame(self.canvas, style="Form.TFrame")
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self._win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self._win, width=e.width))
        self.canvas.configure(yscrollcommand=sb.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        for w in (self.canvas, self.inner):
            w.bind("<Enter>", self._liga)
            w.bind("<Leave>", self._desliga)

    def _liga(self, _):
        self.canvas.bind_all("<MouseWheel>", self._roda)
        self.canvas.bind_all("<Button-4>", lambda e: self.canvas.yview_scroll(-2, "units"))
        self.canvas.bind_all("<Button-5>", lambda e: self.canvas.yview_scroll(2, "units"))

    def _desliga(self, _):
        self.canvas.unbind_all("<MouseWheel>")
        self.canvas.unbind_all("<Button-4>")
        self.canvas.unbind_all("<Button-5>")

    def _roda(self, e):
        if isinstance(e.widget, tk.Text):
            return
        self.canvas.yview_scroll(int(-e.delta / 120) if abs(e.delta) >= 120 else -int(e.delta), "units")


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Calculadora de Enlaces — FGA0300 Telecomunicações Espaciais (Módulo 3)")
        self.geometry("1500x900")
        self.minsize(1100, 650)
        self.configure(background=FUNDO)
        self._estilo()
        self.valores = {}          # valores digitados por calculadora
        self.calc = None
        self.widgets = {}
        self.linhas = []
        self.imgs = []
        self.rel_atual = None
        self.sessao = []
        self.ultimo_pdf = None
        self.auto_pdf = tk.BooleanVar(value=True)
        self._montar()
        self.lista.selection_set(self.lista.get_children()[-1])
        self._seleciona()
        self.after(50, self._sashes)

    def _sashes(self):
        try:
            self.pw.sashpos(0, 300)
            self.pw.sashpos(1, 300 + 480)
        except tk.TclError:
            pass

    # ------------------------------------------------------------------ estilo
    def _estilo(self):
        s = ttk.Style(self)
        try:
            s.theme_use("clam")
        except tk.TclError:
            pass
        base = ("Segoe UI", 10) if sys.platform.startswith("win") else ("DejaVu Sans", 10)
        self.fonte = base
        s.configure(".", font=base, background=FUNDO)
        s.configure("Form.TFrame", background=FUNDO)
        s.configure("TLabel", background=FUNDO, foreground=TXT)
        s.configure("Cab.TLabel", font=(base[0], 11, "bold"), foreground=AZUL, background=FUNDO)
        s.configure("Tit.TLabel", font=(base[0], 13, "bold"), foreground=TXT, background=FUNDO)
        s.configure("Status.TLabel", foreground=TXT2, background="#efeeea")
        s.configure("Acao.TButton", font=(base[0], 11, "bold"), padding=(14, 6))
        s.configure("Treeview", rowheight=26)
        s.map("Treeview", background=[("selected", "#2a78d6")])

    # ------------------------------------------------------------------ layout
    def _montar(self):
        pw = self.pw = ttk.PanedWindow(self, orient="horizontal")
        pw.pack(fill="both", expand=True, padx=6, pady=(6, 0))

        # Lista de calculadoras
        fl = ttk.Frame(pw)
        ttk.Label(fl, text="O que calcular?", style="Tit.TLabel").pack(anchor="w", padx=4, pady=(2, 4))
        self.lista = ttk.Treeview(fl, show="tree", selectmode="browse")
        for c in C.CALCULADORAS:
            self.lista.insert("", "end", iid=c["id"], text=c["nome"])
        self.lista.pack(fill="both", expand=True)
        self.lista.bind("<<TreeviewSelect>>", lambda e: self._seleciona())
        pw.add(fl, weight=2)

        # Formulário
        ff = ttk.Frame(pw)
        self.lbl_calc = ttk.Label(ff, text="", style="Tit.TLabel", wraplength=420)
        self.lbl_calc.pack(anchor="w", padx=6, pady=(2, 2))
        self.f_ex = ttk.Frame(ff)
        self.f_ex.pack(fill="x", padx=6)
        self.form = FormScroll(ff)
        self.form.pack(fill="both", expand=True, padx=2, pady=4)
        fb = ttk.Frame(ff)
        fb.pack(fill="x", padx=6, pady=(0, 6))
        ttk.Button(fb, text="▶  Calcular", style="Acao.TButton", command=self.calcular).pack(side="left")
        ttk.Button(fb, text="Restaurar padrões", command=self.restaurar).pack(side="left", padx=6)
        ttk.Checkbutton(fb, text="Gerar PDF ao calcular", variable=self.auto_pdf).pack(side="left", padx=6)
        pw.add(ff, weight=3)

        # Resultados
        fr = ttk.Frame(pw)
        self.nb = ttk.Notebook(fr)
        self.nb.pack(fill="both", expand=True)
        self.txt_res = self._area_texto(self.nb)
        self.nb.add(self.txt_res.master, text="Resultados principais")
        self.txt = self._area_texto(self.nb)
        self.nb.add(self.txt.master, text="Memória de cálculo (equações)")
        self.txt_fig = self._area_texto(self.nb)
        self.nb.add(self.txt_fig.master, text="Gráficos")
        pw.add(fr, weight=6)

        # Barra inferior
        bar = ttk.Frame(self, style="Status.TLabel")
        bar.pack(fill="x", side="bottom")
        self.status = ttk.Label(bar, text="Pronto.", style="Status.TLabel", anchor="w")
        self.status.pack(side="left", fill="x", expand=True, padx=8, pady=4)
        self.btn_sessao = ttk.Button(bar, text="PDF da sessão (0)", command=self.pdf_sessao)
        for t, cmd in [("Limpar sessão", self.limpar_sessao), (None, None), ("Salvar PDF como…", self.salvar_como),
                       ("Abrir último PDF", self.abrir_pdf)]:
            if t is None:
                self.btn_sessao.pack(side="right", padx=4, pady=3)
            else:
                ttk.Button(bar, text=t, command=cmd).pack(side="right", padx=4, pady=3)
        self.bind("<Return>", lambda e: None if isinstance(e.widget, tk.Text) else self.calcular())
        self.bind("<F5>", lambda e: self.calcular())

    def _area_texto(self, master):
        f = ttk.Frame(master)
        t = tk.Text(f, wrap="word", background="white", foreground=TXT, relief="flat", padx=14, pady=10,
                    font=(self.fonte[0], 10), spacing1=1, spacing3=1, cursor="arrow")
        sb = ttk.Scrollbar(f, orient="vertical", command=t.yview)
        t.configure(yscrollcommand=sb.set)
        t.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        fam = self.fonte[0]
        t.tag_configure("tit", font=(fam, 15, "bold"), foreground=TXT, spacing3=2)
        t.tag_configure("desc", font=(fam, 9), foreground=TXT2, spacing3=8)
        t.tag_configure("sec", font=(fam, 12, "bold"), foreground=AZUL, spacing1=12, spacing3=4)
        t.tag_configure("passo", font=(fam, 10, "bold"), foreground=TXT, spacing1=8)
        t.tag_configure("ref", font=(fam, 8), foreground=TXT2)
        t.tag_configure("norm", font=(fam, 10), foreground=TXT)
        t.tag_configure("mono", font=("Consolas" if sys.platform.startswith("win") else "DejaVu Sans Mono", 9), foreground=TXT)
        t.tag_configure("aviso", font=(fam, 10), foreground="#8a3b12", background="#fdf1e8", spacing1=4, spacing3=4)
        t.tag_configure("grande", font=(fam, 11), foreground=TXT, spacing1=3, spacing3=3)
        t.tag_configure("valor", font=(fam, 11, "bold"), foreground=AZUL)
        t.configure(state="disabled")
        return t

    # ------------------------------------------------------------------ formulário
    def _seleciona(self):
        sel = self.lista.selection()
        if not sel:
            return
        self._guardar()
        self.calc = next(c for c in C.CALCULADORAS if c["id"] == sel[0])
        self.lbl_calc.configure(text=self.calc["nome"])
        self._montar_form()

    def _guardar(self):
        if self.calc is not None and self.widgets:
            self.valores[self.calc["id"]] = self._ler()

    def _ler(self):
        raw = {}
        for k, (tipo, w) in self.widgets.items():
            raw[k] = w.get("1.0", "end").strip() if tipo == "m" else w.get()
        return raw

    def _montar_form(self):
        for w in self.form.inner.winfo_children():
            w.destroy()
        for w in self.f_ex.winfo_children():
            w.destroy()
        self.widgets, self.linhas = {}, []
        cid = self.calc["id"]
        vals = self.valores.get(cid, {})
        if cid == "lb":
            ttk.Label(self.f_ex, text="Carregar exemplo da apostila:").pack(side="left")
            cb = ttk.Combobox(self.f_ex, values=list(C.EXEMPLOS_LB), state="readonly", width=34)
            cb.pack(side="left", padx=4)
            cb.bind("<<ComboboxSelected>>", lambda e: self._exemplo(cb.get()))
        inner = self.form.inner
        inner.columnconfigure(1, weight=1)
        for i, c in enumerate(self.calc["campos"]):
            if c["tipo"] == "h":
                lab = ttk.Label(inner, text=c["rotulo"], style="Cab.TLabel")
                lab.grid(row=i, column=0, columnspan=2, sticky="w", padx=6, pady=(10, 2))
                self.linhas.append((c, [lab]))
                continue
            k = c["chave"]
            v = vals.get(k, c["padrao"])
            lab = ttk.Label(inner, text=c["rotulo"], wraplength=260, justify="left")
            lab.grid(row=i, column=0, sticky="nw", padx=6, pady=3)
            if c["tipo"] == "c":
                w = ttk.Combobox(inner, values=c["opcoes"], state="readonly")
                w.set(v)
                w.bind("<<ComboboxSelected>>", lambda e: self._visibilidade())
            elif c["tipo"] == "m":
                w = tk.Text(inner, height=max(3, len(str(v).splitlines()) + 1), width=30, font=("DejaVu Sans Mono", 9)
                            if not sys.platform.startswith("win") else ("Consolas", 9), relief="solid", borderwidth=1)
                w.insert("1.0", v)
            else:
                w = ttk.Entry(inner)
                w.insert(0, v)
            w.grid(row=i, column=1, sticky="ew", padx=6, pady=3)
            self.widgets[k] = (c["tipo"], w)
            self.linhas.append((c, [lab, w]))
        self._visibilidade()
        self.form.canvas.yview_moveto(0)

    def _visibilidade(self):
        raw = self._ler()
        for c, ws in self.linhas:
            vis = C.visivel(c, raw)
            for w in ws:
                if vis:
                    w.grid()
                else:
                    w.grid_remove()

    def _exemplo(self, nome):
        base = {c["chave"]: c["padrao"] for c in self.calc["campos"] if c["chave"]}
        base.update(C.EXEMPLOS_LB[nome])
        self.valores[self.calc["id"]] = base
        self._montar_form()
        self.status.configure(text=f"Exemplo carregado: {nome}. Clique em Calcular.")

    def restaurar(self):
        self.valores.pop(self.calc["id"], None)
        self._montar_form()

    # ------------------------------------------------------------------ cálculo
    def calcular(self):
        if self.calc is None:
            return
        raw = self._ler()
        self.valores[self.calc["id"]] = raw
        self.config(cursor="watch")
        self.status.configure(text="Calculando…")
        self.update_idletasks()
        try:
            rel = C.executar(self.calc, raw)
        except ValueError as e:
            self.config(cursor="")
            messagebox.showwarning("Entradas inválidas", str(e))
            self.status.configure(text="Corrija as entradas.")
            return
        except Exception as e:
            self.config(cursor="")
            traceback.print_exc()
            messagebox.showerror("Erro no cálculo", f"{type(e).__name__}: {e}")
            self.status.configure(text="Erro no cálculo.")
            return
        self.rel_atual = rel
        self.sessao.append(rel)
        self.btn_sessao.configure(text=f"PDF da sessão ({len(self.sessao)})")
        self.imgs = []
        self._mostrar(rel)
        if self.auto_pdf.get():
            self.status.configure(text="Gerando PDF…")
            self.update_idletasks()
            try:
                os.makedirs(PASTA_PDF, exist_ok=True)
                nome = f"{self.calc['id']}_{dt.datetime.now():%Y%m%d_%H%M%S}.pdf"
                self.ultimo_pdf = C.gerar_pdf([rel], os.path.join(PASTA_PDF, nome))
                self.status.configure(text=f"Cálculo concluído. PDF salvo em: {self.ultimo_pdf}")
            except Exception as e:
                traceback.print_exc()
                self.status.configure(text=f"Cálculo concluído, mas o PDF falhou: {e}")
        else:
            self.status.configure(text="Cálculo concluído (PDF automático desligado).")
        self.config(cursor="")

    def _img(self, png):
        im = tk.PhotoImage(data=base64.b64encode(png))
        self.imgs.append(im)
        return im

    def _mostrar(self, r):
        # --- Resultados principais
        t = self.txt_res
        t.configure(state="normal")
        t.delete("1.0", "end")
        t.insert("end", r.titulo + "\n", "tit")
        t.insert("end", r.descricao + "\n", "desc")
        for n, v, u in r.resumo:
            t.insert("end", f"  {n}:  ", "grande")
            t.insert("end", f"{v} {u}\n", "valor")
        for a in r.avisos:
            t.insert("end", "\n⚠ " + a + "\n", "aviso")
        t.insert("end", "\nDados de entrada\n", "sec")
        for n, v, u in r.entradas:
            t.insert("end", f"  {n}: {v} {u}\n", "norm")
        t.insert("end", "\nA memória de cálculo completa (equações e resultados intermediários) está na aba ao lado "
                        "e no PDF.\n", "desc")
        t.configure(state="disabled")
        # --- Memória de cálculo
        t = self.txt
        t.configure(state="normal")
        t.delete("1.0", "end")
        t.insert("end", r.titulo + "\n", "tit")
        t.insert("end", r.descricao + "\n", "desc")
        figs = []
        for s in r.secoes:
            t.insert("end", s["titulo"] + "\n", "sec")
            for tipo, it in s["itens"]:
                if tipo == "passo":
                    t.insert("end", it["titulo"], "passo")
                    if it["ref"]:
                        t.insert("end", f"   [{it['ref']}]", "ref")
                    t.insert("end", "\n")
                    for k in ("simb", "num", "res"):
                        if it[k]:
                            png = C.render_eq(it[k], 13, 100)
                            if png:
                                t.image_create("end", image=self._img(png), padx=6, pady=2)
                                t.insert("end", "\n")
                            else:
                                t.insert("end", "   " + it[k] + "\n", "mono")
                elif tipo == "texto":
                    t.insert("end", it + "\n", "norm")
                elif tipo == "tabela":
                    t.insert("end", it["titulo"] + "\n", "passo")
                    t.insert("end", self._tabela_txt(it["cab"], it["linhas"]) + "\n", "mono")
                elif tipo == "figura":
                    figs.append(it)
                    t.insert("end", "(gráfico na aba Gráficos)\n", "ref")
        t.configure(state="disabled")
        # --- Gráficos
        t = self.txt_fig
        t.configure(state="normal")
        t.delete("1.0", "end")
        if not figs:
            t.insert("end", "Este cálculo não gera gráficos.\n", "desc")
        for it in figs:
            larg = max(480, self.txt.winfo_width() - 60)
            t.image_create("end", image=self._img(self._reduz(it["png"], larg)), pady=4)
            t.insert("end", "\n" + it["legenda"] + "\n\n", "desc")
        t.configure(state="disabled")
        self.nb.select(1)

    @staticmethod
    def _reduz(png, larg=820):
        import io
        from PIL import Image
        im = Image.open(io.BytesIO(png))
        if im.width > larg:
            im = im.resize((larg, int(im.height * larg / im.width)), Image.LANCZOS)
        b = io.BytesIO()
        im.save(b, format="PNG")
        return b.getvalue()

    @staticmethod
    def _tabela_txt(cab, linhas):
        cols = [cab] + [[str(x) for x in l] for l in linhas]
        w = [max(len(r[i]) for r in cols) for i in range(len(cab))]
        fmt = lambda r: "  " + " │ ".join(x.ljust(w[i]) for i, x in enumerate(r))
        sep = "  " + "─┼─".join("─" * x for x in w)
        return "\n".join([fmt(cab), sep] + [fmt(r) for r in cols[1:]])

    # ------------------------------------------------------------------ PDF
    def abrir_pdf(self):
        if self.ultimo_pdf and os.path.exists(self.ultimo_pdf):
            abrir_arquivo(self.ultimo_pdf)
        else:
            messagebox.showinfo("PDF", "Nenhum PDF gerado ainda. Calcule algo primeiro.")

    def salvar_como(self):
        if not self.rel_atual:
            messagebox.showinfo("PDF", "Calcule algo primeiro.")
            return
        cam = filedialog.asksaveasfilename(defaultextension=".pdf", filetypes=[("PDF", "*.pdf")],
                                           initialfile=f"{self.calc['id']}_relatorio.pdf")
        if cam:
            self._gerar([self.rel_atual], cam)

    def pdf_sessao(self):
        if not self.sessao:
            messagebox.showinfo("PDF", "A sessão ainda não tem cálculos.")
            return
        cam = filedialog.asksaveasfilename(defaultextension=".pdf", filetypes=[("PDF", "*.pdf")],
                                           initialfile=f"sessao_{dt.datetime.now():%Y%m%d_%H%M}.pdf")
        if cam:
            self._gerar(self.sessao, cam)

    def _gerar(self, rels, cam):
        self.config(cursor="watch")
        self.status.configure(text="Gerando PDF…")
        self.update_idletasks()
        try:
            self.ultimo_pdf = C.gerar_pdf(rels, cam)
            self.status.configure(text=f"PDF salvo em: {cam}")
            if messagebox.askyesno("PDF gerado", f"PDF salvo em:\n{cam}\n\nAbrir agora?"):
                abrir_arquivo(cam)
        except Exception as e:
            traceback.print_exc()
            messagebox.showerror("Erro ao gerar PDF", str(e))
        self.config(cursor="")

    def limpar_sessao(self):
        self.sessao = []
        self.btn_sessao.configure(text="PDF da sessão (0)")
        self.status.configure(text="Sessão limpa.")


if __name__ == "__main__":
    App().mainloop()

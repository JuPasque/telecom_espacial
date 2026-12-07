import sys, os
ENL = r"c:\Users\jupas\OneDrive - unb.br\Faculdade UnB (FGA)\8° Semestre\TELECOM\Trabalho_final\enlace"
sys.path.insert(0, ENL)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import calculos as C
import entradas as E

calc = {c["id"]: c for c in C.CALCULADORAS}


def roda(cid, vals):
    base = {c["chave"]: c["padrao"] for c in calc[cid]["campos"] if c["chave"]}
    base.update(vals)
    r = C.executar(calc[cid], base)
    print("=====", r.titulo)
    for n, v, u in r.resumo:
        print(f"  {n}: {v} {u}")
    for a in r.avisos:
        print("  AVISO:", a)
    for s in r.secoes:
        for t, it in s["itens"]:
            if t == "tabela" and it["titulo"] in ("Link budget", "Varredura em p (ACM)"):
                print("  --", it["titulo"])
                for l in it["linhas"]:
                    print("    ", l)
    return r


for cid, v in [("geo", E.GEO), ("ant", E.ANT), ("pol", E.POL), ("chuva", E.CHUVA), ("cad", E.CADEIA),
               ("fspl", E.FSPL_10), ("fspl", E.FSPL_90), ("lb", E.DOWN), ("lb", E.DOWN_ZEN), ("lb", E.UP)]:
    roda(cid, v)

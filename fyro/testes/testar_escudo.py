"""Testa o escudo nativo (sem extensão) com um site real de notícias.
Uso: python testes/testar_escudo.py [endereço]"""
import sys, time
import tempfile
from cdp import Navegador, painel

URL = sys.argv[1] if len(sys.argv) > 1 else "https://www.uol.com.br/"
falhas = 0
def confere(nome, ok, info=""):
    global falhas
    falhas += not ok
    print("OK   " if ok else "FALHA", nome, info)

with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as perfil:
    nav = Navegador(perfil, [])
    try:
        pg = nav.achar("about:blank", "page")
        _, pedir = painel(nav)
        for _ in range(60):
            if pedir("escudo")["pronto"]: break
            time.sleep(1)
        confere("listas carregadas", pedir("escudo")["pronto"])
        # De dentro de uma página comum: um endereço de anúncio e um normal.
        pg.cmd("Page.bringToFront")
        pg.cmd("Page.navigate", url="https://example.com/"); time.sleep(3)
        ANUNCIOS = ["https://securepubads.g.doubleclick.net/tag/js/gpt.js", "https://ib.adnxs.com/ut/v3/prebid"]
        def sonda():
            # O gpt.js vai como <script>, que é como os sites o carregam: o escudo o troca por um
            # inofensivo (carrega, mas conta como bloqueado). O prebid é cortado.
            antes = pedir("escudo").get("bloqueados", 0)
            r = pg.js(f"""const r=[];const s=document.createElement('script');s.src='{ANUNCIOS[0]}?'+Math.random();
              r.push(await new Promise(ok=>{{s.onload=()=>ok('passou');s.onerror=()=>ok('bloqueado');document.head.append(s)}}));
              for(const u of {ANUNCIOS[1:] + ['https://example.com/normal']}){{
              try{{await fetch(u,{{mode:'no-cors'}});r.push('passou')}}catch(e){{r.push('bloqueado')}}}} return r""")
            return r, pedir("escudo").get("bloqueados", 0) - antes
        r, n = sonda()
        confere("anúncio e rastreador bloqueados, normal passa", r == ["passou", "bloqueado", "passou"] and n == 2, (r, n))
        # Esconder: um espaço de anúncio que já estava na página e outro criado depois.
        esconde = """const mk=()=>{const d=document.createElement('div');d.className='ad_container';d.style.cssText='height:50px';d.textContent='x';document.body.append(d);return d};
          const normal=document.createElement('div');normal.className='conteudo-normal';normal.textContent='x';document.body.append(normal);
          const a=mk();await new Promise(r=>setTimeout(r,2500));const b=mk();await new Promise(r=>setTimeout(r,2500));
          return [a,b,normal].map(e=>getComputedStyle(e).display)"""
        confere("esconde espaços de anúncio, inclusive os novos", (r := pg.js(esconde)) == ["none", "none", "block"], r)
        e = pedir("escudo")
        confere("contador no painel", e.get("site") == "example.com" and e.get("bloqueados", 0) >= 2, e)
        e = pedir("alternarEscudo"); time.sleep(4)
        pg = nav.achar("example.com", "page")
        r, n = sonda()
        confere("desligado no site: anúncio passa", e.get("desligado") and r == ["passou"] * 3 and n == 0, (e, r, n))
        pedir("alternarEscudo"); time.sleep(3)
        pg.cmd("Page.navigate", url=URL); time.sleep(12)
        e = pedir("escudo")
        confere(f"bloqueia em {URL}", e.get("bloqueados", 0) > 0, f"{e}; título: {pg.js('return document.title')}")
    finally:
        nav.fechar()
print("falhas:", falhas)
raise SystemExit(bool(falhas))

"""Testa o escudo com um site real de notícias. Uso: python testes/testar_escudo.py [endereço]"""
import os, sys, tempfile, time
from cdp import Navegador, RAIZ

URL = sys.argv[1] if len(sys.argv) > 1 else "https://www.uol.com.br/"
falhas = 0
def confere(nome, ok, info=""):
    global falhas
    falhas += not ok
    print("OK   " if ok else "FALHA", nome, info)

with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as perfil:
    nav = Navegador(perfil, [] if os.environ.get("BIZU_EMBUTIDAS") else [f"--load-extension={RAIZ / 'extensao'},{RAIZ / 'escudo'}"])
    try:
        bg = nav.achar("src/escudo.js", "service_worker")
        for _ in range(60):
            if bg.js("return !!self.escudoPronto"): break
            time.sleep(1)
        confere("listas carregadas", bg.js("return !!self.escudoPronto"))
        pg = nav.achar("about:blank", "page")
        # De dentro de uma página comum: um endereço de anúncio e um normal.
        pg.cmd("Page.navigate", url="https://example.com/"); time.sleep(3)
        # O escudo corta o pedido ou troca o script de anúncio por um inofensivo (que vira um endereço data:).
        bg.js("self.trocas=[];chrome.webRequest.onBeforeRedirect.addListener(d=>{if(d.redirectUrl.startsWith('data:'))self.trocas.push(d.url)},{urls:['<all_urls>']})")
        ANUNCIOS = ["https://securepubads.g.doubleclick.net/tag/js/gpt.js", "https://ib.adnxs.com/ut/v3/prebid"]
        def sonda():
            bg.js("self.trocas.length=0")
            # O gpt.js vai como <script>, que é como os sites o carregam (a troca só vale para scripts).
            r = pg.js(f"""const r=[];const s=document.createElement('script');s.src='{ANUNCIOS[0]}?'+Math.random();
              r.push(await new Promise(ok=>{{s.onload=()=>ok('passou');s.onerror=()=>ok('bloqueado');document.head.append(s)}}));
              for(const u of {ANUNCIOS[1:] + ['https://example.com/normal']}){{
              try{{await fetch(u,{{mode:'no-cors'}});r.push('passou')}}catch(e){{r.push('bloqueado')}}}} return r""")
            trocas = bg.js("return self.trocas")
            return ["trocado" if u and any(x.startswith(u) for x in trocas) else x for u, x in zip(ANUNCIOS + [""], r)]
        confere("anúncio e rastreador bloqueados, normal passa", (r := sonda()) == ["trocado", "bloqueado", "passou"], r)
        tab = bg.js("return await new Promise(ok=>chrome.tabs.query({},t=>ok(t.find(x=>x.url.includes('example.com')))))")
        # Esconder: um espaço de anúncio que já estava na página e outro criado depois.
        esconde = """const mk=()=>{const d=document.createElement('div');d.className='ad_container';d.style.cssText='height:50px';d.textContent='x';document.body.append(d);return d};
          const normal=document.createElement('div');normal.className='conteudo-normal';normal.textContent='x';document.body.append(normal);
          const a=mk();await new Promise(r=>setTimeout(r,2500));const b=mk();await new Promise(r=>setTimeout(r,2500));
          return [a,b,normal].map(e=>getComputedStyle(e).display)"""
        confere("esconde espaços de anúncio, inclusive os novos", (r := pg.js(esconde)) == ["none", "none", "block"], r)
        confere("contador no ícone", int(bg.js(f"return await new Promise(ok=>chrome.action.getBadgeText({{tabId:{tab['id']}}},ok))") or 0) >= 1)
        bg.js(f"chrome.tabs.get({tab['id']},t=>self.togglePause(t))"); time.sleep(4)
        pg = nav.achar("example.com", "page")
        confere("desligado no site: anúncio passa", (r := sonda()) == ["passou"] * 3, r)
        pg.cmd("Page.navigate", url=URL); time.sleep(12)
        n = bg.js(f"return await new Promise(ok=>chrome.action.getBadgeText({{tabId:{tab['id']}}},ok))")
        confere(f"bloqueia em {URL}", n.isdigit() and int(n) > 0, f"{n} bloqueios; título: {pg.js('return document.title')}")
    finally:
        nav.fechar()
print("falhas:", falhas)
raise SystemExit(bool(falhas))

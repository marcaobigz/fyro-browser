"""Confere se o YouTube toca sem anúncio. Uso: python testes/testar_youtube.py"""
import tempfile, time
from cdp import Navegador, RAIZ

falhas = 0
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as perfil:
    nav = Navegador(perfil, ["--autoplay-policy=no-user-gesture-required", "--mute-audio", f"--load-extension={RAIZ / 'extensao'},{RAIZ / 'escudo'}"])
    try:
        bg = nav.achar("_generated_background_page.html")
        for _ in range(60):
            if bg.js("return !!self.escudoPronto"): break
            time.sleep(1)
        pg = nav.achar("about:blank", "page")
        for video in ("dQw4w9WgXcQ", "kJQP7kiw5Fk", "9bZkp7q19f0"):
            pg.cmd("Page.navigate", url=f"https://www.youtube.com/watch?v={video}")
            anuncio = tempo = 0
            for _ in range(30):
                time.sleep(1)
                a, tempo = pg.js("return [!!document.querySelector('.html5-video-player.ad-showing'), document.querySelector('video')?.currentTime ?? 0]")
                anuncio += a
            ok = anuncio == 0 and tempo > 5
            falhas += not ok
            print("OK   " if ok else "FALHA", video, f"anúncio: {anuncio} s, vídeo em {tempo:.0f} s")
    finally:
        nav.fechar()
print("falhas:", falhas)
raise SystemExit(bool(falhas))

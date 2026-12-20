"""Escudo nativo do Fyro: o motor em Rust (escudo-rust) ligado ao webRequest do navegador.

aplicar(): põe o código de ligação no Chromium (chamado pelo aplicar.py).
copiar_para(pasta): põe a DLL e as listas numa pasta do navegador (compilação ou zip).
"""
import os, shutil, subprocess, sys
from pathlib import Path

BIZU = Path(__file__).resolve().parent
RAIZ = BIZU.parent
CRATE = RAIZ / "escudo-rust"
ALVO = RAIZ / "tmp" / "escudo-rust-alvo"
DLL = ALVO / "release" / "fyro_escudo.dll"
TOOLCHAIN = RAIZ / "compilar" / "build" / "src" / "third_party" / "rust-toolchain" / "bin"
WEBREQ = "extensions/browser/api/web_request"
ROTEADOR = f"{WEBREQ}/extension_web_request_event_router.cc"
GN = "extensions/browser/BUILD.gn"

GANCHO_ANTES = """  DCHECK(should_collapse_initiator);

  if (ShouldHideEvent(browser_context, *request)) {"""
GANCHO_DEPOIS = """  DCHECK(should_collapse_initiator);

  // Fyro: o escudo nativo decide primeiro (bloquear, trocar ou deixar passar).
  if (const int fyro = fyro_escudo::AoPedir(browser_context, *request, new_url); fyro != net::OK) {
    return fyro;
  }
  if (!new_url->is_empty()) {
    return net::OK;
  }

  if (ShouldHideEvent(browser_context, *request)) {"""
INCLUDE_ANTES = '#include "extensions/browser/api/web_request/permission_helper.h"'
GN_ANTES = '    "api/web_request/extension_web_request_event_router.h",'


def compilar_dll():
    """Compila a DLL com o Rust que vem com o Chromium, se o código for mais novo que ela."""
    fontes = [*CRATE.glob("src/*.rs"), CRATE / "Cargo.toml"]
    if DLL.exists() and DLL.stat().st_mtime > max(f.stat().st_mtime for f in fontes):
        return
    amb = dict(os.environ, CARGO_HOME=str(RAIZ / "ferramentas" / "cargo"),
               RUSTC=str(TOOLCHAIN / "rustc.exe"), CARGO_TARGET_DIR=str(ALVO))
    subprocess.run([str(TOOLCHAIN / "cargo.exe"), "build", "--release", "--lib"],
                   cwd=CRATE, env=amb, check=True)


def copiar_para(pasta):
    """DLL e listas ao lado do chrome.dll. Devolve os caminhos copiados, relativos a pasta."""
    compilar_dll()
    pasta = Path(pasta)
    shutil.copy2(DLL, pasta / DLL.name)
    listas = pasta / "escudo-listas"
    if listas.exists():
        shutil.rmtree(listas)
    shutil.copytree(CRATE / "listas", listas)
    return [Path(DLL.name), *sorted(p.relative_to(pasta) for p in listas.iterdir())]


def trocar(src, original, rel, antes, depois):
    t = original(rel).read_text(encoding="utf-8")
    if antes not in t:
        sys.exit(f"escudo nativo: não achei em {rel}: {antes[:60]}")
    (src / rel).write_text(t.replace(antes, depois, 1), encoding="utf-8")


def aplicar(src, original):
    for nome in ("fyro_escudo.h", "fyro_escudo.cc"):
        # Cópia com data nova (copy, não copy2): com a data antiga o ninja não recompila.
        origem, destino = BIZU / "escudo_nativo" / nome, src / WEBREQ / nome
        if not destino.exists() or destino.read_bytes() != origem.read_bytes():
            shutil.copy(origem, destino)
    trocar(src, original, GN, GN_ANTES, GN_ANTES +
           '\n    "api/web_request/fyro_escudo.cc",\n    "api/web_request/fyro_escudo.h",')
    t = original(ROTEADOR).read_text(encoding="utf-8")
    for antes, depois in [(INCLUDE_ANTES, INCLUDE_ANTES.replace("permission_helper", "fyro_escudo") + "\n" + INCLUDE_ANTES),
                          (GANCHO_ANTES, GANCHO_DEPOIS)]:
        if t.count(antes) != 1:
            sys.exit(f"escudo nativo: trecho não encontrado uma única vez em {ROTEADOR}")
        t = t.replace(antes, depois)
    (src / ROTEADOR).write_text(t, encoding="utf-8")
    print("escudo nativo: ligado ao webRequest")

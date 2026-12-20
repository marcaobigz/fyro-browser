"""Compila o ungoogled-chromium sem mudanças, com prioridade baixa e podendo retomar.

Uso: ferramentas\\py\\Scripts\\python3.exe compilar.py
O build.py para a cada 4,5 h no modo --ci (codigo 124); aqui ele e chamado de novo ate acabar.
"""
import ctypes, os, shutil, subprocess, sys, time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
FONTE = RAIZ / 'compilar'
TMP = RAIZ / 'tmp'
TMP.mkdir(exist_ok=True)
REGISTRO = RAIZ / 'compilar-tempos.log'

def anotar(texto):
    livre = shutil.disk_usage(RAIZ).free / 1e9
    linha = f'{time.strftime("%Y-%m-%d %H:%M:%S")} | {livre:.0f} GB livres | {texto}'
    print(linha, flush=True)
    with REGISTRO.open('a', encoding='utf-8') as f:
        f.write(linha + '\n')

# Prioridade abaixo do normal: os processos filhos herdam e o PC continua usavel.
k = ctypes.windll.kernel32
k.GetCurrentProcess.restype = ctypes.c_void_p
k.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
k.SetPriorityClass(k.GetCurrentProcess(), 0x4000)

env = dict(os.environ)
env['PATH'] = os.pathsep.join([str(RAIZ / 'ferramentas/py/Scripts'), str(FONTE / 'build/src/out/Default'), env['PATH']])
env['vs2026_install'] = r'D:\PROJETOS\VisualStudio\2026'
env['WINDOWSSDKDIR'] = r'D:\Windows Kits\10'
env['GYP_MSVS_VERSION'] = '2026'
env['PYTHONUNBUFFERED'] = '1'
env['BIZU_7Z'] = str(RAIZ / 'ferramentas/7zip/Files/7-Zip/7z.exe')
env['TMP'] = env['TEMP'] = str(TMP)
# So para este processo: nomes longos no git sem mexer na configuracao global.
env.update(GIT_CONFIG_COUNT='1', GIT_CONFIG_KEY_0='core.longpaths', GIT_CONFIG_VALUE_0='true')

cmd = [sys.executable, 'build.py', '--ci', '-j', '10',
       '--7z-path', str(RAIZ / 'ferramentas/7zip/Files/7-Zip/7z.exe')]
# Transforma o codigo no Bizu (nome, icones, extensoes embutidas) antes de compilar.
if (FONTE / 'build/src/BUILD.gn').exists():
    subprocess.run([sys.executable, str(RAIZ / 'bizu/aplicar.py')], check=True)
    anotar('Bizu aplicado')

while True:
    anotar('inicio')
    codigo = subprocess.run(cmd, cwd=FONTE, env=env).returncode
    anotar(f'fim, codigo {codigo}')
    if codigo != 124:
        sys.exit(codigo)

# Roda os testes no Fyro instalado por usuário e grava o resumo em testes\instalado.txt
$env:PYTHONIOENCODING = 'utf-8'; $env:BIZU_EMBUTIDAS = '1'
$env:BIZU_CHROME = "$env:LOCALAPPDATA\Fyro\Application\chrome.exe"
Set-Location D:\PROJETOS\bizu-fork
$saida = 'D:\PROJETOS\bizu-fork\testes\instalado.txt'
"chrome existe: $(Test-Path $env:BIZU_CHROME)" | Out-File $saida -Encoding utf8
foreach ($t in 'testar_atualizacao','testar_modos','testar','testar_escudo') {
  "== $t" | Out-File $saida -Append -Encoding utf8
  & .\ferramentas\py\Scripts\python.exe "testes\$t.py" 2>&1 | Out-File $saida -Append -Encoding utf8
}
'FIM' | Out-File $saida -Append -Encoding utf8

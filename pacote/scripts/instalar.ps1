# Dragão Azul - instalador. Pode rodar quantas vezes quiser: não apaga nada seu.
param(
  [switch]$Teste,       # só mostra o que faria
  [switch]$Automatico,  # não faz perguntas (usado no teste da nuvem)
  [switch]$NaoAbrir     # não abre o programa nem o navegador no final
)
. (Join-Path $PSScriptRoot 'comum.ps1')
$c = Get-DragaoCaminhos
$pacote = Split-Path $PSScriptRoot -Parent

function Add-Registro([string]$t) {
  if ($Teste) { return }
  New-Item -ItemType Directory -Force -Path $c.Dados | Out-Null
  Add-Content -LiteralPath $c.Registro -Encoding utf8 -Value "$(Get-Date -Format 's')  $t"
}

function Read-Estado {
  if (Test-Path -LiteralPath $c.Estado) {
    return Get-Content -LiteralPath $c.Estado -Raw -Encoding utf8 | ConvertFrom-Json
  }
  [pscustomobject]@{ instalouGoose = $false; criados = @(); modoAnterior = $null; mudouModo = $false }
}
function Save-Estado($e) {
  New-Item -ItemType Directory -Force -Path $c.Dados | Out-Null
  $e | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $c.Estado -Encoding utf8
}

# Cria um arquivo somente se ele ainda não existir, e anota para o desinstalador.
function New-SeNaoExistir([string]$destino, [string]$conteudo, $estado) {
  if (Test-Path -LiteralPath $destino) { Write-Bom "Já existia, mantive: $(Split-Path $destino -Leaf)"; return }
  if ($Teste) { Write-Host "  (teste) criaria $destino"; return }
  New-Item -ItemType Directory -Force -Path (Split-Path $destino -Parent) | Out-Null
  [IO.File]::WriteAllText($destino, $conteudo, (New-Object Text.UTF8Encoding($false)))
  $estado.criados = @($estado.criados) + $destino
  Save-Estado $estado
}

try {
  Write-Titulo 'Dragão Azul - Instalação'
  if ($Teste) { Write-Aviso 'MODO DE TESTE: nada será baixado nem alterado.' }

  Write-Host ''
  Write-Host 'Passo 1 de 6: conferindo o computador' -ForegroundColor White
  $d = Get-DragaoDiagnostico
  Show-Diagnostico $d
  if (-not $d.PodeInstalar) { Add-Registro 'PC reprovado na verificacao'; exit 2 }

  if (-not $Automatico -and -not $Teste) {
    Write-Host ''
    Write-Host '  Vou baixar o Goose (cerca de 156 MB) e o Python portátil (11 MB), dos sites oficiais.'
    Write-Host '  O Goose é um projeto livre (licença Apache 2.0). Ao usar, você aceita os termos dele.'
    $null = Read-Host '  Aperte ENTER para continuar (ou feche a janela para desistir)'
  }
  $estado = Read-Estado

  Write-Host ''
  Write-Host 'Passo 2 de 6: baixando o programa' -ForegroundColor White
  $goose = Find-Goose
  if ($goose) {
    Write-Bom 'O Goose já está instalado. Não vou baixar de novo.'
  } elseif ($Teste) {
    Write-Host "  (teste) baixaria $($DA.GooseUrl) e conferiria a assinatura SHA-256"
  } else {
    $arquivo = Get-Conferido $DA.GooseUrl $DA.GooseSha256 $DA.GooseArquivo
    Write-Bom 'Arquivo original conferido.'
    Add-Registro "Download conferido: $($DA.GooseArquivo) $($DA.GooseVersao)"

    Write-Host ''
    Write-Host 'Passo 3 de 6: instalando (aguarde, pode levar alguns minutos)' -ForegroundColor White
    $p = Start-Process -FilePath $arquivo -ArgumentList '/S' -Wait -PassThru
    for ($i = 0; $i -lt 30 -and -not (Find-Goose); $i++) { Start-Sleep -Seconds 2 }
    $goose = Find-Goose
    if (-not $goose) { throw "A instalação não terminou (código $($p.ExitCode))." }
    $estado.instalouGoose = $true
    Save-Estado $estado
    Write-Bom 'Programa instalado.'
    Add-Registro 'Goose instalado'
  }

  Write-Host ''
  Write-Host 'Passo 4 de 6: configurando sozinho' -ForegroundColor White
  # Faz a assistente PERGUNTAR antes de mudar arquivos.
  $modo = [Environment]::GetEnvironmentVariable('GOOSE_MODE', 'User')
  if ($modo -ne 'smart_approve') {
    if ($Teste) { Write-Host '  (teste) ligaria o modo que pergunta antes de mexer em arquivos' }
    else {
      if (-not $estado.mudouModo) { $estado.modoAnterior = $modo; $estado.mudouModo = $true; Save-Estado $estado }
      [Environment]::SetEnvironmentVariable('GOOSE_MODE', 'smart_approve', 'User')
    }
  }
  $env:GOOSE_MODE = 'smart_approve'
  Write-Bom 'Segurança: pergunta antes de alterar arquivos.'

  $config = Get-Content -LiteralPath (Join-Path $pacote 'arquivos\config.yaml') -Raw -Encoding utf8
  if (-not (Test-Path -LiteralPath $c.Config)) {
    New-SeNaoExistir $c.Config ($c.BlocoConfig + $config.Replace("`r`n", "`n")) $estado
  } else {
    $atual = [IO.File]::ReadAllText($c.Config)
    if ($atual -notmatch '(?m)^(active_provider|providers|GOOSE_PROVIDER)\s*:') {
      if ($Teste) { Write-Host '  (teste) ligaria o Goose ao Dragão' }
      else { [IO.File]::WriteAllText($c.Config, $c.BlocoConfig + $atual, (New-Object Text.UTF8Encoding($false))) }
    } elseif ($atual -notmatch 'custom_dragao') {
      Write-Aviso 'Seu Goose já usa outra IA. Não mudei. Para usar o Dragão, escolha "Dragao Azul" nos provedores.'
    }
  }

  $dicas = Get-Content -LiteralPath (Join-Path $pacote 'arquivos\instrucoes.txt') -Raw -Encoding utf8
  foreach ($destino in $c.Dicas) { New-SeNaoExistir $destino $dicas $estado }
  New-SeNaoExistir (Join-Path $c.Trabalho '.goosehints') $dicas $estado

  foreach ($h in Get-ChildItem -LiteralPath (Join-Path $pacote 'arquivos\habilidades') -Directory) {
    $texto = Get-Content -LiteralPath (Join-Path $h.FullName 'SKILL.md') -Raw -Encoding utf8
    New-SeNaoExistir (Join-Path $c.Habilidades "$($h.Name)\SKILL.md") $texto $estado
  }
  $exemplos = Get-Content -LiteralPath (Join-Path $pacote 'arquivos\como-pedir.txt') -Raw -Encoding utf8
  New-SeNaoExistir (Join-Path $c.Trabalho 'Como pedir.txt') $exemplos $estado
  Write-Bom 'Idioma, habilidades e pasta de trabalho prontos.'

  Write-Host ''
  Write-Host 'Passo 5 de 6: preparando as inteligências artificiais' -ForegroundColor White
  if ($Teste) { Write-Host "  (teste) baixaria $($DA.PythonUrl) e copiaria o programa do Dragão" }
  else {
    Stop-Dragao $c
    $py = Join-Path $c.Python 'python.exe'
    if (-not (Test-Path -LiteralPath $py)) {
      $zip = Get-Conferido $DA.PythonUrl $DA.PythonSha256 $DA.PythonArquivo
      Expand-Archive -LiteralPath $zip -DestinationPath $c.Python -Force
    }
    New-Item -ItemType Directory -Force -Path $c.App, $c.Trabalho | Out-Null
    Copy-Item -Path (Join-Path $pacote 'app\*') -Destination $c.App -Force
    & $py (Join-Path $c.App 'dragao.py') preparar --goose $goose --trabalho $c.Trabalho --provedores $c.Provedores
    if ($LASTEXITCODE -ne 0) { throw 'Não consegui preparar o programa do Dragão.' }
    Write-Bom 'Troca automática e medidor prontos.'
  }

  Write-Host ''
  Write-Host 'Passo 6 de 6: criando os atalhos' -ForegroundColor White
  if ($Teste) { Write-Host "  (teste) criaria os atalhos $($c.Atalho) e $($c.AtalhoIAs)" }
  else {
    $pyw = Join-Path $c.Python 'pythonw.exe'
    $programa = Join-Path $c.App 'dragao.py'
    foreach ($a in @(@($c.Atalho, 'abrir', 'Dragão Azul - sua assistente'), @($c.AtalhoIAs, 'ias', 'Conectar IAs e ver o medidor'))) {
      $s = (New-Object -ComObject WScript.Shell).CreateShortcut($a[0])
      $s.TargetPath = $pyw
      $s.Arguments = "`"$programa`" $($a[1])"
      $s.WorkingDirectory = $c.Trabalho
      $s.IconLocation = "$goose,0"
      $s.Description = $a[2]
      $s.Save()
    }
    Write-Bom 'Atalhos "Dragão Azul" e "Dragão Azul - IAs" criados na área de trabalho.'
    Add-Registro 'Instalacao concluida'
  }

  Write-Titulo 'PRONTO!'
  Write-Host '  Falta só ligar as inteligências artificiais, na página que vai abrir:'
  Write-Host '  - OpenRouter: entre na conta e autorize. Pronto.'
  Write-Host '  - Google, Groq e NVIDIA: clique no botão, entre, crie a chave e clique em copiar.'
  Write-Host '    O Dragão pega a chave sozinho.'
  Write-Host '  Nunca mande uma chave para ninguém.'
  if (-not $NaoAbrir -and -not $Teste) {
    Start-Process -FilePath (Join-Path $c.Python 'pythonw.exe') -ArgumentList "`"$(Join-Path $c.App 'dragao.py')`" abrir"
  }
  exit 0
} catch {
  Write-Ruim $_.Exception.Message
  Add-Registro "ERRO: $($_.Exception.Message)"
  Write-Host '  Rode de novo o INSTALAR. Se repetir, use o PEDIR-AJUDA.'
  exit 1
}

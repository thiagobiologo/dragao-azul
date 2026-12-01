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
  Write-Host 'Passo 1 de 5: conferindo o computador' -ForegroundColor White
  $d = Get-DragaoDiagnostico
  Show-Diagnostico $d
  if (-not $d.PodeInstalar) { Add-Registro 'PC reprovado na verificacao'; exit 2 }

  if (-not $Automatico -and -not $Teste) {
    Write-Host ''
    Write-Host '  Vou baixar o programa Goose (cerca de 156 MB) do site oficial e preparar tudo.'
    Write-Host '  O Goose é um projeto livre (licença Apache 2.0). Ao usar, você aceita os termos dele.'
    $null = Read-Host '  Aperte ENTER para continuar (ou feche a janela para desistir)'
  }
  $estado = Read-Estado

  Write-Host ''
  Write-Host 'Passo 2 de 5: baixando o programa' -ForegroundColor White
  $goose = Find-Goose
  if ($goose) {
    Write-Bom 'O Goose já está instalado. Não vou baixar de novo.'
  } elseif ($Teste) {
    Write-Host "  (teste) baixaria $($DA.GooseUrl) e conferiria a assinatura SHA-256"
  } else {
    $pasta = Join-Path $env:TEMP 'DragaoAzul'
    New-Item -ItemType Directory -Force -Path $pasta | Out-Null
    $arquivo = Join-Path $pasta $DA.GooseArquivo
    $confere = (Test-Path -LiteralPath $arquivo) -and
               ((Get-FileHash -LiteralPath $arquivo -Algorithm SHA256).Hash -eq $DA.GooseSha256)
    if (-not $confere) {
      & "$env:SystemRoot\System32\curl.exe" --location --fail --retry 3 --progress-bar --output $arquivo $DA.GooseUrl
      if ($LASTEXITCODE -ne 0) { throw 'O download falhou. Confira a internet e rode o instalador de novo.' }
      if ((Get-FileHash -LiteralPath $arquivo -Algorithm SHA256).Hash -ne $DA.GooseSha256) {
        Remove-Item -LiteralPath $arquivo -Force
        throw 'O arquivo baixado não é o original (assinatura diferente). Apaguei por segurança.'
      }
    }
    Write-Bom 'Arquivo original conferido.'
    Add-Registro "Download conferido: $($DA.GooseArquivo) $($DA.GooseVersao)"

    Write-Host ''
    Write-Host 'Passo 3 de 5: instalando (aguarde, pode levar alguns minutos)' -ForegroundColor White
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
  Write-Host 'Passo 4 de 5: configurando sozinho' -ForegroundColor White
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
  New-SeNaoExistir $c.Config $config $estado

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
  Write-Host 'Passo 5 de 5: criando o atalho' -ForegroundColor White
  if ($Teste) { Write-Host "  (teste) criaria o atalho $($c.Atalho)" }
  else {
    New-Item -ItemType Directory -Force -Path $c.Trabalho | Out-Null
    $s = (New-Object -ComObject WScript.Shell).CreateShortcut($c.Atalho)
    $s.TargetPath = $goose
    $s.WorkingDirectory = $c.Trabalho
    $s.Description = 'Dragão Azul - sua assistente'
    $s.Save()
    Write-Bom 'Atalho "Dragão Azul" criado na área de trabalho.'
    Add-Registro 'Instalacao concluida'
  }

  Write-Titulo 'PRONTO!'
  Write-Host '  Falta só uma coisa que ninguém pode fazer por você: ligar a inteligência artificial.'
  Write-Host '  1. Na página que vai abrir, entre com sua conta Google e crie uma chave.'
  Write-Host '  2. Copie a chave.'
  Write-Host '  3. No programa, clique em "Connect to a Provider", escreva Google'
  Write-Host '     e escolha "Google Gemini (API Key)". Cole a chave e clique em "Continue".'
  Write-Host '  Nunca mande essa chave para ninguém.'
  if (-not $NaoAbrir -and -not $Teste) {
    Start-Process -FilePath $goose -WorkingDirectory $c.Trabalho
    Start-Process $DA.PaginaChave
  }
  exit 0
} catch {
  Write-Ruim $_.Exception.Message
  Add-Registro "ERRO: $($_.Exception.Message)"
  Write-Host '  Rode de novo o INSTALAR. Se repetir, use o PEDIR-AJUDA.'
  exit 1
}

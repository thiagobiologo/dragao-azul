# Dragão Azul - funções usadas por todos os scripts.
$ErrorActionPreference = 'Stop'

$DA = @{
  GooseVersao = '1.61.1'
  GooseArquivo = 'Goose-win32-x64-setup.exe'
  GooseUrl = 'https://github.com/aaif-goose/goose/releases/download/v1.61.1/Goose-win32-x64-setup.exe'
  GooseSha256 = 'ded145451e483a75e523457df4134de368c5b05e5b13e47e7c82ba0eb437cc6d'
  GooseBytes = 163462776
  PythonArquivo = 'python-3.13.17-embed-amd64.zip'
  PythonUrl = 'https://www.python.org/ftp/python/3.13.17/python-3.13.17-embed-amd64.zip'
  PythonSha256 = '9e35319bffedab8b36ad44d8f377cb4f1733bcec257a0b6d04d94f01486ddb38'
}

function Get-DragaoCaminhos {
  $dados = Join-Path $env:LOCALAPPDATA 'DragaoAzul'
  @{
    Dados     = $dados
    Estado    = Join-Path $dados 'estado.json'
    Registro  = Join-Path $dados 'instalacao.log'
    Trabalho  = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'Dragao Azul'
    Atalho    = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Dragão Azul.lnk'
    Config    = Join-Path $env:APPDATA 'Block\goose\config\config.yaml'
    Dicas     = @((Join-Path $env:USERPROFILE '.config\goose\.goosehints'),
                  (Join-Path $env:APPDATA 'Block\goose\config\.goosehints'))
    Habilidades = Join-Path $env:USERPROFILE '.agents\skills'
    App        = Join-Path $dados 'app'
    Python     = Join-Path $dados 'python'
    Provedores = Join-Path $env:APPDATA 'Block\goose\config\custom_providers'
    AtalhoIAs  = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Dragão Azul - IAs.lnk'
    BlocoConfig = "active_provider: custom_dragao`nproviders:`n  custom_dragao:`n    enabled: true`n    model: dragao`n    configured: true`n"
  }
}

function Write-Titulo([string]$texto) {
  Write-Host ''
  Write-Host '==============================================' -ForegroundColor Cyan
  Write-Host "  $texto" -ForegroundColor Cyan
  Write-Host '==============================================' -ForegroundColor Cyan
}
function Write-Bom([string]$t)   { Write-Host "  [OK]  $t" -ForegroundColor Green }
function Write-Aviso([string]$t) { Write-Host "  [!]   $t" -ForegroundColor Yellow }
function Write-Ruim([string]$t)  { Write-Host "  [X]   $t" -ForegroundColor Red }

function Find-Goose {
  $padrao = Join-Path $env:LOCALAPPDATA 'Programs\Goose\Goose.exe'
  if (Test-Path -LiteralPath $padrao) { return $padrao }
  $pasta = Join-Path $env:LOCALAPPDATA 'Programs'
  if (Test-Path -LiteralPath $pasta) {
    $achado = Get-ChildItem -LiteralPath $pasta -Filter 'Goose.exe' -Recurse -Depth 2 -ErrorAction SilentlyContinue |
      Select-Object -First 1
    if ($achado) { return $achado.FullName }
  }
  return $null
}

function Test-Internet {
  try {
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    $null = Invoke-WebRequest -Uri 'https://github.com' -Method Head -UseBasicParsing -TimeoutSec 20
    return $true
  } catch { return $false }
}

# Baixa um arquivo oficial e só aceita se a assinatura SHA-256 for a esperada.
function Get-Conferido([string]$url, [string]$sha256, [string]$nome) {
  $pasta = Join-Path $env:TEMP 'DragaoAzul'
  New-Item -ItemType Directory -Force -Path $pasta | Out-Null
  $arquivo = Join-Path $pasta $nome
  if ((Test-Path -LiteralPath $arquivo) -and ((Get-FileHash -LiteralPath $arquivo -Algorithm SHA256).Hash -eq $sha256)) { return $arquivo }
  & "$env:SystemRoot\System32\curl.exe" --location --fail --retry 3 --progress-bar --output $arquivo $url | Out-Host
  if ($LASTEXITCODE -ne 0) { throw 'O download falhou. Confira a internet e rode o instalador de novo.' }
  if ((Get-FileHash -LiteralPath $arquivo -Algorithm SHA256).Hash -ne $sha256) {
    Remove-Item -LiteralPath $arquivo -Force
    throw 'O arquivo baixado não é o original (assinatura diferente). Apaguei por segurança.'
  }
  return $arquivo
}

# Desliga o ajudante do Dragão, se estiver ligado.
function Stop-Dragao($c) {
  $py = Join-Path $c.Python 'python.exe'
  $programa = Join-Path $c.App 'dragao.py'
  if ((Test-Path -LiteralPath $py) -and (Test-Path -LiteralPath $programa)) {
    try { & $py $programa parar | Out-Null } catch {}
  }
  Start-Sleep -Seconds 1
  Get-Process -Name 'python', 'pythonw' -ErrorAction SilentlyContinue |
    Where-Object { $_.Path -and $_.Path.StartsWith($c.Python, [StringComparison]::OrdinalIgnoreCase) } |
    Stop-Process -Force -ErrorAction SilentlyContinue
}

# Só LÊ o computador. Não muda nada.
function Get-DragaoDiagnostico {
  $so = Get-CimInstance Win32_OperatingSystem
  $pc = Get-CimInstance Win32_ComputerSystem
  $cpu = Get-CimInstance Win32_Processor | Select-Object -First 1
  $disco = Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='$($env:SystemDrive)'"
  $ram = [math]::Round($pc.TotalPhysicalMemory / 1GB, 1)
  $livre = [math]::Round($disco.FreeSpace / 1GB, 1)
  $build = [int]$so.BuildNumber
  $arq = $env:PROCESSOR_ARCHITECTURE
  if ($env:PROCESSOR_ARCHITEW6432) { $arq = $env:PROCESSOR_ARCHITEW6432 }
  $virtual = [bool]($pc.HypervisorPresent -or $cpu.VirtualizationFirmwareEnabled)
  $internet = Test-Internet
  $instalado = [bool](Find-Goose)

  $impede = @(); $avisos = @()
  if ($arq -ne 'AMD64') { $impede += "Processador $arq. Este instalador é para Windows de 64 bits comum (x64)." }
  if ($build -lt 17763) { $impede += 'Windows antigo demais. Precisa do Windows 10 atualizado ou do Windows 11.' }
  elseif ($build -lt 22000) { $avisos += 'Windows 10: ainda não testado. Pode funcionar.' }
  if ($ram -lt 3.5) { $impede += "Pouca memória ($ram GB)." }
  elseif ($ram -lt 7.5) { $avisos += "Memória justa ($ram GB). Pode ficar lento. Feche outros programas ao usar." }
  if (-not $instalado) {
    if ($livre -lt 2) { $impede += "Pouco espaço livre ($livre GB). Libere pelo menos 2 GB." }
    elseif ($livre -lt 5) { $avisos += "Pouco espaço livre ($livre GB)." }
  }
  if (-not $internet) { $impede += 'Sem internet (não consegui abrir o github.com).' }

  [pscustomobject]@{
    Windows = "$($so.Caption) (compilação $build)"
    Processador = "$($cpu.Name)".Trim()
    Arquitetura = $arq
    MemoriaGB = $ram
    EspacoLivreGB = $livre
    Virtualizacao = $virtual
    Internet = $internet
    GooseInstalado = $instalado
    Impede = @($impede)
    Avisos = @($avisos)
    PodeInstalar = ($impede.Count -eq 0)
  }
}

function Show-Diagnostico($d) {
  Write-Host "  Windows .........: $($d.Windows)"
  Write-Host "  Processador .....: $($d.Processador)"
  Write-Host "  Memória .........: $($d.MemoriaGB) GB"
  Write-Host "  Espaço livre ....: $($d.EspacoLivreGB) GB"
  Write-Host "  Virtualização ...: $(if ($d.Virtualizacao) {'ligada'} else {'desligada ou não informada (não é necessária agora)'})"
  Write-Host "  Internet ........: $(if ($d.Internet) {'funcionando'} else {'sem conexão'})"
  Write-Host ''
  foreach ($a in $d.Avisos) { Write-Aviso $a }
  foreach ($i in $d.Impede) { Write-Ruim $i }
  if ($d.PodeInstalar) { Write-Bom 'RESULTADO: PODE INSTALAR.' }
  else { Write-Ruim 'RESULTADO: AINDA NÃO DÁ. Veja o motivo acima.' }
}

# Teste de ponta a ponta em um Windows limpo (usado na nuvem do GitHub).
# NÃO rode no seu computador: ele instala e desinstala de verdade.
param(
  [Parameter(Mandatory)][string]$Pacote,
  [Parameter(Mandatory)][ValidateSet('instalar', 'desinstalar')][string]$Fase
)
$ErrorActionPreference = 'Stop'
if (-not $env:CI) { throw 'Este teste só roda na nuvem (variável CI ausente).' }
. (Join-Path $Pacote 'scripts\comum.ps1')
$c = Get-DragaoCaminhos
New-Item -ItemType Directory -Force -Path 'resultados' | Out-Null
$relatorio = Join-Path (Resolve-Path 'resultados') 'testes.txt'
$script:falhas = 0

function Assert([string]$nome, [bool]$ok) {
  $linha = if ($ok) { "APROVADO   $nome" } else { $script:falhas++; "REPROVADO  $nome" }
  Write-Host $linha
  Add-Content -LiteralPath $relatorio -Encoding utf8 -Value $linha
}
function Invoke-Script([string]$nome, [string[]]$argumentos = @()) {
  & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $Pacote "scripts\$nome") @argumentos | Out-Host
  return $LASTEXITCODE
}

if ($Fase -eq 'instalar') {
  Assert 'verificar-pc aprova a máquina' ((Invoke-Script 'verificar.ps1') -eq 0)
  Assert 'modo de teste termina sem erro' ((Invoke-Script 'instalar.ps1' @('-Teste')) -eq 0)
  Assert 'modo de teste não instala nada' (-not (Find-Goose))
  Assert 'modo de teste não cria arquivos' (-not (Test-Path -LiteralPath $c.Estado) -and -not (Test-Path -LiteralPath $c.Config))

  Assert 'instalação termina sem erro' ((Invoke-Script 'instalar.ps1' @('-Automatico', '-NaoAbrir')) -eq 0)
  Assert 'programa instalado' ([bool](Find-Goose))
  Assert 'configuração criada' (Test-Path -LiteralPath $c.Config)
  Assert 'modo que pergunta ligado' ([Environment]::GetEnvironmentVariable('GOOSE_MODE', 'User') -eq 'smart_approve')
  Assert 'atalhos criados' ((Test-Path -LiteralPath $c.Atalho) -and (Test-Path -LiteralPath $c.AtalhoIAs))
  Assert 'Python portátil instalado' (Test-Path -LiteralPath (Join-Path $c.Python 'pythonw.exe'))
  Assert 'Goose ligado ao Dragão' (([IO.File]::ReadAllText($c.Config)).StartsWith($c.BlocoConfig) -and (Test-Path -LiteralPath (Join-Path $c.Provedores 'custom_dragao.json')))
  $py = Join-Path $c.Python 'python.exe'
  & $py (Join-Path $PSScriptRoot 'test_dragao.py') | Out-Host
  Assert 'testes do conector no Python portátil' ($LASTEXITCODE -eq 0)
  & $py (Join-Path $PSScriptRoot 'conferir_rede.py') $c.App | Out-Host
  Assert 'conexão segura com as quatro IAs de verdade' ($LASTEXITCODE -eq 0)
  Start-Process -FilePath (Join-Path $c.Python 'pythonw.exe') -ArgumentList "`"$(Join-Path $c.App 'dragao.py')`" servir"
  $ligado = $false
  for ($i = 0; $i -lt 20 -and -not $ligado; $i++) {
    Start-Sleep -Seconds 1
    $ligado = try { (Invoke-RestMethod -Uri 'http://127.0.0.1:47821/saude' -TimeoutSec 3).app -eq 'dragao-azul' } catch { $false }
  }
  Assert 'ajudante liga' $ligado
  Stop-Dragao $c
  $resposta = try { Invoke-RestMethod -Uri 'http://127.0.0.1:47821/saude' -TimeoutSec 3 } catch { $null }
  Assert 'ajudante desliga' (-not $resposta)
  # O mesmo que o clique no atalho "Dragão Azul".
  $atalho = (New-Object -ComObject WScript.Shell).CreateShortcut($c.Atalho)
  Start-Process -FilePath $atalho.TargetPath -ArgumentList $atalho.Arguments -WorkingDirectory $atalho.WorkingDirectory
  $abriu = $false
  for ($i = 0; $i -lt 40 -and -not $abriu; $i++) {
    Start-Sleep -Seconds 1
    $vivo = try { (Invoke-RestMethod -Uri 'http://127.0.0.1:47821/saude' -TimeoutSec 3).app -eq 'dragao-azul' } catch { $false }
    $abriu = $vivo -and [bool](Get-Process -Name 'Goose' -ErrorAction SilentlyContinue)
  }
  Assert 'o atalho liga o ajudante e abre o programa' $abriu
  Start-Sleep -Seconds 10
  Get-Process -Name 'Goose', 'goosed' -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
  Stop-Dragao $c
  Assert 'três habilidades copiadas' (@(Get-ChildItem -Path (Join-Path $c.Habilidades 'dragao-*\SKILL.md')).Count -eq 3)
  Assert 'instruções em português' (Test-Path -LiteralPath $c.Dicas[0])
  Assert 'pasta de trabalho com exemplos' (Test-Path -LiteralPath (Join-Path $c.Trabalho 'Como pedir.txt'))

  $antes = (Get-FileHash -LiteralPath $c.Config).Hash
  $itens = @((Get-Content -LiteralPath $c.Estado -Raw -Encoding utf8 | ConvertFrom-Json).criados).Count
  Assert 'rodar de novo termina sem erro' ((Invoke-Script 'instalar.ps1' @('-Automatico', '-NaoAbrir')) -eq 0)
  Assert 'rodar de novo não altera a configuração' ((Get-FileHash -LiteralPath $c.Config).Hash -eq $antes)
  $depois = @((Get-Content -LiteralPath $c.Estado -Raw -Encoding utf8 | ConvertFrom-Json).criados).Count
  Assert 'rodar de novo não duplica registros' ($depois -eq $itens)
}
else {
  $documento = Join-Path $c.Trabalho 'meu-documento.txt'
  Set-Content -LiteralPath $documento -Value 'documento da pessoa'
  Assert 'pedir-ajuda termina sem erro' ((Invoke-Script 'ajuda.ps1' @('-Automatico')) -eq 0)
  $ajuda = Join-Path ([Environment]::GetFolderPath('Desktop')) 'pedido-de-ajuda.txt'
  Assert 'relatório de ajuda criado' (Test-Path -LiteralPath $ajuda)
  Assert 'relatório não mostra a pasta do usuário' (-not (Select-String -LiteralPath $ajuda -SimpleMatch $env:USERPROFILE -Quiet))
  Copy-Item -LiteralPath $ajuda -Destination 'resultados'
  Copy-Item -LiteralPath $c.Registro -Destination 'resultados'

  Assert 'desinstalação termina sem erro' ((Invoke-Script 'desinstalar.ps1' @('-Automatico')) -eq 0)
  Assert 'programa removido' (-not (Find-Goose))
  Assert 'atalhos removidos' (-not (Test-Path -LiteralPath $c.Atalho) -and -not (Test-Path -LiteralPath $c.AtalhoIAs))
  Assert 'programa do Dragão removido' (-not (Test-Path -LiteralPath $c.App) -and -not (Test-Path -LiteralPath $c.Python))
  Assert 'chaves apagadas' (-not (Test-Path -LiteralPath (Join-Path $c.Dados 'chaves.dat')))
  Assert 'Goose desligado do Dragão' (-not (([IO.File]::ReadAllText($c.Config)).Contains('custom_dragao')))
  Assert 'modo anterior restaurado' (-not [Environment]::GetEnvironmentVariable('GOOSE_MODE', 'User'))
  Assert 'documentos da pessoa preservados' (Test-Path -LiteralPath $documento)
}

if ($script:falhas) { Write-Host "$($script:falhas) teste(s) reprovado(s)."; exit 1 }
exit 0

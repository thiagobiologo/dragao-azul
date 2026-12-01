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
  Assert 'atalho criado' (Test-Path -LiteralPath $c.Atalho)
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
  Assert 'atalho removido' (-not (Test-Path -LiteralPath $c.Atalho))
  Assert 'modo anterior restaurado' (-not [Environment]::GetEnvironmentVariable('GOOSE_MODE', 'User'))
  Assert 'documentos da pessoa preservados' (Test-Path -LiteralPath $documento)
}

if ($script:falhas) { Write-Host "$($script:falhas) teste(s) reprovado(s)."; exit 1 }
exit 0

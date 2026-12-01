# Dragão Azul - monta um relatório SEM senhas e SEM chaves para pedir ajuda.
param([switch]$Automatico)
. (Join-Path $PSScriptRoot 'comum.ps1')
$c = Get-DragaoCaminhos

function Hide-Pessoal([string]$t) {
  $t = $t -replace [regex]::Escape($env:USERPROFILE), '<minha pasta>'
  if ($env:USERNAME) { $t = $t -replace [regex]::Escape($env:USERNAME), '<usuario>' }
  # qualquer sequência comprida que pareça uma chave
  $t -replace '(AIza|sk-|gsk_|nvapi-)[A-Za-z0-9_\-]{10,}', '<chave escondida>'
}

try {
  Write-Titulo 'Dragão Azul - Pedir ajuda'
  $d = Get-DragaoDiagnostico
  Show-Diagnostico $d
  $linhas = @('RELATORIO DO DRAGAO AZUL (sem senhas e sem chaves)', "Data: $(Get-Date -Format 'dd/MM/yyyy HH:mm')", '')
  $linhas += ($d | Format-List | Out-String)
  $linhas += "Goose encontrado: $([bool](Find-Goose))"
  $linhas += "Modo de seguranca: $([Environment]::GetEnvironmentVariable('GOOSE_MODE','User'))"
  $linhas += "Configuracao existe: $(Test-Path -LiteralPath $c.Config)"
  $linhas += "Atalho existe: $(Test-Path -LiteralPath $c.Atalho)"
  $linhas += "Programa do Dragao existe: $(Test-Path -LiteralPath (Join-Path $c.App 'dragao.py'))"
  $ligado = try { (Invoke-RestMethod -Uri 'http://127.0.0.1:47821/saude' -TimeoutSec 3).app -eq 'dragao-azul' } catch { $false }
  $linhas += "Ajudante ligado agora: $ligado"
  $conexoes = Join-Path $c.Dados 'gateway.log'
  if (Test-Path -LiteralPath $conexoes) { $linhas += ''; $linhas += 'Ultimas conexoes com as IAs:'; $linhas += Get-Content -LiteralPath $conexoes -Encoding utf8 -Tail 30 }
  $linhas += ''
  $linhas += 'Ultimas linhas do registro de instalacao:'
  if (Test-Path -LiteralPath $c.Registro) { $linhas += Get-Content -LiteralPath $c.Registro -Encoding utf8 -Tail 30 }
  else { $linhas += '(sem registro)' }

  $destino = Join-Path ([Environment]::GetFolderPath('Desktop')) 'pedido-de-ajuda.txt'
  Set-Content -LiteralPath $destino -Encoding utf8 -Value (Hide-Pessoal ($linhas -join "`r`n"))
  Write-Host ''
  Write-Bom 'Criei o arquivo "pedido-de-ajuda.txt" na área de trabalho.'
  Write-Host '  Mande esse arquivo para quem te enviou o Dragão Azul.'
  if (-not $Automatico) { Start-Process notepad.exe -ArgumentList "`"$destino`"" }
  exit 0
} catch {
  Write-Ruim "Não consegui montar o relatório: $($_.Exception.Message)"
  exit 1
}

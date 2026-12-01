# Dragão Azul - desinstalar. NUNCA apaga os documentos da pasta "Dragao Azul".
param([switch]$Automatico)
. (Join-Path $PSScriptRoot 'comum.ps1')
$c = Get-DragaoCaminhos

try {
  Write-Titulo 'Dragão Azul - Desinstalar'
  Write-Host '  Seus documentos na pasta "Dragao Azul" NÃO serão apagados.'
  if (-not $Automatico) {
    $r = Read-Host '  Quer mesmo desinstalar? Digite SIM e aperte ENTER'
    if ($r.Trim().ToUpper() -ne 'SIM') { Write-Bom 'Nada foi alterado.'; exit 0 }
  }
  if (-not (Test-Path -LiteralPath $c.Estado)) {
    Write-Aviso 'Não achei o registro da instalação. Não vou apagar nada por conta própria.'
    Write-Host '  Para remover o programa: Configurações > Aplicativos > Goose > Desinstalar.'
    exit 0
  }
  $e = Get-Content -LiteralPath $c.Estado -Raw -Encoding utf8 | ConvertFrom-Json

  Get-Process -Name 'Goose' -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue

  if ($e.instalouGoose) {
    $goose = Find-Goose
    if ($goose) {
      $remover = Join-Path (Split-Path $goose -Parent) 'Uninstall Goose.exe'
      if (Test-Path -LiteralPath $remover) {
        Start-Process -FilePath $remover -ArgumentList '/currentuser', '/S' -Wait
        for ($i = 0; $i -lt 30 -and (Find-Goose); $i++) { Start-Sleep -Seconds 2 }
      }
    }
    if (Find-Goose) { Write-Aviso 'O programa ainda aparece. Remova em Configurações > Aplicativos > Goose.' }
    else { Write-Bom 'Programa removido.' }
  } else {
    Write-Bom 'O Goose já existia antes do Dragão Azul, então ele fica.'
  }

  if ($e.mudouModo) {
    $anterior = if ($e.modoAnterior) { [string]$e.modoAnterior } else { $null }
    [Environment]::SetEnvironmentVariable('GOOSE_MODE', $anterior, 'User')
  }
  foreach ($arquivo in @($e.criados)) {
    # A configuração pode guardar escolhas suas; ela e suas conversas ficam.
    if ($arquivo -and $arquivo -ne $c.Config -and (Test-Path -LiteralPath $arquivo)) {
      Remove-Item -LiteralPath $arquivo -Force
    }
  }
  if (Test-Path -LiteralPath $c.Atalho) { Remove-Item -LiteralPath $c.Atalho -Force }
  Remove-Item -LiteralPath $c.Estado -Force

  Write-Bom 'Dragão Azul desinstalado.'
  Write-Host "  Ficaram: seus documentos em $($c.Trabalho) e as conversas/configurações do Goose."
  Write-Host '  Se criou uma chave de IA, pode apagá-la no mesmo site onde criou.'
  exit 0
} catch {
  Write-Ruim "Não consegui desinstalar tudo: $($_.Exception.Message)"
  exit 1
}

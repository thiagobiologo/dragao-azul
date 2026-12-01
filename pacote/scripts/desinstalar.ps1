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
  Stop-Dragao $c

  # Desliga o Goose do Dragão sem apagar outras escolhas.
  if (Test-Path -LiteralPath $c.Config) {
    $texto = [IO.File]::ReadAllText($c.Config)
    $limpo = $texto -replace '(?m)^active_provider:\s*custom_dragao\s*\r?\n', ''
    $limpo = $limpo -replace '(?m)^  custom_dragao:\s*\r?\n(    .*\r?\n)+', ''
    $limpo = $limpo -replace '(?m)^providers:\s*(\{\})?\s*\r?\n(?=\S|\z)', ''
    if ($limpo -ne $texto) { [IO.File]::WriteAllText($c.Config, $limpo, (New-Object Text.UTF8Encoding($false))) }
  }
  $definicao = Join-Path $c.Provedores 'custom_dragao.json'
  if (Test-Path -LiteralPath $definicao) { Remove-Item -LiteralPath $definicao -Force }
  foreach ($pasta in @($c.App, $c.Python)) {
    if (Test-Path -LiteralPath $pasta) { Remove-Item -LiteralPath $pasta -Recurse -Force }
  }
  # Apaga as chaves guardadas e os registros do Dragão.
  foreach ($nome in 'chaves.dat', 'chaves.tmp', 'segredo.txt', 'app.json', 'uso.json', 'gateway.log', 'gateway.log.antigo') {
    $arquivo = Join-Path $c.Dados $nome
    if (Test-Path -LiteralPath $arquivo) { Remove-Item -LiteralPath $arquivo -Force }
  }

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
  foreach ($atalho in @($c.Atalho, $c.AtalhoIAs)) {
    if (Test-Path -LiteralPath $atalho) { Remove-Item -LiteralPath $atalho -Force }
  }
  Remove-Item -LiteralPath $c.Estado -Force

  Write-Bom 'Dragão Azul desinstalado.'
  Write-Host "  Ficaram: seus documentos em $($c.Trabalho) e as conversas/configurações do Goose."
  Write-Host '  As chaves guardadas aqui foram apagadas. Você também pode apagá-las nos sites onde criou.'
  exit 0
} catch {
  Write-Ruim "Não consegui desinstalar tudo: $($_.Exception.Message)"
  exit 1
}

# Dragão Azul - verificar o computador (só leitura).
. (Join-Path $PSScriptRoot 'comum.ps1')

try {
  Write-Titulo 'Dragão Azul - Este computador aguenta?'
  Write-Host '  Olhando o computador. Nada será alterado...'
  Write-Host ''
  $d = Get-DragaoDiagnostico
  Show-Diagnostico $d
  Write-Host ''
  Write-Host '  Dica: se precisar de ajuda, tire uma foto desta janela.'
  if ($d.PodeInstalar) { exit 0 } else { exit 2 }
} catch {
  Write-Ruim "Não consegui verificar: $($_.Exception.Message)"
  exit 1
}

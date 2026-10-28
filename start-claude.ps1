# ============================================================
# OmniRoute + Claude Code - Script de démarrage
# ============================================================
# Passerelle  : http://localhost:20128/v1
# Clé API     : sk-aee39196104cc698-8d99ab-1d165ced
# Modèle      : Claude Free (via OmniRoute combo)
# ============================================================

$env:ANTHROPIC_BASE_URL = "http://localhost:20128/v1"
$env:ANTHROPIC_API_KEY  = "sk-aee39196104cc698-8d99ab-1d165ced"

Write-Host ""
Write-Host "=============================================" -ForegroundColor Cyan
Write-Host "  Claude Code  x  OmniRoute" -ForegroundColor Cyan
Write-Host "=============================================" -ForegroundColor Cyan
Write-Host "  Base URL : $env:ANTHROPIC_BASE_URL" -ForegroundColor Green
Write-Host "  Modele   : Claude Free" -ForegroundColor Green
Write-Host "=============================================" -ForegroundColor Cyan
Write-Host ""

# Démarre Claude Code en mode interactif avec le modèle OmniRoute
claude --model claude-free

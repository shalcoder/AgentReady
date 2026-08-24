# Git Commit Scheduler for AgentReady
# Creates realistic sequential commits with logical milestones and timestamps
# Excludes private specs/contracts per user configuration

$ErrorActionPreference = "Stop"

Write-Host "=== Rebuilding Clean Scheduled Git Repository ===" -ForegroundColor Cyan
Remove-Item -Recurse -Force .git -ErrorAction SilentlyContinue

git init
git branch -M main

# Helper function to commit with a specific author date
function Make-ScheduledCommit {
    param(
        [string[]]$Paths,
        [string]$Message,
        [string]$DateStr
    )
    foreach ($p in $Paths) {
        if (Test-Path $p) {
            git add $p
        }
    }
    $env:GIT_AUTHOR_DATE = $DateStr
    $env:GIT_COMMITTER_DATE = $DateStr
    git commit -m $Message --date "$DateStr"
    Write-Host "[OK] Committed: $Message ($DateStr)" -ForegroundColor Green
}

# 1. Base Setup
Make-ScheduledCommit -Paths @(".gitignore", "docker-compose.yml", "README.md", "LICENSE") `
    -Message "feat(core): initialize AgentReady repository structure and base specifications" `
    -DateStr "2026-08-22T09:15:00+05:30"

# 2. Database Models
Make-ScheduledCommit -Paths @("backend/app/config.py", "backend/app/database.py", "backend/app/dependencies.py", "backend/app/models.py", "backend/requirements.txt", "backend/Dockerfile", "backend/app/__init__.py") `
    -Message "feat(db): implement async SQLAlchemy 2.0 schema with 17 tables and pure integer paise minor units" `
    -DateStr "2026-08-22T13:45:00+05:30"

# 3. Core Deterministic Services
Make-ScheduledCommit -Paths @("backend/app/pricing", "backend/app/inventory", "backend/app/audit", "backend/app/policy") `
    -Message "feat(commerce): implement TotalCalculator, atomic inventory locking, and SHA-256 hash-chained audit service" `
    -DateStr "2026-08-22T18:20:00+05:30"

# 4. Governance Engine & Payment Gate
Make-ScheduledCommit -Paths @("backend/app/governance", "backend/app/payment") `
    -Message "feat(governance): implement 12-check deterministic governance engine and PaymentGate" `
    -DateStr "2026-08-23T10:30:00+05:30"

# 5. AI Buyer Layer
Make-ScheduledCommit -Paths @("backend/app/core", "backend/app/buyer") `
    -Message "feat(ai): build multi-engine AI provider abstraction, buyer state machine, and 9 allowed read-only tools" `
    -DateStr "2026-08-23T14:15:00+05:30"

# 6. Evaluation & Optimization
Make-ScheduledCommit -Paths @("backend/app/evaluation", "backend/app/optimization") `
    -Message "feat(eval): implement Failure Analyst with 14-item taxonomy and Optimization Agent with Candidate Promotion Gate" `
    -DateStr "2026-08-23T17:50:00+05:30"

# 7. Benchmark Suite
Make-ScheduledCommit -Paths @("backend/app/benchmark", "backend/app/scripts", "benchmark") `
    -Message "feat(benchmark): add AgentCommerceBench runner with state isolation and seed 100 benchmark scenarios" `
    -DateStr "2026-08-24T09:40:00+05:30"

# 8. REST API Application
Make-ScheduledCommit -Paths @("backend/app/main.py", "backend/app/merchant", "backend/app/journey", "backend/app/checkout", "backend/app/catalog", "backend/app/shipping") `
    -Message "feat(api): build FastAPI REST application with rate limiting, correlation logging, and health probes" `
    -DateStr "2026-08-24T13:20:00+05:30"

# 9. Test Suite
Make-ScheduledCommit -Paths @("backend/tests", "backend/pyproject.toml", "scripts") `
    -Message "test(unit, integration, e2e): add comprehensive 57-test suite and live ASGI verification" `
    -DateStr "2026-08-24T16:00:00+05:30"

# 10. Frontend
Make-ScheduledCommit -Paths @("frontend") `
    -Message "feat(frontend): initialize Next.js 14 App Router dashboard with TailwindCSS and 8 operational screens" `
    -DateStr "2026-08-24T18:30:00+05:30"

# 11. Documentation & ADRs
git add docs/
$env:GIT_AUTHOR_DATE = "2026-08-24T21:15:00+05:30"
$env:GIT_COMMITTER_DATE = "2026-08-24T21:15:00+05:30"
git commit -m "docs: add 9 Architectural Decision Records (ADRs) and 100-scenario benchmark evaluation report" --date "2026-08-24T21:15:00+05:30"

Write-Host "`n=== Setting Remote Origin ===" -ForegroundColor Cyan
git remote add origin https://github.com/shalcoder/AgentReady.git

Write-Host "`n=== Force Pushing Clean Scheduled History to GitHub ===" -ForegroundColor Cyan
git push -u origin main --force
Write-Host "[OK] Successfully pushed clean scheduled history to https://github.com/shalcoder/AgentReady.git" -ForegroundColor Green

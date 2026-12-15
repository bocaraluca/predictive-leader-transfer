# Runs one validation scenario from start to end:
#   1. starts the cluster and checks that writes are fast enough (disk OK)
#   2. runs the 4 variants x 5 repetitions
#   3. runs the analysis and saves it to results/validation/<scenario>/analysis.txt
# Usage (from the project folder, with .venv active):
#   .\run_validation.ps1 net-gradual
param([string]$Scenario = "net-gradual")

# etcd data in memory, see docker-compose.memory.yml
docker compose -f docker-compose.yml -f docker-compose.memory.yml up -d
Start-Sleep -Seconds 10

Write-Host "Checking that the cluster is healthy (30 s of writes) ..."
python scripts/workload.py --duration 30 --endpoints http://localhost:22379,http://localhost:32379 --out results/test_disk.csv
$median = python -c "import csv,statistics;print(statistics.median(float(r['latency_ms']) for r in csv.DictReader(open('results/test_disk.csv'))))"
Remove-Item results/test_disk.csv
if ([double]$median -gt 150) {
    Write-Host "The cluster is too slow (median $median ms, should be about 50 ms). Nothing was run."
    exit 1
}
Write-Host "Cluster OK (median $median ms)."

Remove-Item -Recurse -Force "results/validation/$Scenario" -ErrorAction SilentlyContinue
foreach ($rep in 1..5) {
    foreach ($mode in "none", "reactive", "predictive", "logistic") {
        python scripts/run_experiment.py --scenario $Scenario --mode $mode --rep $rep --threshold-mode noise --results-dir results/validation
    }
}

python scripts/analyze.py --results-dir results/validation --scenario $Scenario --plot-rep 1 | Tee-Object "results/validation/$Scenario/analysis.txt"
Write-Host "Done: results/validation/$Scenario"

"""
Testa o scrap na API real: login -> status -> run-now -> espera -> status/runs de novo.
Salva os dados retornados em apps/api/test_output/ (JSON + TXT) para conferência em desenvolvimento.

Uso (API rodando):
  Na raiz: PYTHONPATH=apps/api API_URL=http://localhost:8001 ADMIN_PASSWORD=xxx python -m app.scripts.test_scraper_api
  Em apps/api: PYTHONPATH=. API_URL=http://localhost:8001 ADMIN_PASSWORD=xxx python -m app.scripts.test_scraper_api
"""
import json
import os
import sys
import time
from datetime import datetime

import requests

API_URL = os.environ.get("API_URL", "http://localhost:8001").rstrip("/")
ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@tubequant.com")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")
WAIT_SECONDS = int(os.environ.get("SCRAPER_TEST_WAIT", "3"))

SCRAPER = "youtube_trending_scraper"

# Pasta de saída em desenvolvimento (relativa a apps/api)
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "test_output")


def ensure_output_dir():
    path = os.path.abspath(OUTPUT_DIR)
    os.makedirs(path, exist_ok=True)
    return path


def save_results(out_dir: str, run_now_response: dict, status_after: list, runs: list):
    ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    base = os.path.join(out_dir, f"scraper_test_{ts}")

    payload = {
        "timestamp_utc": datetime.utcnow().isoformat() + "Z",
        "run_now_response": run_now_response,
        "status_after_run": status_after,
        "runs_after_run": runs,
    }

    json_path = base + ".json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    print(f"Dados salvos (JSON): {json_path}")

    txt_path = base + ".txt"
    with open(txt_path, "w", encoding="utf-8") as f:
        f.write("=== SCRAPER API TEST OUTPUT ===\n\n")
        f.write(f"Timestamp: {payload['timestamp_utc']}\n\n")
        f.write("--- run_now response ---\n")
        f.write(json.dumps(run_now_response, indent=2, ensure_ascii=False) + "\n\n")
        f.write("--- status after run ---\n")
        f.write(json.dumps(status_after, indent=2, ensure_ascii=False) + "\n\n")
        f.write("--- runs (últimas execuções) ---\n")
        f.write(json.dumps(runs, indent=2, ensure_ascii=False) + "\n")
    print(f"Dados salvos (TXT):  {txt_path}")
    return json_path, txt_path


def main():
    if not ADMIN_PASSWORD:
        print("Defina ADMIN_PASSWORD. Ex.: ADMIN_PASSWORD=xxx python -m app.scripts.test_scraper_api")
        sys.exit(1)

    out_dir = ensure_output_dir()
    print(f"API: {API_URL}")
    print(f"Login: {ADMIN_EMAIL}")
    print(f"Após run-now, aguardando {WAIT_SECONDS}s antes de buscar status/runs...")
    print()

    # Login
    r = requests.post(
        f"{API_URL}/api/auth/login",
        json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
        timeout=10,
    )
    if r.status_code != 200:
        print(f"Login falhou: {r.status_code} {r.text[:200]}")
        sys.exit(1)
    token = r.json().get("access_token")
    if not token:
        print("Resposta de login sem access_token")
        sys.exit(1)
    headers = {"Authorization": f"Bearer {token}"}

    # Status antes
    r = requests.get(f"{API_URL}/api/admin/scrapers/status", headers=headers, timeout=10)
    if r.status_code != 200:
        print(f"GET status falhou: {r.status_code} {r.text[:200]}")
        sys.exit(1)
    status_list = r.json()
    if SCRAPER not in [s.get("name") for s in status_list]:
        print(f"Scraper {SCRAPER} não está na lista.")
        sys.exit(1)

    # Run now
    r = requests.post(
        f"{API_URL}/api/admin/scrapers/{SCRAPER}/run-now",
        headers=headers,
        timeout=30,
    )
    if r.status_code != 200:
        print(f"POST run-now falhou: {r.status_code} {r.text[:200]}")
        sys.exit(1)
    run_now_response = r.json()
    executed = run_now_response.get("executed")
    status = run_now_response.get("status")
    items = run_now_response.get("items_collected", 0)
    message = run_now_response.get("message", "")

    print(f"Run-now: executed={executed}, status={status}, items_collected={items}, message={message}")

    # Esperar alguns segundos para a run estar registrada e poder conferir os dados
    time.sleep(WAIT_SECONDS)

    # Status e runs depois (dados retornados para ter certeza)
    r_status = requests.get(f"{API_URL}/api/admin/scrapers/status", headers=headers, timeout=10)
    status_after = r_status.json() if r_status.status_code == 200 else []

    r_runs = requests.get(
        f"{API_URL}/api/admin/scrapers/{SCRAPER}/runs?limit=10",
        headers=headers,
        timeout=10,
    )
    runs = r_runs.json() if r_runs.status_code == 200 else []

    # Salvar em JSON e TXT para conferência em desenvolvimento
    save_results(out_dir, run_now_response, status_after, runs)

    if executed and status == "success":
        print("Scrap OK: execução concluída com sucesso. Dados salvos em test_output/.")
    elif status == "already_running":
        print("Scrap: lock em uso (already_running). Dados salvos em test_output/.")
    else:
        print(f"Scrap: status={status}. Dados salvos em test_output/.")
    sys.exit(0 if (executed and status == "success") else 1)


if __name__ == "__main__":
    main()

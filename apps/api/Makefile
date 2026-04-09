# Makefile para testes e qualidade do código

.PHONY: test test-unit test-integration test-api test-all coverage lint format clean

# Variáveis
PYTHON := python3
PYTEST := pytest
TEST_DIR := tests
COVERAGE_FILE := coverage.xml
COVERAGE_HTML := htmlcov

# Testes
test:
	$(PYTEST) $(TEST_DIR) -v

test-unit:
	$(PYTEST) $(TEST_DIR) -m "unit" -v

test-integration:
	$(PYTEST) $(TEST_DIR) -m "integration" -v

test-api:
	$(PYTEST) $(TEST_DIR) -m "api" -v

test-service:
	$(PYTEST) $(TEST_DIR) -m "service" -v

test-repository:
	$(PYTEST) $(TEST_DIR) -m "repository" -v

test-all:
	$(PYTEST) $(TEST_DIR) -v --tb=short

test-slow:
	$(PYTEST) $(TEST_DIR) -m "slow" -v

test-not-slow:
	$(PYTEST) $(TEST_DIR) -m "not slow" -v

# Coverage
coverage:
	$(PYTEST) $(TEST_DIR) --cov=app --cov-report=xml --cov-report=html --cov-report=term-missing

coverage-unit:
	$(PYTEST) $(TEST_DIR) -m "unit" --cov=app --cov-report=xml --cov-report=html

coverage-integration:
	$(PYTEST) $(TEST_DIR) -m "integration" --cov=app --cov-report=xml --cov-report=html

# Qualidade do código
lint:
	flake8 app/ tests/ --max-line-length=100 --extend-ignore=E203,W503
	mypy app/ --ignore-missing-imports --no-strict-optional --warn-unused-ignores

format:
	black app/ tests/ --line-length=100
	isort app/ tests/ --profile black

# Verificação de tipos
type-check:
	mypy app/ --strict

# Segurança
security:
	bandit -r app/ -f json -o security-report.json

# Limpeza
clean:
	find . -type f -name "*.pyc" -delete
	find . -type d -name "__pycache__" -delete
	find . -type d -name "*.egg-info" -exec rm -rf {} +
	find . -type f -name ".coverage" -delete
	rm -rf $(COVERAGE_HTML)
	rm -f $(COVERAGE_FILE)
	rm -f security-report.json

# Setup para desenvolvimento (Whisper/torch CPU antes do resto — igual ao Dockerfile)
setup-dev:
	pip install -r requirements-whisper.txt
	pip install -r requirements.txt
	pip install -r requirements-dev.txt
	pre-commit install

# Execução de testes específicos
test-earnings:
	$(PYTEST) $(TEST_DIR)/test_earnings_estimator.py -v

test-proxy:
	$(PYTEST) $(TEST_DIR)/test_proxy_service.py -v

test-hybrid:
	$(PYTEST) $(TEST_DIR)/test_hybrid_data_service.py -v

test-timescaledb:
	$(PYTEST) $(TEST_DIR)/test_timescaledb_service.py -v

test-cpm:
	$(PYTEST) $(TEST_DIR)/test_cpm_repository.py -v

test-growth:
	$(PYTEST) $(TEST_DIR)/test_growth_projection_service.py -v

# Testes de API
test-api-earnings:
	$(PYTEST) $(TEST_DIR)/test_earnings_api.py -v

test-api-infrastructure:
	$(PYTEST) $(TEST_DIR)/test_infrastructure_api.py -v

# Relatório de cobertura
coverage-report:
	@echo "Coverage report generated in $(COVERAGE_HTML)/index.html"

# Verificação completa de qualidade
check: lint type-check test

# CI/CD pipeline
ci: lint type-check coverage

# Help
help:
	@echo "Available targets:"
	@echo "  test              - Run all tests"
	@echo "  test-unit         - Run unit tests only"
	@echo "  test-integration  - Run integration tests only"
	@echo "  test-api          - Run API tests only"
	@echo "  test-service      - Run service tests only"
	@echo "  test-repository   - Run repository tests only"
	@echo "  coverage          - Run tests with coverage"
	@echo "  lint              - Run linting (flake8 + mypy)"
	@echo "  format            - Format code (black + isort)"
	@echo "  type-check        - Run type checking (mypy)"
	@echo "  security          - Run security check (bandit)"
	@echo "  clean             - Clean cache and build files"
	@echo "  check             - Run lint, type-check and tests"
	@echo "  ci                - Run CI pipeline (lint, type-check, coverage)"

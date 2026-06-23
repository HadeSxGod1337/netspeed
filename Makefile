.PHONY: install lint type-check test check fmt clean

# Install package with development dependencies
install:
	pip install -e ".[dev]"

# Run linter
lint:
	python -m ruff check .

# Fix auto-fixable lint issues
fmt:
	python -m ruff check . --fix
	python -m ruff format .

# Static type checking
type-check:
	python -m mypy src/

# Run tests with verbose output
test:
	python -m pytest tests/ -v --tb=short

# Run all checks (CI equivalent)
check: lint type-check test

# Remove build artifacts
clean:
	python -m ruff clean 2>/dev/null || true
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "*.egg-info" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".mypy_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "dist" -exec rm -rf {} + 2>/dev/null || true

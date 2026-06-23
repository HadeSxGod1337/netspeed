"""Project-wide constants — single source of truth for defaults and limits."""

# HTTP benchmark defaults
DEFAULT_REQUESTS: int = 10
DEFAULT_TIMEOUT: float = 30.0

# CLI validation bounds
MAX_REQUESTS: int = 100
MIN_TIMEOUT: float = 1.0

# Statistics
P95: float = 0.95

# Unit conversion
BYTES_PER_MB: float = 1024.0 * 1024.0

# URL validation
ALLOWED_SCHEMES: frozenset[str] = frozenset({"http", "https"})

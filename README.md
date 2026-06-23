# netspeed

[![CI](https://github.com/HadeSxGod1337/netspeed/actions/workflows/ci.yml/badge.svg)](https://github.com/HadeSxGod1337/netspeed/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Делает N последовательных HTTP-запросов к указанному URL и считает скорость скачивания.

```
$ netspeed https://speed.hetzner.de/100MB.bin

  Request Log
 ──────────────────────────────────────────────────
  #   Size (MB)   Time (s)   Speed (MB/s)   Status
  1    100.000      9.611       10.40          OK
  2    100.000      9.842       10.16          OK
  3    100.000      9.695       10.31          OK
  ...
  10   100.000      9.723       10.28          OK

 ╭──────────── Summary ─────────────╮
 │ Avg speed    10.31 MB/s          │
 │ Total DL     1000.00 MB          │
 │ Requests     10/10               │
 │                                  │
 │   Mean     9.701 s               │
 │   Median   9.710 s               │
 │   p95      9.842 s               │
 │   Stdev    0.091 s               │
 │   Min      9.611 s               │
 │   Max      9.842 s               │
 ╰──────────────────────────────────╯
```

## Установка

```bash
pip install git+https://github.com/HadeSxGod1337/netspeed.git
```

Python 3.11+, зависимости: `httpx`, `rich`, `typer`.

> **Windows:** если после установки `netspeed` не находится, значит папка со скриптами Python не добавлена в `PATH`. Можно запускать через `python -m netspeed` - работает всегда.

## Использование

```bash
netspeed <URL>
```

URL должен быть `http://` или `https://`. Лучше брать что-то тяжёлое, так как на мелких файлах погрешность будет большой.

### Опции

| Флаг | По умолчанию | Описание |
|------|-------------|----------|
| `-n`, `--requests` | 10 | Количество запросов (макс. 100) |
| `-t`, `--timeout` | 30 | Таймаут одного запроса в секундах (мин. 1) |
| `-o`, `--output` | `pretty` | Формат вывода: `pretty` или `json` |
| `-s`, `--save` | - | Сохранить результаты в `reports/netspeed_<timestamp>.json` |
| `-v`, `--verbose` | - | Показать отладочные логи в stderr |

### Примеры

```bash
# 20 запросов с таймаутом 60 секунд
netspeed -n 20 -t 60 https://speed.hetzner.de/100MB.bin

# JSON в stdout - удобно для скриптов и CI
netspeed -o json https://speed.hetzner.de/100MB.bin | jq '.stats.mean_speed_mbps'

# Сохранить отчёт в reports/netspeed_<timestamp>.json
netspeed --save https://speed.hetzner.de/100MB.bin

# Комбо: JSON в stdout и копия в файл
netspeed -o json --save https://speed.hetzner.de/100MB.bin
```

Или через `python -m netspeed`.

### JSON-формат

```json
{
  "stats": {
    "total_requests": 10,
    "successful": 10,
    "failed": 0,
    "total_mb": 1000.0,
    "mean_speed_mbps": 10.31,
    "mean_time_s": 9.701,
    "median_time_s": 9.710,
    "p95_time_s": 9.842,
    "stdev_time_s": 0.091,
    "min_time_s": 9.611,
    "max_time_s": 9.842
  },
  "requests": [
    {
      "index": 1,
      "success": true,
      "bytes": 104857600,
      "elapsed_s": 9.611,
      "speed_mbps": 10.40,
      "error": null
    }
  ]
}
```

### Как считается скорость

`mean_speed_mbps` - это `total_mb / total_elapsed`, то есть суммарный объём делённый на суммарное время всех успешных запросов. Не среднее от per-request скоростей. При однородных запросах разницы почти нет, но это честнее.

### Коды выхода

| Код | Когда |
|-----|-------|
| `0` | Все запросы успешны |
| `1` | Один или несколько запросов упали |

## Разработка

```bash
git clone https://github.com/HadeSxGod1337/netspeed.git
cd netspeed
pip install -e ".[dev]"

make check   # lint + mypy + тесты
make test    # только тесты
make fmt     # автоформат (ruff)
```

Для coverage:

```bash
pip install pytest-cov
pytest --cov=netspeed --cov-report=term-missing
```

## Лицензия

[MIT](LICENSE)

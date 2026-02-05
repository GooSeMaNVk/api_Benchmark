"""
Гибкий бенчмарк API: N запросов на каждый роут, статистика времени ответа, диаграммы.
Запуск: python api_benchmark.py
Или:    python api_benchmark.py --urls "https://..." "https://..." --requests 500
"""

import time
import argparse
import json
from pathlib import Path
from dataclasses import dataclass, field
from typing import List, Optional

try:
    import requests
except ImportError:
    print("Установите requests: pip install requests")
    exit(1)

try:
    import matplotlib.pyplot as plt
    import matplotlib
    matplotlib.use("Agg")
except ImportError:
    print("Установите matplotlib: pip install matplotlib")
    exit(1)


@dataclass
class RouteStats:
    """Статистика по одному роуту."""
    url: str
    request_count: int
    times_ms: List[float] = field(default_factory=list)
    errors: int = 0

    @property
    def min_ms(self) -> float:
        return min(self.times_ms) if self.times_ms else 0.0

    @property
    def avg_ms(self) -> float:
        return sum(self.times_ms) / len(self.times_ms) if self.times_ms else 0.0

    @property
    def max_ms(self) -> float:
        return max(self.times_ms) if self.times_ms else 0.0

    @property
    def success_count(self) -> int:
        return len(self.times_ms)

    def short_label(self, max_len: int = 40) -> str:
        """Короткая подпись для графика (без длинного query string)."""
        from urllib.parse import urlparse
        p = urlparse(self.url)
        path = (p.netloc or "") + (p.path or "")
        if len(path) > max_len:
            return path[: max_len - 3] + "..."
        return path


def load_urls_from_config(path: str) -> List[str]:
    """Загрузить список URL из JSON-файла. Формат: {"urls": ["...", "..."]} или ["...", "..."]."""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, list):
        return data
    if isinstance(data, dict) and "urls" in data:
        return data["urls"]
    raise ValueError("Конфиг должен быть списком URL или объектом с ключом 'urls'")


def run_requests(
    url: str,
    count: int,
    timeout: float = 30.0,
    method: str = "GET",
    headers: Optional[dict] = None,
) -> RouteStats:
    """Выполнить count запросов к url и собрать статистику времени (мс)."""
    stats = RouteStats(url=url, request_count=count)
    session = requests.Session()
    if headers:
        session.headers.update(headers)

    for _ in range(count):
        start = time.perf_counter()
        try:
            r = session.request(method, url, timeout=timeout)
            r.raise_for_status()
            stats.times_ms.append((time.perf_counter() - start) * 1000)
        except Exception:
            stats.errors += 1

    return stats


def plot_stats(all_stats: List[RouteStats], output_path: str = "api_benchmark.png") -> None:
    """Построить диаграмму: по каждому роуту — min/avg/max и количество запросов."""
    if not all_stats:
        return

    labels = [s.short_label() for s in all_stats]
    x = range(len(labels))
    width = 0.25

    mins = [s.min_ms for s in all_stats]
    avgs = [s.avg_ms for s in all_stats]
    maxs = [s.max_ms for s in all_stats]
    counts = [s.request_count for s in all_stats]

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(max(10, len(labels) * 1.2), 10), sharex=True)

    # График 1: время ответа (min, avg, max)
    bars1 = ax1.bar([i - width for i in x], mins, width, label="Min (мс)", color="green", alpha=0.8)
    bars2 = ax1.bar(x, avgs, width, label="Среднее (мс)", color="steelblue", alpha=0.8)
    bars3 = ax1.bar([i + width for i in x], maxs, width, label="Max (мс)", color="coral", alpha=0.8)

    ax1.set_ylabel("Время (мс)")
    ax1.set_title("Время ответа API: Min / Среднее / Max")
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, rotation=45, ha="right")
    ax1.legend()
    ax1.grid(axis="y", alpha=0.3)

    # График 2: количество запросов
    bars_count = ax2.bar(x, counts, width=0.5, label="Кол-во запросов", color="mediumpurple", alpha=0.8)
    ax2.set_ylabel("Количество запросов")
    ax2.set_xlabel("Роут")
    ax2.set_title("Количество запросов по роутам")
    ax2.set_xticks(x)
    ax2.set_xticklabels(labels, rotation=45, ha="right")
    ax2.legend()
    ax2.grid(axis="y", alpha=0.3)

    for bar, c in zip(bars_count, counts):
        ax2.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + max(counts) * 0.01,
                 str(c), ha="center", va="bottom", fontsize=9)

    plt.tight_layout()
    plt.savefig(output_path, dpi=120, bbox_inches="tight")
    plt.close()
    print(f"Диаграмма сохранена: {output_path}")


def print_report(all_stats: List[RouteStats]) -> None:
    """Вывести текстовый отчёт в консоль."""
    print("\n" + "=" * 70)
    print("СТАТИСТИКА ОТВЕТОВ API")
    print("=" * 70)
    for s in all_stats:
        print(f"\nURL: {s.url}")
        print(f"  Запросов: {s.request_count} (успешно: {s.success_count}, ошибок: {s.errors})")
        print(f"  Время ответа — Min: {s.min_ms:.2f} мс  |  Среднее: {s.avg_ms:.2f} мс  |  Max: {s.max_ms:.2f} мс")
    print("=" * 70)


def main():
    parser = argparse.ArgumentParser(
        description="Бенчмарк API: N запросов на роут, замер времени, диаграмма."
    )
    parser.add_argument(
        "--urls", "-u",
        nargs="+",
        default=None,
        help="Список URL через пробел (например: -u https://api.example.com/a https://api.example.com/b)",
    )
    parser.add_argument(
        "--config", "-c",
        type=str,
        default=None,
        help="Путь к JSON-файлу со списком URL (ключ 'urls' или массив)",
    )
    parser.add_argument(
        "--requests", "-n",
        type=int,
        default=1500,  # <-- здесь меняй кол-во запросов на каждый роут
        help="Количество запросов на каждый роут (по умолчанию 1000)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=30.0,
        help="Таймаут одного запроса в секундах",
    )
    parser.add_argument(
        "--output", "-o",
        type=str,
        default="api_benchmark.png",
        help="Файл для сохранения диаграммы",
    )
    parser.add_argument(
        "--method", "-m",
        type=str,
        default="GET",
        choices=["GET", "POST", "HEAD"],
        help="HTTP-метод",
    )
    args = parser.parse_args()

    urls: List[str] = []
    if args.urls:
        urls = args.urls
    elif args.config:
        urls = load_urls_from_config(args.config)
    else:
        # По умолчанию используем routes_config.json, если он существует
        config_path = "routes_config.json"
        if Path(config_path).exists():
            try:
                urls = load_urls_from_config(config_path)
                print(f"Загружены роуты из {config_path}")
            except Exception as e:
                print(f"Ошибка при загрузке {config_path}: {e}")
                urls = ["https://api.chesnok.bet/site/presentation/v2/templates.json?lang=ru"]
        else:
            # Роут по умолчанию, если файла нет
            urls = ["https://api.chesnok.bet/site/presentation/v2/templates.json?lang=ru"]

    if not urls:
        print("Не указаны URL. Используйте --urls или --config.")
        return

    print(f"Роутов: {len(urls)}, запросов на роут: {args.requests}")
    all_stats: List[RouteStats] = []

    for i, url in enumerate(urls):
        print(f"[{i + 1}/{len(urls)}] {url[:60]}...")
        stats = run_requests(url, args.requests, timeout=args.timeout, method=args.method)
        all_stats.append(stats)

    print_report(all_stats)
    plot_stats(all_stats, args.output)


if __name__ == "__main__":
    main()

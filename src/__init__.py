"""
SAM Crawl Tổng Thể package.
"""


def run_crawl_tong_the(dry_run: bool = False):
    from .reporter import run_crawl_tong_the as _run
    return _run(dry_run=dry_run)


__all__ = ["run_crawl_tong_the"]
"""
progress.py
Thin wrapper so the CLIs use tqdm if it's installed, and otherwise fall
back to a no-frills progress print. Keeps tqdm an optional dependency.
"""
import sys


class _FallbackBar:
    def __init__(self, total=None, desc=""):
        self.total = total
        self.desc = desc
        self.n = 0

    def update(self, k=1):
        self.n += k
        if self.total:
            pct = 100 * self.n / self.total
            sys.stdout.write(f"\r{self.desc}: {self.n}/{self.total} ({pct:.0f}%)")
        else:
            sys.stdout.write(f"\r{self.desc}: {self.n} frames")
        sys.stdout.flush()

    def close(self):
        sys.stdout.write("\n")
        sys.stdout.flush()


def progress_bar(total=None, desc=""):
    try:
        from tqdm import tqdm
        return tqdm(total=total, desc=desc)
    except ImportError:
        return _FallbackBar(total=total, desc=desc)

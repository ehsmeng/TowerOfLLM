"""Git plumbing for the per-language output repos (``TowerOfLLM-German`` ...).

Every tool that reads or writes course outputs takes ``--repo DIR``: a checkout
of the language repo, whose root holds ``json/``, ``audio/`` and the book PDFs
(see tools.schema.LanguagePaths). Writers commit what they wrote there, and with
``--push`` also rebase onto origin/main and push.
"""
from __future__ import annotations

import argparse
import os
import subprocess
from pathlib import Path
from typing import Callable


def git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never")
    return subprocess.run(["git", "-C", str(repo), *args], env=env, check=check,
                          capture_output=True, text=True)


def add_repo_args(ap: argparse.ArgumentParser, push: bool = False) -> None:
    """--repo (required) and, for writers, --push."""
    ap.add_argument("--repo", type=Path, required=True,
                    help="checkout of the language's output repo, e.g. ../TowerOfLLM-German")
    if push:
        ap.add_argument("--push", action="store_true",
                        help="after committing, rebase onto origin/main and push")


def require_repo(repo: Path, git_checkout: bool = False) -> Path:
    """Resolve --repo; exit unless it is a directory (and, for writers, the top of a git checkout)."""
    repo = repo.resolve()
    if not repo.is_dir():
        raise SystemExit(f"--repo {repo}: not a directory")
    if git_checkout:
        top = git(repo, "rev-parse", "--show-toplevel", check=False)
        if top.returncode or Path(top.stdout.strip()).resolve() != repo:
            raise SystemExit(f"--repo {repo}: not the top of a git checkout")
    return repo


def check_push(repo: Path) -> None:
    """Fail loudly unless this checkout can commit and push to origin/main non-interactively."""
    for key in ("user.name", "user.email"):
        if not git(repo, "config", key, check=False).stdout.strip():
            raise SystemExit(f"git {key} not set in {repo}")
    # rebase first: main may have moved between runs, and a stale HEAD can't push
    for args in (("fetch", "origin", "main"), ("rebase", "-q", "origin/main"),
                 ("push", "--dry-run", "origin", "HEAD:refs/heads/main")):
        r = git(repo, *args, check=False)
        if r.returncode:
            raise SystemExit(f"git {' '.join(args)} failed in {repo}:\n{r.stderr.strip()}")
    print(f"push check OK in {repo}", flush=True)


def commit(repo: Path, paths: list[Path], message: str) -> bool:
    """Stage `paths` (files or directories under `repo`, additions and deletions)
    and commit only them. Returns False when there was nothing to commit."""
    rel = [str(Path(p).resolve().relative_to(repo)) for p in paths]
    if not rel:
        return False
    git(repo, "add", "-A", "--", *rel)
    if not git(repo, "diff", "--cached", "--name-only", "--", *rel).stdout.strip():
        return False
    git(repo, "commit", "-q", "-m", message, "--", *rel)
    return True


def push(repo: Path, log: Callable[[str], None] = print) -> bool:
    """Rebase onto origin/main and push HEAD:main. Never raises; False on failure."""
    try:
        git(repo, "fetch", "-q", "origin", "main")
        r = git(repo, "rebase", "-q", "origin/main", check=False)
        if r.returncode:
            git(repo, "rebase", "--abort", check=False)
            log(f"PUSH rebase failed, will retry: {r.stderr.strip()}")
            return False
        r = git(repo, "push", "-q", "origin", "HEAD:refs/heads/main", check=False)
        if r.returncode:
            log(f"PUSH failed, will retry: {r.stderr.strip()}")
            return False
        log(f"PUSH ok; HEAD {git(repo, 'rev-parse', '--short', 'HEAD').stdout.strip()}")
        return True
    except subprocess.CalledProcessError as e:
        log(f"PUSH git error, will retry: {e.cmd} -> {(e.stderr or '').strip()}")
        return False

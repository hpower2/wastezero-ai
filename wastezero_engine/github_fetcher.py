"""Zero-dependency live GitHub repository fetcher for WasteZero AI."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request

from .logging_util import log
from .models import FileInput

MAX_FILES = 40
MAX_FILE_BYTES = 128 * 1024

RELEVANT_BASENAMES = {
    "dockerfile",
    ".dockerignore",
    "docker-compose.yml",
    "docker-compose.yaml",
    "compose.yml",
    "compose.yaml",
}


def parse_github_repo(url_or_slug: str) -> tuple[str, str]:
    """Parse 'https://github.com/owner/repo[.git]' or 'owner/repo' into (owner, repo)."""
    raw = url_or_slug.strip().rstrip("/")
    m = re.match(r"^(?:https?://)?(?:www\.)?github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?(?:/.*)?$", raw)
    if m:
        return m.group(1), m.group(2)
    m2 = re.match(r"^([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?$", raw)
    if m2:
        return m2.group(1), m2.group(2)
    raise ValueError(f"Invalid GitHub repository URL or slug: {url_or_slug!r}")


def is_interesting_path(path: str) -> bool:
    """Return True if a repo path is relevant to compute, cloud, CI, or LLM waste analysis."""
    norm = path.replace("\\", "/").removeprefix("./")
    low = norm.lower()
    if any(skip in low.split("/") for skip in ("node_modules", ".git", "vendor", "dist", "build", "__pycache__", ".venv")):
        return False
    base = os.path.basename(low)
    if base in RELEVANT_BASENAMES or base.startswith("dockerfile.") or base.endswith(".dockerfile"):
        return True
    if ".github/workflows/" in low and (low.endswith(".yml") or low.endswith(".yaml")):
        return True
    if low.endswith(".tf"):
        return True
    if (low.endswith(".yml") or low.endswith(".yaml")) and any(
        tok in low for tok in ("k8s", "kube", "deploy", "helm", "manifest", "compose", "infra")
    ):
        return True
    if low.endswith((".py", ".ts", ".js", ".tsx", ".jsx")):
        # Prioritize files likely containing LLM / API / worker code
        if any(tok in low for tok in ("llm", "ai", "agent", "openai", "claude", "gemini", "chat", "prompt", "worker", "app", "server", "api", "main")):
            return True
    return False


def _http_get_json(url: str, timeout: int = 12) -> dict:
    headers = {
        "User-Agent": "WasteZero-AI/1.0 (+https://github.com/hpower2/wastezero-ai)",
        "Accept": "application/vnd.github+json",
    }
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _http_get_text(url: str, timeout: int = 10) -> str:
    headers = {
        "User-Agent": "WasteZero-AI/1.0 (+https://github.com/hpower2/wastezero-ai)",
    }
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read(MAX_FILE_BYTES + 1)
        if len(raw) > MAX_FILE_BYTES:
            return raw[:MAX_FILE_BYTES].decode("utf-8", errors="ignore")
        return raw.decode("utf-8", errors="ignore")


def fetch_github_repo_files(url_or_slug: str, max_files: int = MAX_FILES) -> tuple[str, list[FileInput], list[str]]:
    """Fetch scannable infrastructure and LLM code files from a public GitHub repository."""
    owner, repo = parse_github_repo(url_or_slug)
    canonical = f"https://github.com/{owner}/{repo}"
    warnings: list[str] = []

    log(f"Fetching GitHub repo metadata: {owner}/{repo}")
    try:
        meta = _http_get_json(f"https://api.github.com/repos/{owner}/{repo}")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise RuntimeError(f"Repository {owner}/{repo} not found or is private.") from e
        if e.code == 403:
            raise RuntimeError("GitHub API rate limit exceeded. Set GITHUB_TOKEN or try again shortly.") from e
        raise RuntimeError(f"GitHub API error HTTP {e.code} for {owner}/{repo}") from e

    branch = meta.get("default_branch") or "main"
    log(f"Resolved default branch: {branch}")

    tree_data = _http_get_json(
        f"https://api.github.com/repos/{owner}/{repo}/git/trees/{urllib.parse.quote(branch)}?recursive=1"
    )
    if tree_data.get("truncated"):
        warnings.append("Repository file tree was truncated by GitHub API; scanned top-level & priority manifests.")

    candidates: list[str] = []
    for item in tree_data.get("tree", []):
        if item.get("type") != "blob":
            continue
        p = item.get("path", "")
        size = item.get("size") or 0
        if size > MAX_FILE_BYTES:
            continue
        if is_interesting_path(p):
            candidates.append(p)

    # Prioritize infra manifests over general code files
    def _prio(p: str) -> tuple[int, str]:
        low = p.lower()
        if "dockerfile" in low or ".dockerignore" in low or "compose" in low:
            return (0, p)
        if ".github/workflows/" in low or low.endswith(".tf"):
            return (1, p)
        if low.endswith((".yml", ".yaml")):
            return (2, p)
        return (3, p)

    candidates.sort(key=_prio)
    selected = candidates[:max_files]
    if len(candidates) > max_files:
        warnings.append(f"Scanned top {max_files} of {len(candidates)} candidate files for fast audit.")

    files: list[FileInput] = []
    for rel_path in selected:
        raw_url = f"https://raw.githubusercontent.com/{owner}/{repo}/{urllib.parse.quote(branch)}/{urllib.parse.quote(rel_path)}"
        try:
            content = _http_get_text(raw_url)
            files.append(FileInput(path=rel_path, content=content))
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"Skipped {rel_path}: {exc}")

    log(f"Fetched {len(files)} files from {owner}/{repo}@{branch}")
    return canonical, files, warnings

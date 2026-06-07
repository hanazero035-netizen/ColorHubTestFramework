# -*- coding: utf-8 -*-
import fnmatch
import shutil
from pathlib import Path


DEFAULT_CLEAN_PATTERNS = [
    "reports/*.html",
    "reports/http_diagnostics.csv",
    "reports/http_diagnostics.json",
    "reports/browser_state_snapshots.csv",
    "reports/browser_state_snapshots.json",
    "reports/failure_analysis.csv",
    "reports/failure_analysis.json",
    "reports/latest_run_summary.json",
    "reports/screenshots/*.png",
    "reports/trace/*.csv",
    "reports/trace/*.json",
]

DEFAULT_KEEP_PATTERNS = [
    "reports/assets/*",
    "reports/full_run_console.log",
    "reports/edge_start_verbose.log",
    "reports/excel_tables/*",
    "reports/excel_tables/source_csv/*",
    "reports/__init__.py",
]


def _as_posix_relative(path: Path, root_dir: Path) -> str:
    try:
        return path.relative_to(root_dir).as_posix()
    except ValueError:
        return path.as_posix()


def _matches_any(relative_path: str, patterns: list[str]) -> bool:
    return any(fnmatch.fnmatch(relative_path, pattern) for pattern in patterns)


def _resolve_candidate_paths(root_dir: Path, pattern: str) -> list[Path]:
    if any(ch in pattern for ch in "*?[]"):
        return [path for path in root_dir.glob(pattern) if path.exists()]
    path = root_dir / pattern
    return [path] if path.exists() else []


def clean_generated_artifacts(
    root_dir: str | Path,
    *,
    patterns: list[str] | None = None,
    keep_patterns: list[str] | None = None,
    dry_run: bool = False,
) -> dict:
    root = Path(root_dir).resolve()
    active_patterns = patterns or DEFAULT_CLEAN_PATTERNS
    active_keep_patterns = keep_patterns or DEFAULT_KEEP_PATTERNS
    removed = []
    kept = []
    missing = []

    for pattern in active_patterns:
        candidates = _resolve_candidate_paths(root, pattern)
        if not candidates:
            missing.append(pattern)
            continue
        for candidate in candidates:
            resolved = candidate.resolve()
            try:
                resolved.relative_to(root)
            except ValueError:
                kept.append({"path": str(candidate), "reason": "outside_workspace"})
                continue
            relative = _as_posix_relative(resolved, root)
            if _matches_any(relative, active_keep_patterns):
                kept.append({"path": relative, "reason": "keep_pattern"})
                continue
            if dry_run:
                removed.append({"path": relative, "type": "directory" if resolved.is_dir() else "file", "dry_run": True})
                continue
            try:
                if resolved.is_dir():
                    shutil.rmtree(resolved)
                    removed.append({"path": relative, "type": "directory"})
                elif resolved.is_file():
                    resolved.unlink()
                    removed.append({"path": relative, "type": "file"})
            except OSError as exc:
                kept.append({"path": relative, "reason": f"delete_failed: {type(exc).__name__}: {exc}"})

    return {
        "root_dir": str(root),
        "removed": removed,
        "kept": kept,
        "missing_patterns": missing,
    }


def print_cleanup_summary(summary: dict) -> None:
    removed = summary.get("removed", [])
    kept = summary.get("kept", [])
    print(f"[artifact cleanup] removed {len(removed)} generated artifacts")
    for item in removed[:40]:
        suffix = " (dry-run)" if item.get("dry_run") else ""
        print(f"  - {item.get('path')} [{item.get('type')}]{suffix}")
    if len(removed) > 40:
        print(f"  ... {len(removed) - 40} more")
    if kept:
        print(f"[artifact cleanup] kept {len(kept)} paths")
        for item in kept[:20]:
            print(f"  - {item.get('path')} ({item.get('reason')})")

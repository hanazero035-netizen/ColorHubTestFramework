from pathlib import Path
import argparse
import csv
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
import json
import os
import subprocess
import sys
import traceback


ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from utils.artifact_cleaner import clean_generated_artifacts, print_cleanup_summary
from utils.config_reader import load_yaml

CORE_TEST_FILES = [
    "tests/test_home_stability.py",
    "tests/test_search_stability.py",
    "tests/test_detail_stability.py",
    "tests/test_nav_route_stability.py",
    "tests/test_auth_entry_stability.py",
    "tests/test_register_entry_stability.py",
    "tests/test_traceability.py",
]

EXPECTED_COUNT = 55
LOG_PATH = ROOT_DIR / "reports" / "full_run_console.log"
SUMMARY_PATH = ROOT_DIR / "reports" / "latest_run_summary.json"
HTML_REPORT_PATH = ROOT_DIR / "reports" / "colorhub_stability_report.html"
DASHBOARD_REPORT_PATH = ROOT_DIR / "reports" / "colorhub_stability_dashboard.html"
TRACE_CSV_PATH = ROOT_DIR / "reports" / "trace" / "trace.csv"
RUN_METADATA = {}


class TeeStream:
    def __init__(self, *streams):
        self.streams = streams

    def write(self, data):
        for stream in self.streams:
            stream.write(data)
            stream.flush()
        return len(data)

    def flush(self):
        for stream in self.streams:
            stream.flush()

    def isatty(self):
        return any(getattr(stream, "isatty", lambda: False)() for stream in self.streams)


def _command_text(command: list[str]) -> str:
    return subprocess.list2cmdline([str(part) for part in command])


def _subprocess_env() -> dict:
    env = os.environ.copy()
    env.setdefault("PYTHONIOENCODING", "utf-8")
    env.setdefault("PYTHONUTF8", "1")
    return env


def _run(command: list[str]) -> subprocess.CompletedProcess:
    RUN_METADATA["pytest_command"] = command
    print(_command_text(command), flush=True)
    process = subprocess.Popen(
        command,
        cwd=ROOT_DIR,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
        env=_subprocess_env(),
    )
    if process.stdout:
        for line in process.stdout:
            print(line, end="", flush=True)
    returncode = process.wait()
    return subprocess.CompletedProcess(command, returncode)


def _collect_count() -> int:
    command = [sys.executable, "-m", "pytest", "--collect-only", "-q", *CORE_TEST_FILES]
    RUN_METADATA["collect_command"] = command
    completed = subprocess.run(
        command,
        cwd=ROOT_DIR,
        text=True,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        env=_subprocess_env(),
    )
    print(completed.stdout, flush=True)
    if completed.stderr:
        print(completed.stderr, file=sys.stderr, flush=True)
    if completed.returncode != 0:
        raise SystemExit(completed.returncode)

    for line in completed.stdout.splitlines():
        if " tests collected" in line or " tests selected" in line:
            for token in line.replace("=", " ").replace("/", " ").split():
                if token.isdigit():
                    return int(token)
    raise SystemExit("Could not determine pytest collect count.")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run exactly 55 ColorHub core stability tests and generate the final reports."
    )
    parser.add_argument(
        "--collect-only",
        action="store_true",
        help="Only check that exactly 55 core tests are collected.",
    )
    parser.add_argument(
        "--no-clean",
        action="store_true",
        help="Do not remove generated reports, screenshots, trace and diagnostic artifacts before the full run.",
    )
    parser.add_argument(
        "--clean-only",
        action="store_true",
        help="Only remove generated artifacts, then exit.",
    )
    args = parser.parse_args()
    RUN_METADATA["collect_only"] = args.collect_only
    RUN_METADATA["clean_only"] = args.clean_only
    RUN_METADATA["no_clean"] = args.no_clean

    settings = load_yaml("config/settings.yaml")
    cleanup_settings = settings.get("artifact_cleanup", {})
    cleanup_enabled = bool(cleanup_settings.get("enabled", True)) and not args.no_clean

    count = _collect_count()
    RUN_METADATA["collected_count"] = count
    if count != EXPECTED_COUNT:
        print(f"Refuse to run: expected {EXPECTED_COUNT} tests, collected {count}.", file=sys.stderr)
        return 2
    if args.collect_only:
        RUN_METADATA["cleanup_enabled"] = False
        print(f"Preflight OK: collected {EXPECTED_COUNT} core tests.")
        return 0
    if cleanup_enabled:
        RUN_METADATA["cleanup_enabled"] = True
        summary = clean_generated_artifacts(
            ROOT_DIR,
            patterns=cleanup_settings.get("patterns"),
            keep_patterns=cleanup_settings.get("keep_patterns"),
        )
        print_cleanup_summary(summary)
    else:
        RUN_METADATA["cleanup_enabled"] = False
        print("[artifact cleanup] skipped")
    if args.clean_only:
        return 0

    command = [
        sys.executable,
        "-m",
        "pytest",
        *CORE_TEST_FILES,
        "-v",
        "--tb=short",
        "--html=reports/colorhub_stability_report.html",
        "--self-contained-html",
    ]
    return _run(command).returncode


def _relative_report_path(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT_DIR))
    except ValueError:
        return str(path)


def _artifact_is_current(path: Path, start_time: datetime) -> bool:
    return path.exists() and path.stat().st_mtime >= start_time.timestamp() - 1


def _artifact_info(path: Path, start_time: datetime) -> dict:
    if not path.exists():
        return {
            "path": _relative_report_path(path),
            "exists": False,
            "current_run": False,
            "size_bytes": 0,
            "last_write_time": "",
        }
    stat = path.stat()
    return {
        "path": _relative_report_path(path),
        "exists": True,
        "current_run": _artifact_is_current(path, start_time),
        "size_bytes": stat.st_size,
        "last_write_time": datetime.fromtimestamp(stat.st_mtime).isoformat(timespec="seconds"),
    }


def _trace_result_counts(start_time: datetime) -> dict:
    if not _artifact_is_current(TRACE_CSV_PATH, start_time):
        return {}
    with TRACE_CSV_PATH.open("r", encoding="utf-8-sig", newline="") as file:
        rows = csv.DictReader(file)
        return dict(Counter(row.get("result", "") for row in rows if row.get("result")))


def _write_latest_run_summary(start_time: datetime, end_time: datetime, exit_code: int) -> None:
    SUMMARY_PATH.parent.mkdir(parents=True, exist_ok=True)
    summary = {
        "start_time": start_time.isoformat(timespec="seconds"),
        "end_time": end_time.isoformat(timespec="seconds"),
        "duration_seconds": round((end_time - start_time).total_seconds(), 3),
        "exit_code": exit_code,
        "expected_count": EXPECTED_COUNT,
        "collected_count": RUN_METADATA.get("collected_count"),
        "collect_only": RUN_METADATA.get("collect_only"),
        "clean_only": RUN_METADATA.get("clean_only"),
        "cleanup_enabled": RUN_METADATA.get("cleanup_enabled"),
        "entry_command": _command_text([sys.executable, *sys.argv]),
        "collect_command": _command_text(RUN_METADATA.get("collect_command", [])),
        "pytest_command": _command_text(RUN_METADATA.get("pytest_command", [])),
        "result_counts": _trace_result_counts(start_time),
        "artifacts": {
            "console_log": _artifact_info(LOG_PATH, start_time),
            "html_report": _artifact_info(HTML_REPORT_PATH, start_time),
            "dashboard_report": _artifact_info(DASHBOARD_REPORT_PATH, start_time),
            "trace_csv": _artifact_info(TRACE_CSV_PATH, start_time),
        },
    }
    with SUMMARY_PATH.open("w", encoding="utf-8") as file:
        json.dump(summary, file, ensure_ascii=False, indent=2)


def run_with_console_log() -> int:
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    start_time = datetime.now()
    exit_code = 1

    with LOG_PATH.open("w", encoding="utf-8-sig", newline="") as log_file:
        tee_stdout = TeeStream(sys.__stdout__, log_file)
        tee_stderr = TeeStream(sys.__stderr__, log_file)
        with redirect_stdout(tee_stdout), redirect_stderr(tee_stderr):
            print("=" * 80)
            print("ColorHub full stability test run")
            print(f"Run start: {start_time.isoformat(timespec='seconds')}")
            print(f"Working directory: {ROOT_DIR}")
            print(f"Console log: {_relative_report_path(LOG_PATH)}")
            print(f"Python: {sys.version.split()[0]} ({sys.executable})")
            print("=" * 80)
            try:
                exit_code = main()
            except SystemExit as exc:
                if isinstance(exc.code, int):
                    exit_code = exc.code
                else:
                    exit_code = 1
                    if exc.code:
                        print(exc.code, file=sys.stderr)
            except Exception:
                traceback.print_exc()
                exit_code = 1
            finally:
                end_time = datetime.now()
                print("")
                print("=" * 80)
                print(f"Run end: {end_time.isoformat(timespec='seconds')}")
                print(f"Duration seconds: {round((end_time - start_time).total_seconds(), 3)}")
                print(f"Exit code: {exit_code}")
                print("=" * 80)
                sys.stdout.flush()
                log_file.flush()
                _write_latest_run_summary(start_time, end_time, exit_code)
                print(f"Latest run summary: {_relative_report_path(SUMMARY_PATH)}")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(run_with_console_log())

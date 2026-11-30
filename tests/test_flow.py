from datetime import date
from pathlib import Path

from market_research_bot.analysis import DATA_FAILURE, OK_NO_SIGNAL, OK_SIGNAL, analyze_file
from market_research_bot.cli import main
from market_research_bot.notifiers import NotifyError
from market_research_bot.runner import run
from market_research_bot.signals import Config
from market_research_bot.state import SeenStore

SAMPLE = Path(__file__).resolve().parent.parent / "sample_data"


class Recorder:
    def __init__(self, fail: bool = False) -> None:
        self.sent: list[str] = []
        self.fail = fail

    def send(self, text: str) -> None:
        if self.fail:
            raise NotifyError("boom")
        self.sent.append(text)


def test_status_distinguishes_failure_from_no_signal() -> None:
    cfg = Config()
    assert analyze_file(SAMPLE / "DEMO_UP.csv", cfg).status == OK_SIGNAL
    assert analyze_file(SAMPLE / "DEMO_FLAT.csv", cfg).status == OK_NO_SIGNAL
    broken = analyze_file(SAMPLE / "DEMO_BROKEN.csv", cfg)
    assert broken.status == DATA_FAILURE and broken.error
    assert analyze_file(SAMPLE / "DEMO_SHORT.csv", cfg).status == DATA_FAILURE


def test_stale_data_is_failure_not_silence() -> None:
    res = analyze_file(
        SAMPLE / "DEMO_FLAT.csv", Config(), as_of=date(2026, 12, 31), max_stale_days=5
    )
    assert res.status == DATA_FAILURE and "stale" in (res.error or "")


def test_dedup_across_runs(tmp_path: Path) -> None:
    state = tmp_path / "state.json"
    first = Recorder()
    r1 = run(SAMPLE, Config(), SeenStore(state), first, dry_run=False)
    assert len(r1.new_alerts) == 5 and r1.suppressed == 0
    second = Recorder()
    r2 = run(SAMPLE, Config(), SeenStore(state), second, dry_run=False)
    assert r2.new_alerts == [] and r2.suppressed == 5
    # Only the summary goes out the second time.
    assert len(second.sent) == 1 and "Daily research summary" in second.sent[0]


def test_dry_run_sends_and_saves_nothing(tmp_path: Path) -> None:
    state = tmp_path / "state.json"
    rec = Recorder()
    report = run(SAMPLE, Config(), SeenStore(state), rec, dry_run=True)
    assert rec.sent == [] and not state.exists()
    assert len(report.new_alerts) == 5


def test_failed_delivery_is_retried_next_run(tmp_path: Path) -> None:
    state = tmp_path / "state.json"
    bad = run(SAMPLE, Config(), SeenStore(state), Recorder(fail=True), dry_run=False)
    assert bad.delivery_errors
    good = Recorder()
    again = run(SAMPLE, Config(), SeenStore(state), good, dry_run=False)
    assert len(again.new_alerts) == 5 and again.suppressed == 0


def test_summary_warns_about_failures() -> None:
    report = run(SAMPLE, Config(), SeenStore(None), Recorder(), dry_run=True)
    assert "DATA FAILURES: 2" in report.summary
    assert "NOT evaluated" in report.summary
    assert report.has_data_failure


def test_cli_dry_run_output_and_exit_code(capsys) -> None:  # type: ignore[no-untyped-def]
    code = main([str(SAMPLE), "--dry-run"])
    out = capsys.readouterr().out
    assert code == 3  # sample set contains data failures on purpose
    assert "ALERT DEMO_UP big_move up" in out
    assert "DEMO_FLAT: no signal" in out


def test_cli_clean_directory_exit_zero(tmp_path: Path, capsys) -> None:  # type: ignore[no-untyped-def]
    (tmp_path / "DEMO_FLAT.csv").write_text((SAMPLE / "DEMO_FLAT.csv").read_text())
    assert main([str(tmp_path), "--dry-run"]) == 0
    capsys.readouterr()


def test_cli_bad_directory(capsys) -> None:  # type: ignore[no-untyped-def]
    assert main(["/definitely/not/here", "--dry-run"]) == 2
    capsys.readouterr()


def test_empty_directory_is_reported_not_silent(tmp_path: Path) -> None:
    report = run(tmp_path, Config(), SeenStore(None), Recorder(), dry_run=True)
    assert "Symbols: 0" in report.summary

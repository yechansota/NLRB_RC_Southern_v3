"""A look is refused unless the access log holds an open row for it."""
import subprocess

import pytest

from src.look import check, commit_with

ROW = "| 90 | 2027-01-01 | `src/demo.py` | x | total | none | none | N | none | test | {} | 4 |\n"


def test_open_row_is_accepted(tmp_path):
    assert check(90, "src.demo", ROW.format("pending"), tmp_path).startswith("| 90 |")


@pytest.mark.parametrize("entry, module, log", [
    (91, "src.demo", ROW.format("pending")),       # not logged
    (90, "src.other", ROW.format("pending")),      # other script
    (90, "src.demo", ROW.format("abc123")),        # already closed
    (90, "src.demo", ROW.format("pending") * 2),   # number used twice
])
def test_everything_else_is_refused(tmp_path, entry, module, log):
    with pytest.raises(SystemExit):
        check(entry, module, log, tmp_path)


def test_existing_output_is_not_overwritten(tmp_path):
    (tmp_path / "entry_90.txt").write_text("x")
    with pytest.raises(SystemExit):
        check(90, "src.demo", ROW.format("pending"), tmp_path)


def test_row_must_be_in_the_last_commit(tmp_path):
    git = lambda *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.org", *a], cwd=tmp_path, check=True)
    log = tmp_path / "docs" / "DATA_ACCESS_LOG_v3.md"
    log.parent.mkdir()
    log.write_text("| 89 |\n")
    git("init", "-q")
    git("add", ".")
    git("commit", "-q", "-m", "first")
    row = ROW.format("pending")
    log.write_text("| 89 |\n" + row)
    assert commit_with(row.strip(), tmp_path) is None        # written but not committed
    git("commit", "-q", "-am", "log the look")
    assert commit_with(row.strip(), tmp_path)
    assert commit_with(row.strip().replace("test", "other purpose"), tmp_path) is None   # changed after the commit

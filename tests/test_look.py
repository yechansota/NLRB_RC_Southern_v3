"""A look is refused unless the access log holds an open row for it."""
import subprocess

import pytest

from src import look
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


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """A committed repository with one open row and a script that prints its arguments."""
    files = {"src/__init__.py": "", "src/demo.py": "import sys\nprint('ran', sys.argv[1:])\n", "config/x.yaml": "a: 1\n",
             "data/x.txt": "x\n", "docs/DATA_ACCESS_LOG_v3.md": ROW.format("pending"), ".gitignore": "__pycache__/\nsealed/\n"}
    for name, text in files.items():
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).write_text(text)
    (tmp_path / "sealed").mkdir()
    (tmp_path / "sealed" / "in.db").write_bytes(b"abc")
    for a in (["init", "-q"], ["add", "."], ["commit", "-q", "-m", "first"]):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.org", *a], cwd=tmp_path, check=True)
    monkeypatch.setattr(look, "ROOT", tmp_path)
    monkeypatch.setattr(look, "LOG", tmp_path / "docs" / "DATA_ACCESS_LOG_v3.md")
    monkeypatch.setattr(look, "OUT", tmp_path / "outputs" / "looks")
    monkeypatch.setattr(look.dirty, "__defaults__", (tmp_path,))
    monkeypatch.setattr(look.commit_with, "__defaults__", (tmp_path,))
    monkeypatch.setattr(look.describe_inputs, "__defaults__", (tmp_path,))
    monkeypatch.setattr(look.check, "__defaults__", (tmp_path / "outputs" / "looks",))
    return tmp_path


def test_output_names_script_and_inputs(repo):
    assert look.main(["90", "src.demo", "data", "sealed/in.db", "not_a_file"]) == 0
    text = (repo / "outputs/looks/entry_90.txt").read_text()
    assert f"script src/demo.py: SHA-256 {look.sha256(repo / 'src/demo.py')}\n" in text
    assert "input sealed/in.db: SHA-256 ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad\n" in text
    assert "input data: folder, Git tree " in text and "differ from it: 0\n" in text
    assert "input not_a_file" not in text
    assert "ran ['data', 'sealed/in.db', 'not_a_file']" in text


def test_changed_data_folder_is_noted_but_does_not_stop(repo):
    (repo / "data" / "x.txt").write_text("y\n")
    assert look.main(["90", "src.demo", "data"]) == 0
    assert "differ from it: 1\n" in (repo / "outputs/looks/entry_90.txt").read_text()


@pytest.mark.parametrize("option", [[], ["--uncommitted"]])
@pytest.mark.parametrize("name", ["src/demo.py", "config/x.yaml", "src/new.py"])   # changed, changed, untracked
def test_uncommitted_code_is_refused(repo, name, option):
    with open(repo / name, "a") as f:
        f.write("# changed\n")
    with pytest.raises(SystemExit, match=name):
        look.main([*option, "90", "src.demo"])
    assert not (repo / "outputs").exists()


def test_staged_code_is_refused(repo):
    (repo / "src/demo.py").write_text("print('other')\n")
    subprocess.run(["git", "add", "src"], cwd=repo, check=True)
    with pytest.raises(SystemExit, match="uncommitted changes"):
        look.main(["90", "src.demo"])


def test_no_run_where_git_cannot_tell(tmp_path):
    with pytest.raises(SystemExit, match="git status failed"):
        look.dirty(tmp_path)

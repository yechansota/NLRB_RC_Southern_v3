"""Run a look at study data only if it was logged first (docs/DATA_ACCESS_LOG_v3.md, rule "record before reading").

    python -m src.look 28 src.petition_county data/raw

The log must already hold a row with this number, that names the script and has `pending` as its output SHA-256.
Otherwise nothing is run. The output goes to outputs/looks/entry_NN.txt together with the SHA-256 the log had before
the run, and is shown only after it is saved. The printed hash then replaces `pending` in the row. An entry that
already has an output file is refused, so a second run needs a new row.

A row can still be written late, so it must also be in the last commit, as it stands. The output file names that commit;
its time is evidence from outside this script once the commit is pushed. The option --uncommitted, before the entry
number, skips this test and says so in the output file. It is not for the registration snapshot or for anything after it.

The commit must also describe the code that runs: any uncommitted change or untracked file in src or config stops the
run, with or without that option. The output file holds the SHA-256 of the script and of every input file named in the
arguments, taken before the run. A folder is named by its Git tree in the last commit, with a note if files in it
differ from that commit; ignored files in it are not checked.
"""
import hashlib, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "docs" / "DATA_ACCESS_LOG_v3.md"
OUT = ROOT / "outputs" / "looks"
CODE = ("src", "config")


def check(entry, module, log_text, out_dir=OUT):
    """Return the row, or raise SystemExit if the look was not logged beforehand."""
    rows = [r for r in log_text.splitlines() if re.match(rf"\| {entry} \|", r)]
    if len(rows) != 1:
        raise SystemExit(f"entry {entry}: {len(rows)} rows in the access log; write one before looking")
    cells = [c.strip() for c in rows[0].strip().strip("|").split("|")]
    if module.replace(".", "/") + ".py" not in cells[2]:
        raise SystemExit(f"entry {entry} does not name {module}")
    if cells[-2] != "pending":
        raise SystemExit(f"entry {entry} is already closed; a new run needs a new row")
    if (out_dir / f"entry_{entry}.txt").exists():
        raise SystemExit(f"entry {entry} already has an output file")
    return rows[0]


def commit_with(row, root=ROOT):
    """Hash and time of the last commit if its access log holds exactly this row, else None."""
    git = lambda *a: subprocess.run(["git", *a], cwd=root, capture_output=True, text=True, encoding="utf-8")
    log = git("show", "HEAD:docs/DATA_ACCESS_LOG_v3.md")
    if log.returncode or row not in log.stdout.splitlines():
        return None
    return git("log", "-1", "--format=%H %cI").stdout.strip()


def dirty(root=ROOT):
    """Uncommitted changes and untracked files in src and config; stops if Git cannot tell."""
    status = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all", "--", *CODE], cwd=root,
                            capture_output=True, text=True, encoding="utf-8")
    if status.returncode:
        raise SystemExit("git status failed: " + status.stderr.strip())
    return status.stdout.splitlines()


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        while block := f.read(1 << 20):
            digest.update(block)
    return digest.hexdigest()


def describe_inputs(args, root=ROOT):
    """One line for each argument that is a file or a folder."""
    git = lambda *a: subprocess.run(["git", *a], cwd=root, capture_output=True, text=True, encoding="utf-8")
    lines = []
    for arg in args:
        path = root / arg
        if path.is_file():
            lines.append(f"input {arg}: SHA-256 {sha256(path)}")
        elif path.is_dir():
            tree = git("rev-parse", f"HEAD:./{arg.rstrip('/')}")
            changed = len(git("status", "--porcelain", "--untracked-files=all", "--", arg).stdout.splitlines())
            lines.append(f"input {arg}: folder, " + (f"Git tree {tree.stdout.strip()}, files that differ from it: {changed}"
                                                     if not tree.returncode else "not in the last commit"))
    return lines


def main(argv):
    uncommitted = argv[0] == "--uncommitted"
    argv = argv[uncommitted:]
    entry, module, args = int(argv[0]), argv[1], argv[2:]
    text = LOG.read_text(encoding="utf-8")
    commit = commit_with(check(entry, module, text))
    if not commit and not uncommitted:
        raise SystemExit(f"entry {entry} is not in the last commit; commit and push the row before looking")
    changes = dirty()
    if changes:
        raise SystemExit("uncommitted changes in src or config; commit and push them before looking:\n" + "\n".join(changes))
    script = module.replace(".", "/") + ".py"
    header = [f"entry {entry}; python -m {' '.join([module, *args])}",
              f"access log before the run: {hashlib.sha256(text.encode('utf-8')).hexdigest()}",
              f"commit that holds the row: {commit or 'none (run with --uncommitted)'}",
              f"script {script}: SHA-256 {sha256(ROOT / script)}", *describe_inputs(args)]
    run = subprocess.run([sys.executable, "-m", module, *args], cwd=ROOT, capture_output=True, text=True)
    if run.returncode:
        print(run.stderr[-2000:], file=sys.stderr)
        return run.returncode
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"entry_{entry}.txt"
    path.write_text("\n".join(header) + "\n\n" + run.stdout, encoding="utf-8")
    print(path.read_text(encoding="utf-8"))
    print("output SHA-256:", hashlib.sha256(path.read_bytes()).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

"""Files that hold sealed values (PROTOCOL section 9): written by script, named by SHA-256, never printed.

The text is stored as base64, so that opening the file or searching the folder shows no value by accident. This is not
encryption; the seal rests on the access log. `read` is for scripts that write another sealed file, for gates G2 to G4, which print
totals and shares only, and for use after unsealing.
"""
import base64, hashlib, os, traceback
from pathlib import Path

SUFFIX = ".b64"


def encode(text):
    return base64.encodebytes(text.encode("utf-8"))


def read(path):
    return base64.decodebytes(Path(path).read_bytes()).decode("utf-8")


def write(path, text):
    """Store `text` and return the SHA-256 of the file. A file with other content is never overwritten."""
    path, data = Path(path), encode(text)
    if path.suffix != SUFFIX:
        raise SystemExit(f"sealed files end in {SUFFIX}")
    if path.exists() and path.read_bytes() != data:
        raise SystemExit(f"{path.as_posix()} exists with other content; it is not overwritten")
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_name(path.name + ".part")
        part.write_bytes(data)
        part.replace(path)
    return hashlib.sha256(data).hexdigest()


def check_path(raw, path):
    """Stop unless `path` is a sealed file in the sealed folder of `raw`."""
    if Path(path).suffix != SUFFIX or Path(path).resolve().parent != Path(raw, "nlrb", "sealed").resolve():
        raise SystemExit(f"{path}: this file holds sealed values; use a name in {raw}/nlrb/sealed that ends in {SUFFIX}")


def quietly(function, *args):
    """Call `function`; if it fails, stop with the kind and place of the error only. Its text can hold a city, an address
    or a case number."""
    try:
        return function(*args)
    except Exception as e:
        at = traceback.extract_tb(e.__traceback__)[-1]
        raise SystemExit(f"stopped: {type(e).__name__} in {os.path.basename(at.filename)} line {at.lineno}; "
                         "text withheld") from None

"""Upload bundled RGB565 LCD assets to the QuecPython SD/UFS volume.

The device-side LCD API reads images through ``quectel.File``.  A normal
runtime flash only uploads Python files, so this helper writes the binary
assets explicitly to ``SD:`` and verifies their byte counts.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

from repl_flash_verify import RawRepl


ASSET_ROOT = Path(__file__).resolve().parents[1] / "assets" / "lcd"
DEFAULT_ASSETS = {
    "qq_icon.rgb565": (40, 40),
    "quectel_icon_160x20.rgb565": (160, 20),
}


def upload_asset(
    repl: RawRepl,
    local_path: Path,
    remote_name: str,
    expected_size: int,
    chunk_size: int = 512,
) -> int:
    data = local_path.read_bytes()
    remote_path = "SD:" + remote_name
    repl.exec(
        """
from quectel import File
try:
    File.remove({!r})
except Exception:
    pass
""".format(remote_path)
    )
    # The EC200U File API does not provide a reliable binary append mode on
    # this firmware. Keep one write handle open and send bounded chunks to it.
    repl.exec(
        """
from quectel import File
fp = File.open({!r}, "w")
""".format(remote_path)
    )
    try:
        for offset in range(0, len(data), chunk_size):
            chunk = data[offset : offset + chunk_size]
            repl.exec(
                """
fp.write({!r})
""".format(chunk),
                timeout=20.0,
            )
    finally:
        repl.exec("fp.close()", timeout=20.0)
    output, _ = repl.exec(
        """
from quectel import File
with File.open({!r}, "r") as fp:
    payload = fp.read({})
print(len(payload))
""".format(remote_path, expected_size)
    )
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    if not lines or int(lines[-1]) != len(data):
        raise RuntimeError(
            "asset verification failed: {} expected={} output={!r}".format(
                remote_path, len(data), output
            )
        )
    return len(data)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Upload bundled LCD RGB565 assets to SD:")
    parser.add_argument("--port", required=True, help="current ST-LINK REPL COM port")
    parser.add_argument(
        "--asset-dir",
        default=str(ASSET_ROOT),
        help="local directory containing .rgb565 assets",
    )
    parser.add_argument(
        "--only",
        action="append",
        choices=sorted(DEFAULT_ASSETS),
        help="upload only this bundled asset; repeat for multiple files",
    )
    parser.add_argument("--file", help="upload a custom local RGB565 file")
    parser.add_argument("--name", help="custom remote filename under SD:")
    parser.add_argument("--width", type=int, help="custom image width in pixels")
    parser.add_argument("--height", type=int, help="custom image height in pixels")
    args = parser.parse_args(argv)

    custom_args = (args.file, args.name, args.width, args.height)
    if any(value is not None for value in custom_args):
        if not all(value is not None for value in custom_args):
            raise SystemExit("custom upload requires --file, --name, --width and --height together")
        if args.only:
            raise SystemExit("use either --only or custom --file, not both")
        if args.width < 1 or args.height < 1:
            raise SystemExit("custom image dimensions must be positive")
        custom_name = Path(args.name).name
        if custom_name != args.name or ":" in args.name:
            raise SystemExit("--name must be a plain filename under SD:")
        custom_path = Path(args.file).resolve()
        if not custom_path.is_file():
            raise SystemExit("missing local asset: {}".format(custom_path))
        expected = args.width * args.height * 2
        if custom_path.stat().st_size != expected:
            raise SystemExit(
                "{} has {} bytes; expected {} for {}x{} RGB565".format(
                    custom_path, custom_path.stat().st_size, expected, args.width, args.height
                )
            )
        upload_specs = [(custom_path, custom_name, expected, args.width, args.height)]
    else:
        root = Path(args.asset_dir).resolve()
        names = args.only or list(DEFAULT_ASSETS)
        missing = [name for name in names if not (root / name).is_file()]
        if missing:
            raise SystemExit("missing local asset(s): {}".format(", ".join(missing)))
        upload_specs = []
        for name in names:
            width, height = DEFAULT_ASSETS[name]
            expected = width * height * 2
            upload_specs.append((root / name, name, expected, width, height))

    repl = RawRepl(args.port)
    try:
        repl.enter_raw_repl()
        for path, name, expected, width, height in upload_specs:
            if path.stat().st_size != expected:
                raise RuntimeError(
                    "{} has {} bytes; expected {} for {}x{} RGB565".format(
                        path, path.stat().st_size, expected, width, height
                    )
                )
            size = upload_asset(repl, path, name, expected)
            print("[LCD-ASSET][PASS] SD:{} bytes={} size={}x{}".format(name, size, width, height))
        repl.exit_raw_repl()
    finally:
        repl.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

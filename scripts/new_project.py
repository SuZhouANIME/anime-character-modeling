"""Create a new local work folder and copy only the blank project templates."""
import argparse
from pathlib import Path
import shutil


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    args = p.parse_args()
    package = Path(__file__).resolve().parents[1]
    root = args.directory.expanduser().resolve()
    if root == package or package in root.parents:
        p.error("Keep personal work outside the skill package.")
    if root.exists() or args.directory.expanduser().is_symlink():
        p.error("Choose a new directory. Nothing was overwritten.")
    names = ["项目记录.md", "参考图.csv", "材质记录.md", "验收表.md", "交接.md"]
    templates = [package / "templates" / name for name in names]
    if not all(src.is_file() and not src.is_symlink() for src in templates):
        p.error("Incomplete template set. Keep the package together.")
    root.mkdir(parents=True, exist_ok=False)
    for name in ["inputs", "derived", "work", "review", "notes", "delivery"]:
        (root / name).mkdir()
    for src in templates:
        with src.open("rb") as source, (root / "notes" / src.name).open("xb") as dest:
            shutil.copyfileobj(source, dest)
    print("Workspace created. Store original inputs separately from generated files.")


if __name__ == "__main__":
    main()

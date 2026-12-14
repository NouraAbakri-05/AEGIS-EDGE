import ast
import shutil
from pathlib import Path

root = Path(__file__).resolve().parent

files = [
    root / "dashboard.py",
    *root.glob("components/*.py"),
    *root.glob("views/*.py")
]

for path in files:

    if path.name == "html_renderer.py":
        continue

    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source)

    replacements = []

    for node in ast.walk(tree):

        if not isinstance(node, ast.Call):
            continue

        if ast.unparse(node.func) != "st.markdown":
            continue

        if len(node.args) != 1:
            continue

        if len(node.keywords) != 1:
            continue

        keyword = node.keywords[0]

        if (
            keyword.arg == "unsafe_allow_html"
            and isinstance(keyword.value, ast.Constant)
            and keyword.value.value is True
        ):
            original = ast.get_source_segment(
                source, node
            )

            argument = ast.get_source_segment(
                source, node.args[0]
            )

            replacements.append(
                (original, f"render_html({argument})")
            )

    if not replacements:
        continue

    updated = source

    for original, replacement in replacements:
        updated = updated.replace(
            original, replacement
        )

    updated = (
        "from components.html_renderer import render_html\n"
        + updated
    )

    ast.parse(updated)

    backup = path.with_suffix(".py.bak")

    if not backup.exists():
        shutil.copy2(path, backup)

    path.write_text(updated, encoding="utf-8")

    print(f"[FIXED] {path.relative_to(root)}")

print("HTML correction completed.")
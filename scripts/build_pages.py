import argparse
import json
import os
import shutil
from pathlib import Path
from urllib.parse import urlparse


def build(output_dir, api_base_url):
    parsed_url = urlparse(api_base_url)
    if parsed_url.scheme not in {"https", "http"} or not parsed_url.netloc:
        raise ValueError("API_BASE_URL must be an absolute HTTP(S) backend origin.")
    if parsed_url.path not in {"", "/"} or parsed_url.query or parsed_url.fragment:
        raise ValueError("API_BASE_URL must contain only the backend origin, without a path.")

    output = Path(output_dir)
    if output.exists():
        if not output.is_dir():
            raise ValueError(f"Output path is not a directory: {output}")
        if any(output.iterdir()):
            raise ValueError(f"Output directory must be empty: {output}")

    source = Path(__file__).resolve().parents[1]
    output.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source / "frontend" / "index.html", output / "index.html")
    shutil.copy2(source / "frontend" / "app.js", output / "app.js")
    shutil.copy2(source / "app" / "static" / "style.css", output / "style.css")
    (output / "config.js").write_text(
        "window.COMMONPLACE_API_BASE = "
        + json.dumps(f"{parsed_url.scheme}://{parsed_url.netloc}")
        + ";\n",
        encoding="utf-8",
    )
    (output / ".nojekyll").write_text("", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build the static frontend for Pages hosting.")
    parser.add_argument("--output-dir", default="public")
    args = parser.parse_args()
    try:
        build(args.output_dir, os.environ.get("API_BASE_URL", ""))
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(f"Built Pages frontend in {args.output_dir}.")

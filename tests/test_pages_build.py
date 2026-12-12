import pytest

from scripts.build_pages import build


def test_pages_build_creates_frontend_and_api_configuration(tmp_path):
    output = tmp_path / "public"

    build(output, "https://commonplace-api.onrender.com/")

    assert (output / "index.html").is_file()
    assert (output / "app.js").is_file()
    assert (output / "style.css").is_file()
    assert (output / ".nojekyll").is_file()
    assert (
        output / "config.js"
    ).read_text(encoding="utf-8") == (
        'window.COMMONPLACE_API_BASE = "https://commonplace-api.onrender.com";\n'
    )


@pytest.mark.parametrize(
    "api_base_url",
    ["", "commonplace-api.onrender.com", "https://api.example.com/api/v1"],
)
def test_pages_build_requires_an_api_origin(tmp_path, api_base_url):
    with pytest.raises(ValueError):
        build(tmp_path / "public", api_base_url)

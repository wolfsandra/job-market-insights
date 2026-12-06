from pathlib import Path


def test_streamlit_app_has_valid_python_syntax():
    source = Path(__file__).resolve().parents[1].joinpath("app.py").read_text(encoding="utf-8")
    compile(source, "app.py", "exec")

"""Built-in search (no qmd) must handle natural-language questions over the demo stash."""
from mystash.admin import init_content
from mystash.config import Settings
from mystash.hub import Hub


def test_builtin_search_answers_questions_on_demo(tmp_path):
    s = Settings()
    s.home = tmp_path
    s.qmd_bin = "qmd-missing"
    s.qmd_url = "http://127.0.0.1:9"
    init_content(s.content, demo=True)
    res = Hub(s).bench()
    assert res["n"] >= 4 and res["hit1"] == 1.0, res["misses"]

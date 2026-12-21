"""
The results page is not built or run by any test: a renamed ref that is still
used under its old name only shows up as a button that does nothing.
"""

import re
from pathlib import Path

PAGE = Path(__file__).parents[2] / "frontend/components/interclubs/Results.vue"


def test_every_ref_the_results_page_reads_is_declared():
    script = PAGE.read_text(encoding="utf-8").split("</script>")[0]
    used = set(re.findall(r"(?<![\w.$])([A-Za-z_]\w*)\.value\b", script))
    declared = set(re.findall(r"\b(?:const|let)\s+(\w+)", script))
    for names in re.findall(r"\b(?:const|let)\s*\{([^}]*)\}", script):
        declared.update(n.split(":")[-1].strip() for n in names.split(","))
    assert used - declared == set()

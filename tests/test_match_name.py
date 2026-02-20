import pytest
import sys
from pathlib import Path

# Running script from project root directory (vehicle_aero_manager)
project_root = Path(__file__).resolve().parent.parent
sys.path.append(str(project_root))

from ufx_case_setup import process_stl

@pytest.mark.parametrize("target, patterns, mode, expected", [
    ("wheel_FL", ["wheel_.*"], "regex", True),
    ("porous_foam", ["porous"], "startswith", True),
    ("rim_RR", ["RR"], "endswith", True),
    ("outer_cover", ["cover"], "contains", True),
    ("some_other_part", ["abc"], "contains", False),
])
def test_match_name(target, patterns, mode, expected):
    result = process_stl.match_name(target, patterns, mode=mode)
    assert result == expected


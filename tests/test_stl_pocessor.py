import pytest
import sys
from pathlib import Path

# Running script from project root directory (vehicle_aero_manager)
project_root = Path(__file__).resolve().parent.parent
sys.path.append(str(project_root))

from old_files import process_stl_v11 as process_stl

@pytest.mark.parametrize("solids, patterns, mode, expected", [
    # Test regex match
    (["wheel_FL", "wheel_RR", "body"], ["wheel_.*"], "regex", ["wheel_FL", "wheel_RR"]),
    # Test startswith
    (["porous_foam", "porous_mesh", "body"], ["porous"], "startswith", ["porous_foam", "porous_mesh"]),
    # Test endswith
    (["rim_FR", "rim_RR", "wheel"], ["RR"], "endswith", ["rim_RR"]),
    # Test contains
    (["outer_cover", "inner_base"], ["cover"], "contains", ["outer_cover"]),
    # Test negative match
    (["foo", "bar"], ["baz"], "contains", []),
])
def test_extract_solid_names(tmp_path, solids, patterns, mode, expected):
    # Create a dummy STL file with the given solid names
    stl_path = tmp_path / "dummy.stl"
    with open(stl_path, "w") as f:
        for name in solids:
            f.write(f"solid {name}\n")
            f.write("  facet normal 0 0 0\n")
            f.write("    outer loop\n")
            f.write("      vertex 0 0 0\n")
            f.write("      vertex 1 0 0\n")
            f.write("      vertex 0 1 0\n")
            f.write("    endloop\n")
            f.write("  endfacet\n")
            f.write(f"endsolid {name}\n")

    processor = process_stl.STLProcessor([stl_path])
    result = processor.extract_solid_names(target_names=patterns, match_mode=mode)
    assert set(result) == set(expected)


def test_calculate_boundary_box(tmp_path):
    stl_path = tmp_path / "box.stl"
    with open(stl_path, "w") as f:
        f.write("solid part\n")
        f.write("  facet normal 0 0 0\n")
        f.write("    outer loop\n")
        f.write("      vertex 0 0 0\n")
        f.write("      vertex 1 1 1\n")
        f.write("      vertex 2 2 2\n")
        f.write("    endloop\n")
        f.write("  endfacet\n")
        f.write("endsolid part\n")

    processor = process_stl.STLProcessor([stl_path])
    bbox, length = processor.calculate_boundary_box(["part"], mode="include", target_stl=[stl_path])
    assert bbox == [0.0, 2.0, 0.0, 2.0, 0.0, 2.0]


def test_calculate_cog_areaweighted(tmp_path):
    stl_path = tmp_path / "cog.stl"
    with open(stl_path, "w") as f:
        f.write("solid test\n")
        f.write("  facet normal 0 0 0\n")
        f.write("    outer loop\n")
        f.write("      vertex 0 0 0\n")
        f.write("      vertex 1 0 0\n")
        f.write("      vertex 0 1 0\n")
        f.write("    endloop\n")
        f.write("  endfacet\n")
        f.write("endsolid test\n")

    processor = process_stl.STLProcessor([stl_path])
    cog = processor.calculate_cog_areaweighted()
    expected_cog = [1.0 / 3, 1.0 / 3, 0.0]
    assert all(abs(a - b) < 1e-6 for a, b in zip(cog, expected_cog))


def test_get_wheel_axis_centroid(tmp_path):
    stl_path = tmp_path / "wheel_test.stl"

    solids = [
        ("Wheel_FL", [[0, 0, 0], [1, 0, 0], [0, 1, 0]]),          # FR-LH
        ("Wheel_FR", [[0, 2, 0], [1, 2, 0], [0, 3, 0]]),          # FR-RH
        ("Wheel_RL", [[2, 0, 0], [3, 0, 0], [2, 1, 0]]),          # RR-LH
        ("Wheel_RR", [[2, 2, 0], [3, 2, 0], [2, 3, 0]]),          # RR-RH
    ]

    with open(stl_path, "w") as f:
        for name, verts in solids:
            f.write(f"solid {name}\n")
            f.write("  facet normal 0 0 0\n")
            f.write("    outer loop\n")
            for v in verts:
                f.write(f"      vertex {v[0]} {v[1]} {v[2]}\n")
            f.write("    endloop\n")
            f.write("  endfacet\n")
            f.write(f"endsolid {name}\n")

    processor = process_stl.STLProcessor([stl_path])
    output_path = tmp_path / "output"
    output_path.mkdir()

    wheel_info = processor.get_wheel_axis_centroid(
        target_names=["Wheel_"],
        output_path=output_path,
        rim_part_names=None,
        PRECHECK=False
    )

    # 全てのグループにデータが入っているか確認
    for group in ["FR-LH", "FR-RH", "RR-LH", "RR-RH"]:
        assert group in wheel_info
        assert "axis" in wheel_info[group]
        assert "center" in wheel_info[group]
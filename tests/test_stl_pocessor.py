import pytest
import sys
from pathlib import Path

# Running script from project root directory (vehicle_aero_manager)
project_root = Path(__file__).resolve().parent.parent
sys.path.append(str(project_root))

from ufx_case_setup import process_stl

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
    bbox, length = processor.calculate_bounding_box(["part"], mode="include", target_stl=[stl_path])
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


def _write_stl(path, solids):
    """テスト用のASCII STLファイルを生成するヘルパー関数。
    solids: [(name, [[x,y,z], ...]), ...]  各ソリッドに頂点リストを渡す。
    """
    with open(path, "w") as f:
        for name, verts in solids:
            f.write(f"solid {name}\n")
            # 3頂点ずつ1ファセットとして書き出す
            for i in range(0, len(verts), 3):
                tri = verts[i:i+3]
                if len(tri) < 3:
                    break
                f.write("  facet normal 0 0 0\n")
                f.write("    outer loop\n")
                for v in tri:
                    f.write(f"      vertex {v[0]} {v[1]} {v[2]}\n")
                f.write("    endloop\n")
                f.write("  endfacet\n")
            f.write(f"endsolid {name}\n")


def test_extract_solids_and_vertices(tmp_path):
    """extract_solids_and_vertices が各ソリッドの名前と頂点を正しく抽出し、
    2回目の呼び出しでキャッシュを返すことを確認する。"""
    stl_path = tmp_path / "multi.stl"
    _write_stl(stl_path, [
        ("part_A", [[0,0,0],[1,0,0],[0,1,0]]),
        ("part_B", [[1,1,1],[2,1,1],[1,2,1]]),
    ])

    processor = process_stl.STLProcessor([stl_path])

    # 1回目：ファイルから読み込む
    result = processor.extract_solids_and_vertices(stl_path)
    assert len(result) == 2
    names = [name for name, _ in result]
    assert "part_A" in names
    assert "part_B" in names
    # part_A の頂点数が正しいか
    verts_A = [v for name, v in result if name == "part_A"][0]
    assert len(verts_A) == 3

    # 2回目：キャッシュから返ることを確認（同一オブジェクト）
    result_cached = processor.extract_solids_and_vertices(stl_path)
    assert result is result_cached


def test_extract_stl_from_multiple_stl(tmp_path):
    """extract_stl_from_multiple_stl がパターンに合致するソリッドのみを
    出力ファイルに書き出すことを確認する。
    また endsolid 行が solid として誤認識されないことも合わせて検証する。"""
    stl_path = tmp_path / "source.stl"
    _write_stl(stl_path, [
        ("wheel_FL", [[0,0,0],[1,0,0],[0,1,0]]),
        ("body",     [[2,0,0],[3,0,0],[2,1,0]]),
        ("wheel_RR", [[4,0,0],[5,0,0],[4,1,0]]),
    ])

    processor = process_stl.STLProcessor([stl_path])
    output_path = tmp_path / "wheels_only.stl"
    processor.extract_stl_from_multiple_stl(output_path, patterns=["wheel"], match_mode="contains")

    assert output_path.exists()
    content = output_path.read_text()

    # wheel_FL と wheel_RR が含まれ、body は含まれない
    assert "wheel_FL" in content
    assert "wheel_RR" in content
    assert "body" not in content

    # endsolid が solid として誤認識されていないか：
    # solid で始まる行は "solid wheel_FL" / "solid wheel_RR" の2行のみのはず
    solid_start_lines = [l for l in content.splitlines() if l.startswith("solid ")]
    assert len(solid_start_lines) == 2


def test_get_bounding_box_list(tmp_path):
    """get_bounding_box_list が各ソリッドの bounding box を正しく返すことを確認する。"""
    stl_path = tmp_path / "parts.stl"
    _write_stl(stl_path, [
        ("part_X", [[0,0,0],[2,0,0],[0,3,0]]),
        ("part_Y", [[5,5,5],[6,5,5],[5,6,5]]),
    ])

    processor = process_stl.STLProcessor([stl_path])
    bbox_list = processor.get_bounding_box_list()

    assert "part_X" in bbox_list
    assert "part_Y" in bbox_list

    # part_X: x[0,2], y[0,3], z[0,0]
    xmin, xmax, ymin, ymax, zmin, zmax = bbox_list["part_X"]
    assert xmin == pytest.approx(0.0)
    assert xmax == pytest.approx(2.0)
    assert ymin == pytest.approx(0.0)
    assert ymax == pytest.approx(3.0)
    assert zmin == pytest.approx(0.0)
    assert zmax == pytest.approx(0.0)

    # part_Y: x[5,6], y[5,6], z[5,5]
    xmin, xmax, ymin, ymax, zmin, zmax = bbox_list["part_Y"]
    assert xmin == pytest.approx(5.0)
    assert xmax == pytest.approx(6.0)
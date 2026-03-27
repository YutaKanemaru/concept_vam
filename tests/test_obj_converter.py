import pytest
import sys
from pathlib import Path

# Running script from project root directory (vehicle_aero_manager)
project_root = Path(__file__).resolve().parent.parent
sys.path.append(str(project_root))

from ufx_case_setup.obj_converter import STLtoOBJ


def _write_stl(path: Path, solids: list):
    """テスト用のASCII STLファイルを生成するヘルパー関数。
    solids: [(name, [[x,y,z], ...]), ...]
    """
    with open(path, "w") as f:
        for name, verts in solids:
            f.write(f"solid {name}\n")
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


# ===== split_ascii_stl_by_solid =====

def test_split_ascii_stl_by_solid_single(tmp_path):
    """1つのソリッドを含むSTLファイルが正しく分割されることを確認する。"""
    stl_path = tmp_path / "single.stl"
    _write_stl(stl_path, [("part_A", [[0,0,0],[1,0,0],[0,1,0]])])

    converter = STLtoOBJ([stl_path])
    result = converter.split_ascii_stl_by_solid(stl_path)

    assert "part_A" in result
    assert "solid part_A" in result["part_A"]
    assert "endsolid" in result["part_A"]


def test_split_ascii_stl_by_solid_multiple(tmp_path):
    """複数のソリッドが正しく分割され、それぞれの内容が独立していることを確認する。"""
    stl_path = tmp_path / "multi.stl"
    _write_stl(stl_path, [
        ("wheel_FL", [[0,0,0],[1,0,0],[0,1,0]]),
        ("body",     [[2,0,0],[3,0,0],[2,1,0]]),
        ("wheel_RR", [[4,0,0],[5,0,0],[4,1,0]]),
    ])

    converter = STLtoOBJ([stl_path])
    result = converter.split_ascii_stl_by_solid(stl_path)

    assert set(result.keys()) == {"wheel_FL", "body", "wheel_RR"}
    # 各ソリッドの内容に他のソリッドの頂点が混入していないこと
    assert "wheel_FL" in result["wheel_FL"]
    assert "body" not in result["wheel_FL"]


# ===== write_temp_stl =====

def test_write_temp_stl(tmp_path):
    """write_temp_stl が内容を保持した一時ファイルを正しく生成することを確認する。"""
    stl_path = tmp_path / "src.stl"
    _write_stl(stl_path, [("part_A", [[0,0,0],[1,0,0],[0,1,0]])])

    converter = STLtoOBJ([stl_path])
    solids = converter.split_ascii_stl_by_solid(stl_path)
    content = solids["part_A"]

    temp_path = converter.write_temp_stl("part_A", content)

    assert temp_path.exists()
    assert temp_path.read_text() == content


def test_write_temp_stl_special_chars(tmp_path):
    """ソリッド名に特殊文字が含まれる場合、ファイル名が安全に変換されることを確認する。"""
    stl_path = tmp_path / "src.stl"
    _write_stl(stl_path, [("part A/B", [[0,0,0],[1,0,0],[0,1,0]])])

    converter = STLtoOBJ([stl_path])
    temp_path = converter.write_temp_stl("part A/B", "solid part A/B\nendsolid part A/B")

    # スラッシュやスペースがアンダースコアに変換されているはず
    assert "/" not in temp_path.name
    assert temp_path.exists()


# ===== convert_stl_to_obj =====

def test_convert_stl_to_obj_creates_file(tmp_path):
    """convert_stl_to_obj が OBJ ファイルを生成することを確認する。"""
    stl_path = tmp_path / "shape.stl"
    _write_stl(stl_path, [("shape", [[0,0,0],[1,0,0],[0,1,0]])])

    converter = STLtoOBJ([stl_path])
    obj_path = tmp_path / "shape.obj"
    converter.convert_stl_to_obj(stl_path, obj_path, simplify_ratio=0)  # 簡略化なし

    assert obj_path.exists()
    assert obj_path.stat().st_size > 0


def test_convert_stl_to_obj_with_simplify(tmp_path):
    """simplify_ratio が指定された場合でも OBJ ファイルが生成されることを確認する。"""
    stl_path = tmp_path / "shape.stl"
    # 簡略化には面数が必要なので複数ファセット
    with open(stl_path, "w") as f:
        f.write("solid shape\n")
        for x in range(10):
            f.write("  facet normal 0 0 1\n    outer loop\n")
            f.write(f"      vertex {x} 0 0\n      vertex {x+1} 0 0\n      vertex {x} 1 0\n")
            f.write("    endloop\n  endfacet\n")
        f.write("endsolid shape\n")

    converter = STLtoOBJ([stl_path])
    obj_path = tmp_path / "shape_simplified.obj"
    converter.convert_stl_to_obj(stl_path, obj_path, simplify_ratio=0.5)

    assert obj_path.exists()


# ===== process_ascii_stl =====

def test_process_ascii_stl_creates_obj_files(tmp_path):
    """process_ascii_stl が各ソリッドに対応する OBJ ファイルを生成することを確認する。"""
    stl_path = tmp_path / "input.stl"
    _write_stl(stl_path, [
        ("part_A", [[0,0,0],[1,0,0],[0,1,0]]),
        ("part_B", [[1,1,1],[2,1,1],[1,2,1]]),
    ])

    converter = STLtoOBJ([stl_path])
    output_dir = tmp_path / "output"
    converter.process_ascii_stl(output_dir)

    obj_dir = output_dir / "obj"
    assert obj_dir.exists()
    obj_files = list(obj_dir.glob("*.obj"))
    assert len(obj_files) == 2

    # ファイル名に solid 名が含まれること
    obj_names = {f.name for f in obj_files}
    assert any("part_A" in n for n in obj_names)
    assert any("part_B" in n for n in obj_names)


def test_process_ascii_stl_multiple_stl_files(tmp_path):
    """複数のSTLファイルがある場合、それぞれのソリッドが変換されることを確認する。"""
    stl_path1 = tmp_path / "file1.stl"
    stl_path2 = tmp_path / "file2.stl"
    _write_stl(stl_path1, [("solid1", [[0,0,0],[1,0,0],[0,1,0]])])
    _write_stl(stl_path2, [("solid2", [[2,2,2],[3,2,2],[2,3,2]])])

    converter = STLtoOBJ([stl_path1, stl_path2])
    output_dir = tmp_path / "output"
    converter.process_ascii_stl(output_dir)

    obj_files = list((output_dir / "obj").glob("*.obj"))
    assert len(obj_files) == 2

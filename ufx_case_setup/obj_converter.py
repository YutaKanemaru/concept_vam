### Convert STL to OBJ script
### Version: 1.0
### Author: Yuta Kanemaru
### Date: 20250615
### Copy right: Utah Ka Engineering

import re
from pathlib import Path
import tempfile
import trimesh
from ufx_case_setup.process_stl import STLProcessor

class STLtoOBJ(STLProcessor):
    def __init__(self,stl_files):
        super().__init__(stl_files)


    def split_ascii_stl_by_solid(self,input_stl_path: Path) -> dict:
        """
        ASCII STLファイルをsolid単位に分割し、各solidの内容を辞書で返す
        """

        lines = input_stl_path.read_text().splitlines()

        solids = {}
        current_solid = None
        buffer = []

        for line in lines:
            if line.startswith("solid "):
                current_solid = line.strip().split("solid", 1)[1].strip()
                buffer = [line]
            elif line.startswith("endsolid"):
                buffer.append(line)
                solids[current_solid] = "\n".join(buffer)
                buffer = []
                current_solid = None
            elif current_solid:
                buffer.append(line)

        return solids

    def write_temp_stl(self,solid_name: str, solid_content: str) -> Path:
        """
        solidごとのSTLデータを一時ファイルに保存し、そのパスを返す
        """

        safe_name = re.sub(r'[^\w\-]', '_', solid_name)
        temp_path = Path(tempfile.gettempdir()) / f"{safe_name}.stl"
        temp_path.write_text(solid_content)
        return temp_path

    def convert_stl_to_obj(self, stl_path: Path, obj_output_path: Path, simplify_ratio=0.1):
        mesh = trimesh.load(str(stl_path))

        if 0 < simplify_ratio < 1.0:
            try:
                original_faces = len(mesh.faces)
                print(f"Number of faces of original file is {original_faces}")
                target_faces = max(4, int(original_faces * simplify_ratio))  # 面の数で指定
                print(f"Number of faces targeted is: {target_faces}")
                mesh = mesh.simplify_quadric_decimation(target_faces)
            except Exception as e:
                print(f"[Warning] Mesh simplification failed: {e}")

        try:
            mesh.export(str(obj_output_path), file_type='obj')
            print(f"[Info] Exported OBJ: {obj_output_path}")
        except Exception as e:
            print(f"[Error] Failed to export OBJ: {e}")





    def process_ascii_stl(self, output_dir: Path):
        """
        全体処理：複数STLファイル → 各ファイルをsolid単位に分割 → OBJ形式で保存
        """
        self.output_dir = output_dir
        output_dir = output_dir / "obj"
        output_dir.mkdir(parents=True, exist_ok=True)

        for input_stl_path in self.stl_files:
            print(f"\n=== Processing file: {input_stl_path.name} ===")
            solids = self.split_ascii_stl_by_solid(input_stl_path)

            for solid_name, content in solids.items():
                print(f"  Solid: {solid_name}")
                temp_stl = self.write_temp_stl(solid_name, content)

                # 出力ファイル名の安全化
                safe_solid = re.sub(r'[^\w\-]', '_', solid_name)
                base_name = input_stl_path.stem
                output_obj_path = output_dir / f"{base_name}_{safe_solid}.obj"

                self.convert_stl_to_obj(temp_stl, output_obj_path)

                print(f"    Saved: {output_obj_path}")

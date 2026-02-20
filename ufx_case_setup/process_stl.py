### Process stl script
### Version: 7.0
### Author: Yuta Kanemaru
### Date: 20250607
### Copy right: Utah Ka Engineering

# External libaries
import sys
import pandas as pd
import ast
import os
from stl import mesh
import numpy as np
from sklearn.decomposition import PCA
#from scipy.spatial.distance import cdist
from sklearn.preprocessing import normalize
from pathlib import Path
import re
import json





# === Utility functions for solid name matching ===
def match_name(solid_name, patterns, mode="contains"):
    """
    Match solid_name against a list of patterns based on mode.

    Modes:
    - regex: regular expression (default)
    - startswith: pattern at beginning
    - endswith: pattern at end
    - contains: substring match
    """
    for pattern in patterns:
        if mode == "regex":
            if re.search(pattern, solid_name):
                return True
        elif mode == "startswith":
            if solid_name.startswith(pattern):
                return True
        elif mode == "endswith":
            if solid_name.endswith(pattern):
                return True
        elif mode == "contains":
            if pattern in solid_name:
                return True
    return False


class STLProcessor:
    def __init__(self, stl_files):
        self.stl_files = stl_files if isinstance(stl_files, list) else [stl_files]
        self._cached_solids_vertices = {}  # キャッシュ構造

    def extract_solid_names(self, target_names=None, DEBUG_MODE=None, match_mode='contains'):
        print("Extracting solid names from stl files...")
        solid_names = []
        for stl_file in self.stl_files:
            with open(stl_file, "r") as file:
                for line in file:
                    stripped = line.strip()
                    if stripped.startswith("solid"):
                        parts = stripped.split(" ", 1)
                        if len(parts) > 1:
                            solid_name = parts[1]
                            if not target_names or match_name(solid_name, target_names, mode=match_mode):
                                solid_names.append(solid_name)
        if DEBUG_MODE:
            print(solid_names)
        return solid_names

    def extract_solids_and_vertices(self, stl_file):
        if stl_file in self._cached_solids_vertices:
            return self._cached_solids_vertices[stl_file]

        print("Extracting solid and vertices from a stl file...")
        solid_vertices = []
        with open(stl_file, "r") as file:
            current_solid = None
            vertices = []
            for line in file:
                stripped = line.strip()
                if stripped.startswith("solid"):
                    if current_solid and vertices:
                        solid_vertices.append((current_solid, vertices))
                    current_solid = stripped.split(" ", 1)[1]
                    vertices = []
                elif stripped.startswith("vertex"):
                    vertices.append([float(coord) for coord in stripped.split()[1:]])
                elif stripped.startswith("endsolid"):
                    if current_solid and vertices:
                        solid_vertices.append((current_solid, vertices))
                    current_solid = None
                    vertices = []

        self._cached_solids_vertices[stl_file] = solid_vertices  # キャッシュ保存
        return solid_vertices
    
    def extract_stl_from_multiple_stl(
        self,
        output_path: str,
        patterns: list[str],
        match_mode: str = "contains",  # ← match mode を追加
    ):
        """
        複数のASCII STLファイルから、solid名がパターンにマッチするものをすべて抽出し、
        1つのSTLファイルとして保存します。
        """
        collected_solids = []

        for stl_file in self.stl_files:
            with open(stl_file, 'r') as f:
                lines = f.readlines()

            current_solid = []
            in_solid = False
            solid_name = ""

            for line in lines:
                if line.startswith('solid'):
                    in_solid = True
                    current_solid = [line]
                    solid_name = line.strip().split(' ', 1)[1] if len(line.strip().split(' ', 1)) > 1 else ""
                elif line.startswith('endsolid'):
                    current_solid.append(line)
                    in_solid = False
                    if match_name(solid_name, patterns, mode=match_mode):
                        collected_solids.extend(current_solid)
                    current_solid = []

                elif in_solid:
                    current_solid.append(line)

        if collected_solids:
            with open(output_path, 'w') as f:
                current_solid_name = None
                for line in collected_solids:
                    if line.startswith('solid '):
                        current_solid_name = line.strip().split(' ', 1)[1]
                        f.write(line)
                    elif line.startswith('endsolid'):
                        f.write(f'endsolid {current_solid_name}\n')
                        current_solid_name = None
                    else:
                        f.write(line)
            print(f"✅ {len(self.stl_files)}ファイルから抽出 → {output_path} に保存しました。")
        else:
            print("⚠️ 一致するsolidは見つかりませんでした。")

    
    
    def calculate_bounding_box(self, name_patterns, mode="exclude", match_mode="contains", target_stl=None,DEBUG_MODE=None):
        """
        Generalized bounding box calculator.

        Parameters:
            name_patterns (list): 対象または除外する名前（文字列または正規表現）
            mode (str): "include"（対象のみ）または "exclude"（除外）
            use_regex (bool): True の場合、正規表現でマッチング

        Returns:
            list: [xMin, xMax, yMin, yMax, zMin, zMax]
        """
        overall_min = np.array([np.inf, np.inf, np.inf])
        overall_max = np.array([-np.inf, -np.inf, -np.inf])
        found = False

        target_files = self.stl_files if not target_stl else target_stl

        for stl_file in target_files:
            solids = self.extract_solids_and_vertices(stl_file)
            print(f"Calculating boundary box ({mode}) with: {name_patterns} in {stl_file}")

            for solid_name, vertices in solids:
                matched = match_name(solid_name, name_patterns,mode=match_mode)
            
                should_use = (matched if mode == "include" else not matched)

                if should_use:
                    found = True
                    v_array = np.array(vertices)
                    solid_min = np.min(v_array, axis=0)
                    solid_max = np.max(v_array, axis=0)
                    overall_min = np.minimum(overall_min, solid_min)
                    overall_max = np.maximum(overall_max, solid_max)
                    if DEBUG_MODE:
                        print(f"Solid '{solid_name}':")
                        print(f"  Min: {solid_min}")
                        print(f"  Max: {solid_max}")

        if not found:
            print("No matching solids found.")

        

        bounding_box = [
            overall_min[0], overall_max[0],
            overall_min[1], overall_max[1],
            overall_min[2], overall_max[2]
        ]

        bounding_box = [float(num) for num in bounding_box]

        car_length = [
            overall_max[0] - overall_min[0],
            overall_max[1] - overall_min[1],
            overall_max[2] - overall_min[2]
        ]
        #car_length = ["{:.3f}".format(n) for n in car_length]

        if DEBUG_MODE:

            print(f"Bounding box ({mode}) for {name_patterns}:")
            print(f"  xMin: {bounding_box[0]}, xMax: {bounding_box[1]}")
            print(f"  yMin: {bounding_box[2]}, yMax: {bounding_box[3]}")
            print(f"  zMin: {bounding_box[4]}, zMax: {bounding_box[5]}")
            print(f"Car length:")
            print(f"  x: {car_length[0]} m, y: {car_length[1]} m, z: {car_length[2]} m.")

        return bounding_box, car_length
    
    def get_bounding_box_list(self):
        print("Generating boundary box list for all parts IDs ...")
        all_solids = {}  

        for stl_file in self.stl_files:
            current_solid = None
            vertices = []

            with open(stl_file, 'r') as file:
                for line in file:
                    tokens = line.strip().split()

                    if not tokens:
                        continue

                    if tokens[0] == 'solid':
                        current_solid = tokens[1] if len(tokens) > 1 else 'unnamed'
                        vertices = []

                    elif tokens[0] == 'vertex':
                        vertex = list(map(float, tokens[1:4]))
                        vertices.append(vertex)

                    elif tokens[0] == 'endsolid':
                        if current_solid and vertices:
                            xs, ys, zs = zip(*vertices)
                            bbox = {
                                'x': [min(xs), max(xs)],
                                'y': [min(ys), max(ys)],
                                'z': [min(zs), max(zs)]
                            }
                            bbox_list = bbox['x'] + bbox['y'] + bbox['z']
                            # ここでsolid名をフラットに格納
                            all_solids[current_solid] = bbox_list
                        current_solid = None
                        vertices = []

        return all_solids  # ←ファイル名階層なし

    def calculate_cog_areaweighted(self,target_stl_list=None):
        total_area = 0.0
        weighted_sum = np.zeros(3)

        target_files = self.stl_files if not target_stl_list else target_stl_list

        for stl_file in target_files:
            stl_mesh = mesh.Mesh.from_file(stl_file)
            for i in range(len(stl_mesh.vectors)):
                v1, v2, v3 = stl_mesh.vectors[i]
                triangle_center = (v1 + v2 + v3) / 3.0
                triangle_area = 0.5 * np.linalg.norm(np.cross(v2 - v1, v3 - v1))
                weighted_sum += triangle_center * triangle_area
                total_area += triangle_area


        cog = weighted_sum / total_area if total_area != 0 else np.zeros(3)
        print(f"COG (area-weighted): {cog}")
        return cog
    
    
    def calculate_pca_axis_and_center(self, cog: np.ndarray, target_stl=None, use_cog_for_center=True):
        """
        PCAにより回転軸と、COGからの回転中心を求める

        Parameters:
        - cog: 重心（外部で計算したものを渡す）
        - target_stl: 対象STLファイルのリスト（省略時はself.stl_files）

        Returns:
        - axis: 回転軸（単位ベクトル）
        - center: 回転軸上のCOGからの垂線の足（回転中心）
        """
        target_files = self.stl_files if not target_stl else target_stl
        total_vertices = []

        for stl_file in target_files:
            stl_mesh = mesh.Mesh.from_file(stl_file)
            total_vertices.append(stl_mesh.vectors.reshape(-1, 3))

        all_vertices = np.vstack(total_vertices)

        pca = PCA(n_components=3)
        pca.fit(all_vertices)

        axis = pca.components_[2]
        axis = axis / np.linalg.norm(axis)

        # COGから回転軸への垂線の足
        proj_length = np.dot(cog, axis)
        if use_cog_for_center:
            center = cog
        else:
            center = proj_length * axis

        print(f"Calculated rotational axis: {axis}")
        print(f"Calculated centre of rotation: {center}")

        return axis, center



            
    

    def get_wheel_groups(self, target_names, rim_part_names=None, DEBUG_MODE=None, match_mode="contains"):
        # 初期化
        base_group = {"solid_names": []}
        if rim_part_names:
            base_group["rim_part_names"] = []
        wheel_groups = {key: {k: list(v) for k, v in base_group.items()} for key in ["FR-LH", "FR-RH", "RR-LH", "RR-RH"]}

        try:
            cog = self.calculate_cog_areaweighted()
        except ValueError as e:
            print(e)
            return wheel_groups

        for stl_file in self.stl_files:
            solids = self.extract_solids_and_vertices(stl_file)
            for solid_name, vertices in solids:
                if match_name(solid_name, target_names, mode=match_mode):
                    vertices = np.array(vertices)
                    x_mean = np.mean(vertices[:, 0])
                    y_mean = np.mean(vertices[:, 1])

                    if DEBUG_MODE:
                        print(f'X mean, Y mean for {solid_name} is {x_mean}, {y_mean}')

                    if x_mean < cog[0] and y_mean < cog[1]:
                        group = "FR-LH"
                    elif x_mean < cog[0] and y_mean > cog[1]:
                        group = "FR-RH"
                    elif x_mean > cog[0] and y_mean < cog[1]:
                        group = "RR-LH"
                    else:
                        group = "RR-RH"

                    wheel_groups[group]["solid_names"].append(solid_name)

                    if rim_part_names and match_name(solid_name, rim_part_names, mode=match_mode):
                        wheel_groups[group]["rim_part_names"].append(solid_name)
                else:
                    if DEBUG_MODE:
                        print(f'Solid name {solid_name} does not match any target name')

        if DEBUG_MODE:
            for group, data in wheel_groups.items():
                print(f"Solids in {group}: {data['solid_names']}")
            print(f'wheel group: {wheel_groups}')

        return wheel_groups


    def get_groups(self, target_names, exclude_parts=None, match_mode="contains"):
        all_parts = self.extract_solid_names()

        if exclude_parts:
            filtered_parts = []
            for part in all_parts:
                if not match_name(part, exclude_parts, mode=match_mode):
                    filtered_parts.append(part)
            all_parts = filtered_parts

        groups = {}
        for pattern in target_names:
            groups[pattern] = {"solid_names": []}
            for part in all_parts:
                if match_name(part, [pattern], mode=match_mode):
                    groups[pattern]["solid_names"].append(part)

        return groups


    def get_wheel_axis_centroid(self,target_names,output_path,rim_part_names=None,PRECHECK=None):
        """
        1. Get target names
        2. Get wheel groups with target names
        3. Generate stl per wheel groups
        4. Calculate COG and Axis per group
        5. Add dictionary for wheel groups to store info
        
        Args:
            target_names (list): ターゲットとなる車輪のsolid名一覧。
            output_path (Path): 出力ディレクトリのパス。
            rim_part_names (list, optional): リムに相当するsolid名一覧。指定されている場合はリムから軸と重心を計算する。
            PRECHECK (bool, optional): Trueの場合、軸と重心のチェック用STLファイルも保存する。

        Returns:
            dict: 各ホイールグループの重心（center）と回転軸（axis）を含む辞書。
        """

        # Group wheel for each corners
        wheel_info = self.get_wheel_groups(target_names,rim_part_names=rim_part_names)

        # Genereate directory for output
        output_stl_dir = output_path / "stl/wheels"
        output_check_dir = output_path / "stl/checks"
        output_stl_dir.mkdir(parents=True, exist_ok=True)
        output_check_dir.mkdir(parents=True, exist_ok=True)

        # Generate stl per wheel groups

        for group, data in wheel_info.items():
            print(f"Extracting stl file for {group}.")
            print(f"Parts inside {group} is {data['solid_names']}.")
            #Extracting stl for each wheels for check.
            output_path_wheel = output_stl_dir / f"{group}.stl"
            output_path_rim = output_stl_dir / f"{group}_rim.stl"
            output_path_checks = output_check_dir / f"{group}_checks.stl"
            if not rim_part_names:
                print("Calculating cog and axis of wheels using wheel assembly.")
                self.extract_stl_from_multiple_stl(output_path_wheel,patterns=data["solid_names"])
                cog_calculated = self.calculate_cog_areaweighted(target_stl_list=[output_path_wheel])
                axis, center = self.calculate_pca_axis_and_center(cog_calculated,target_stl=[output_path_wheel])
            else:
                print("Calculating cog and axis of wheels using rim part.")
                #self.extract_stl_from_multiple_stl(output_path_wheel,patterns=data["solid_names"])
                print(f"Saving stl file for rim parts {data['rim_part_names']}")
                self.extract_stl_from_multiple_stl(output_path_rim,patterns=data["rim_part_names"])
                cog_calculated = self.calculate_cog_areaweighted(target_stl_list=[output_path_rim])
                axis, center = self.calculate_pca_axis_and_center(cog_calculated,target_stl=[output_path_rim])
            # Calculating axis and center of the rotation for each wheels.
            wheel_info[group]["axis"] = axis.tolist()
            wheel_info[group]["center"] = center.tolist()
            if PRECHECK:
                if not rim_part_names:
                    precheck_stl = output_path_wheel
                else:
                    precheck_stl = output_path_rim
                self.save_axis_overlay_stl(stl_file=precheck_stl, axis=axis, center=center, output_path=output_path_checks)

        
        print(wheel_info)
        return wheel_info


    def get_porous_axis_centroid(self,target_names,output_path,exclude_parts=None,PRECHECK=True):
        """
        1. Get target names
        2. Generate group per porous media
        3. Generate stl per porous media group
        4. Calculate COG and Axis per group
         
        Args:
            stl_files (list): STLファイルパスのリスト。
            target_strings (list): 対象とするsolid名に含まれる文字列のリスト。

        Returns:
            dict: 分類された全てのsolidの重心と回転軸の計算結果。
        """

        # Get group (parts) with target names
        porous_info = self.get_groups(target_names, exclude_parts=exclude_parts)

        output_porous_dir = output_path / "stl/porous"
        output_checks_dir = output_path / "stl/checks"
        output_porous_dir.mkdir(parents=True,exist_ok=True)
        output_checks_dir.mkdir(parents=True,exist_ok=True)

        # Generate stl per porous groups
    
        for group, data in porous_info.items():
            print(f"Extracting stl file for {group}.")
            print(f"Parts inside {group} is {data['solid_names']}.")
            output_path_porous = output_porous_dir / f"{group}.stl"
            output_path_checks = output_checks_dir / f"{group}_checks.stl"
            self.extract_stl_from_multiple_stl(output_path_porous,patterns=data["solid_names"])
            cog_calculated = self.calculate_cog_areaweighted(target_stl_list=[output_path_porous])
            axis, center = self.calculate_pca_axis_and_center(cog_calculated,target_stl=[output_path_porous])
            porous_info[group]["axis"] = axis.tolist()
            porous_info[group]["center"] = center.tolist()
            if PRECHECK:
                self.save_axis_overlay_stl(stl_file=output_path_porous, axis=axis, center=center, output_path=output_path_checks, pair=True)

        
        print(porous_info)
        return porous_info


    def create_axis_stl(self,center, axis, length=0.3, radius=0.01, segments=30):
        """
        中心と方向ベクトルをもとに、棒状の軸をSTLメッシュで生成する。

        Parameters:
        - center: 回転中心（3次元ベクトル）
        - axis: 回転軸（単位ベクトル）
        - length: 棒の全長（mm）
        - radius: 棒の半径（mm）
        - segments: 円の分割数（解像度）

        Returns:
        - axis_mesh: `stl.mesh.Mesh` オブジェクト
        """
        # 両端点
        p1 = center - axis * (length / 2)
        p2 = center + axis * (length / 2)

        # 円筒の側面を三角形で生成
        angle = np.linspace(0, 2 * np.pi, segments, endpoint=False)
        circle = np.array([[np.cos(a), np.sin(a), 0] for a in angle]) * radius

        # 回転軸方向に合わせてローカル座標系を回転
        def get_rotation_matrix(axis):
            z = axis / np.linalg.norm(axis)
            up = np.array([0, 0, 1])
            if np.allclose(z, up):  # 特殊ケース：z軸
                return np.eye(3)
            x = np.cross(up, z)
            x /= np.linalg.norm(x)
            y = np.cross(z, x)
            return np.stack([x, y, z], axis=1)

        R = get_rotation_matrix(axis)
        circle_rotated = circle @ R.T

        # 上下2つの円
        circle_bottom = p1 + circle_rotated
        circle_top = p2 + circle_rotated

        faces = []
        for i in range(segments):
            j = (i + 1) % segments
            # 側面2枚
            faces.append([circle_bottom[i], circle_top[i], circle_top[j]])
            faces.append([circle_bottom[i], circle_top[j], circle_bottom[j]])

        data = np.zeros(len(faces), dtype=mesh.Mesh.dtype)
        axis_mesh = mesh.Mesh(data)
        for i, tri in enumerate(faces):
            axis_mesh.vectors[i] = tri

        return axis_mesh
    
    def create_axis_pair_stl(self, center, axis, length=0.3, radius=0.01, segments=30):
        """
        指定した軸と、それに直交するベクトルをそれぞれ円柱で描画する。

        Parameters:
        - center: 円柱の中心位置
        - axis: 主軸の方向ベクトル（正規化されていること）
        - length, radius, segments: 円柱のパラメータ

        Returns:
        - combined: 2本の軸を合成した stl.mesh.Mesh オブジェクト
        """
        def get_rotation_matrix(axis):
            z = axis / np.linalg.norm(axis)
            up = np.array([0, 0, 1])
            if np.allclose(z, up):  # z軸と平行なとき
                return np.eye(3)
            x = np.cross(up, z)
            x /= np.linalg.norm(x)
            y = np.cross(z, x)
            return np.stack([x, y, z], axis=1)

        def create_single_axis(center, direction):
            direction = direction / np.linalg.norm(direction)
            p1 = center - direction * (length / 2)
            p2 = center + direction * (length / 2)
            angle = np.linspace(0, 2 * np.pi, segments, endpoint=False)
            circle = np.array([[np.cos(a), np.sin(a), 0] for a in angle]) * radius

            R = get_rotation_matrix(direction)
            circle_rotated = circle @ R.T
            circle_bottom = p1 + circle_rotated
            circle_top = p2 + circle_rotated

            faces = []
            for i in range(segments):
                j = (i + 1) % segments
                faces.append([circle_bottom[i], circle_top[i], circle_top[j]])
                faces.append([circle_bottom[i], circle_top[j], circle_bottom[j]])

            data = np.zeros(len(faces), dtype=mesh.Mesh.dtype)
            axis_mesh = mesh.Mesh(data)
            for i, tri in enumerate(faces):
                axis_mesh.vectors[i] = tri

            return axis_mesh

        # 主軸
        main_axis = create_single_axis(center, axis)

        # 法線方向ベクトルを生成（任意の直交ベクトルを計算）
        if np.allclose(axis, [0, 0, 1]):
            normal = np.array([1, 0, 0])
        else:
            normal = np.cross(axis, [0, 0, 1])
            normal /= np.linalg.norm(normal)

        normal_axis = create_single_axis(center, normal)

        # 2つのメッシュを結合
        combined_data = np.concatenate([main_axis.data, normal_axis.data])
        combined_mesh = mesh.Mesh(combined_data.copy())

        return combined_mesh

    
    def save_axis_overlay_stl(self,stl_file, axis, center, output_path, pair=None):
        """
        WheelのSTL群と、Axis線を合成して1つのSTLに保存。

        Parameters:
        - wheel_stl_paths: STLファイル（そのグループに属するWheel）, expecting each wheel has single stl file.
        - axis: PCAで得た単位ベクトル
        - center: PCAで得た中心点
        - output_path: 保存先ファイル名
        """
        print(f"Loading stl file {stl_file}")
        wheel_mesh = mesh.Mesh.from_file(stl_file)
        if pair:
            axis_mesh = self.create_axis_pair_stl(center=center, axis=axis, length=0.3, radius=0.01, segments=30)
        else:
            axis_mesh = self.create_axis_stl(center=center, axis=axis, length=0.3, radius=0.01, segments=30)


        all_data = np.concatenate([wheel_mesh.data, axis_mesh.data])
        full_mesh = mesh.Mesh(all_data)
        full_mesh.save(f"{output_path}")
        print(f"✅ 保存完了: {output_path}")

    





# === Class Structure Separation ===

class SolidParser:
    def __init__(self, processor):
        self.processor = processor

    def extract_names(self, patterns=None, mode='contains', debug=False):
        return self.processor.extract_solid_names(patterns, DEBUG_MODE=debug, match_mode=mode)

class WheelAnalyzer:
    def __init__(self, processor):
        self.processor = processor

    def analyze(self, target_names, output_path, rim_part_names=None, PRECHECK=False):
        return self.processor.get_wheel_axis_centroid(target_names, output_path, rim_part_names, PRECHECK=PRECHECK)

class PorousAnalyzer:
    def __init__(self, processor):
        self.processor = processor

    def analyze(self, target_names, output_path, exclude_parts=None, PRECHECK=True):
        return self.processor.get_porous_axis_centroid(target_names, output_path, exclude_parts, PRECHECK=PRECHECK)


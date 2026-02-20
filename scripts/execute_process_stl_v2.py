### Execute script (refactored)
### Version: 3.2
### Author: Yuta Kanemaru
### Date: 20250702
### Copy right: Utah Ka Engineering

import json
from pathlib import Path
import sys

# Running script from project root directory (vehicle_aero_manager)
project_root = Path(__file__).resolve().parent.parent
sys.path.append(str(project_root))

# Importing python modules
from ufx_case_setup import process_stl
from ufx_case_setup import obj_converter

class STLProcessingPipeline:
    def __init__(self, stl_dir, output_dir, options, target_names):
        self.stl_dir = Path(stl_dir)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.stl_files = [f for f in self.stl_dir.iterdir() if f.suffix.lower() == ".stl"]
        self.geometry = process_stl.STLProcessor(self.stl_files)
        self.solid_parser = process_stl.SolidParser(self.geometry)
        self.wheel_analyzer = process_stl.WheelAnalyzer(self.geometry)
        self.porous_analyzer = process_stl.PorousAnalyzer(self.geometry)
        self.output_data = {}
        self.options = options
        self.target_names = target_names

    def load_or_cache(self, key, compute_func, cache_filename):
        cache_path = self.output_dir / "cache" / cache_filename
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        if cache_path.exists():
            with open(cache_path, "r") as f:
                print(f"[Cache] Loaded {key} from {cache_path}")
                self.output_data[key] = json.load(f)
        else:
            result = compute_func()
            self.output_data[key] = result
            with open(cache_path, "w") as f:
                json.dump(result, f, indent=2)
            print(f"[Compute] Saved {key} to {cache_path}")

    def should_skip_obj_conversion(self):
        obj_dir = self.output_dir / "obj"
        if obj_dir.exists():
            print(f"[Cache] OBJ directory already exists at {obj_dir}. Skipping conversion.")
            return True
        return False

    def run(self):
        if self.options.get("export_part_ID"):
            self.load_or_cache("geometry_part_ID",
                               lambda: self.solid_parser.extract_names(),
                               "geometry_part_ID.json")

        if self.options.get("calculate_car_bounding_box"):
            mode = 'exclude' if self.options.get("car_bounding_box_with_exclude") else 'include'
            patterns = self.target_names.get("calculate_car_bounding_box", [""])
            car_bbox_cache = self.output_dir / "cache" / "car_bounding_box.json"
            car_dim_cache  = self.output_dir / "cache" / "car_dimention.json"
            car_bbox_cache.parent.mkdir(parents=True, exist_ok=True)
            if car_bbox_cache.exists() and car_dim_cache.exists():
                with open(car_bbox_cache) as f:
                    self.output_data["car_bounding_box"] = json.load(f)
                    print(f"[Cache] Loaded car_bounding_box from {car_bbox_cache}")
                with open(car_dim_cache) as f:
                    self.output_data["car_dimention"] = json.load(f)
                    print(f"[Cache] Loaded car_dimention from {car_dim_cache}")
            else:
                car_bounding_box, car_dimention = self.geometry.calculate_bounding_box(patterns, mode=mode)
                self.output_data["car_bounding_box"] = car_bounding_box
                self.output_data["car_dimention"] = car_dimention
                with open(car_bbox_cache, "w") as f:
                    json.dump(car_bounding_box, f, indent=2)
                    print(f"[Compute] Saved car_bounding_box to {car_bbox_cache}")
                with open(car_dim_cache, "w") as f:
                    json.dump(car_dimention, f, indent=2)
                    print(f"[Compute] Saved car_dimention to {car_dim_cache}")

        if self.options.get("generate_bounding_box_list"):
            self.load_or_cache("bounding_box_list",
                               lambda: self.geometry.get_bounding_box_list(),
                               "bounding_box_list.json")

        if self.options.get("calculate_wheel"):
            self.load_or_cache("wheel_info",
                               lambda: self.wheel_analyzer.analyze(
                                   target_names=self.target_names.get("wheel", []),
                                   rim_part_names=self.target_names.get("rim", None),
                                   output_path=self.output_dir,
                                   PRECHECK=self.options.get("PRECHECK", False)),
                               "wheel_info.json")

        if self.options.get("calculate_porous"):
            self.load_or_cache("porous_info",
                               lambda: self.porous_analyzer.analyze(
                                   self.target_names.get("porous", []),
                                   output_path=self.output_dir,
                                   PRECHECK=self.options.get("PRECHECK", False)),
                               "porous_info.json")

        if self.options.get("generate_obj") and not self.should_skip_obj_conversion():
            obj_geometry = obj_converter.STLtoOBJ(self.stl_files)
            obj_geometry.process_ascii_stl(self.output_dir)

        if self.options.get("export_json"):
            output_path = self.output_dir / "geometry_info.json"
            with open(output_path, "w") as f:
                json.dump(self.output_data, f, indent=2)
            print(f"[Output] JSON saved to {output_path}")
        else:
            print(self.output_data)


if __name__ == "__main__":
    BASE_DIR = Path(__file__).resolve().parent.parent

    # config file path, THIS NEEDS TO BE INPUT EXPLICITLY.
    config_path = BASE_DIR / "ufx_case_setup" / "external_aero_template.json"

    # 読み込み
    with open(config_path, "r", encoding="utf-8") as f:
        config = json.load(f)

    data_path = config["data_path"]
    stl_process_options = config["stl_process_options"]
    target_names = config["target_names"]

    # プロジェクトのルートパス（任意で定義、相対パスを合わせる場合）
    BASE_DIR = Path(__file__).resolve().parent.parent

    # 設定ファイルの相対パスを絶対パスに直す場合
    stl_dir = BASE_DIR / data_path["stl_dir"]
    output_dir = BASE_DIR / data_path["output_dir"]

    pipeline = STLProcessingPipeline(
        stl_dir=stl_dir,
        output_dir=output_dir,
        options=stl_process_options,
        target_names=target_names
    )
    pipeline.run()



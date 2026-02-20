### Execute script for generate settings
### Version: 1
### Author: Yuta Kanemaru
### Date: 20250702
### Copy right: Utah Ka Engineering

import json
from pathlib import Path
import sys

# Running script from project root directory (vehicle_aero_manager)
project_root = Path(__file__).resolve().parent.parent
sys.path.append(str(project_root))

from ufx_case_setup import generate_setting_v2 as generate_setting


def load_json_file(file_path):
    """JSONファイル読み込み"""
    try:
        with open(file_path, "r") as f:
            return json.load(f)
    except Exception as e:
        raise RuntimeError(f"Error loading {file_path}: {e}")

# Base dir needs to be moved to run directory in future.
output_dir = project_root / "ufx_case_setup" / "output_data"
template_dir = project_root / "ufx_case_setup"


# ファイル読み込み
geometry_info_input = load_json_file(output_dir / "geometry_info.json")
#print(f"[INFO] Geometry Info Loaded: {geometry_info_input}")
external_aero_template = load_json_file(template_dir / "external_aero_template.json")
#print(f"[INFO] Setting Template Loaded: {external_aero_template}")

# option and parameter parser with class
setup_option = generate_setting.SetupOption.from_dict(external_aero_template["setup_option"])
param_values = generate_setting.SimulationParameterValues.from_dict(external_aero_template["simulation_parameter"])
geometry_info = generate_setting.GeometryInfo.from_dict(geometry_info_input)
# option and parameter from json files loaded.
stl_dir_path = project_root / external_aero_template["data_path"]["stl_dir"]
target_names = external_aero_template["target_names"]


##### Calculation section #####
# Simulation Section
simulation_section_calculator = generate_setting.SimulationSectionCalculator(setup_option,param_values,geometry_info)
simulation_section = simulation_section_calculator.get_calculated_values()

# Geometrty Section
geometry_section_calculator = generate_setting.GeometrySectionCalculator(setup_option,param_values,geometry_info)
source_file = geometry_section_calculator.get_stl_files(stl_dir_path) #Source file is uFX teminology for stl files
baffle_parts = geometry_section_calculator.get_target_part_list(target_names,geometry_info["geometry_part_ID"])





# 結果出力
output_file = output_dir / "calculated_values.json"
with open(output_file,"w",encoding="utf-8") as f:
    json.dump(simulation_section,f,indent=2,ensure_ascii=False)
    json.dump(source_file,f,indent=2,ensure_ascii=False)
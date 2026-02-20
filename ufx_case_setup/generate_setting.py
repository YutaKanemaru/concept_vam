### Simulation Setup Script
### Version: 1.0
### Author: Yuta Kanemaru
### Date: 2025-06-07
### Copyright: Utah Ka Engineering

import json
import math
from dataclasses import dataclass, field
from operator import contains
from typing import List,Dict,Tuple,Optional
from pathlib import Path

import stl
from ufx_case_setup import process_stl


### 
### Using dataclass decorator to set dictionary from .json input.
###

################ Parser Class for simulation options ###############
# This has nested structure according to .json format
@dataclass
class SimulationOption:
    temperature_degree: bool = True
    simulation_time_with_FP: bool = False

    @classmethod
    def from_dict(cls, d):
        return cls(**d)

@dataclass
class MeshingOption:
    triangle_splitting: bool = True
    domain_bounding_box_relative: bool = True
    box_offset_relative: bool = True
    box_refinement_porous: bool = True

    @classmethod
    def from_dict(cls, d):
        return cls(**d)

@dataclass
class GroundOption:
    moving_ground: bool = True
    no_slip_static_ground_patch: bool = True
    ground_zmin_auto: bool = True
    boundary_layer_suction_position_from_belt_xmin: bool = True

    @classmethod
    def from_dict(cls, d):
        return cls(**d)

@dataclass
class BeltOption:
    opt_belt_system: bool = True
    num_belts: int = 5
    include_wheel_belt_forces: bool = False
    wheel_belt_location_auto: bool = True

    @classmethod
    def from_dict(cls, d):
        return cls(**d)

@dataclass
class TurbulenceGeneratorOption:
    activate_body_tg: bool = True
    activate_ground_tg: bool = True

    @classmethod
    def from_dict(cls, d):
        return cls(**d)

@dataclass
class BoundaryConditionOption:
    ground: GroundOption
    belt: BeltOption
    turbulence_generator: TurbulenceGeneratorOption

    @classmethod
    def from_dict(cls, d):
        return cls(
            ground=GroundOption.from_dict(d["ground"]),
            belt=BeltOption.from_dict(d["belt"]),
            turbulence_generator=TurbulenceGeneratorOption.from_dict(d["turbulence_generator"]),
        )

@dataclass
class SetupOption:
    simulation: SimulationOption
    meshing: MeshingOption
    boundary_condition: BoundaryConditionOption

    @classmethod
    def from_dict(cls, d):
        return cls(
            simulation=SimulationOption.from_dict(d["simulation"]),
            meshing=MeshingOption.from_dict(d["meshing"]),
            boundary_condition=BoundaryConditionOption.from_dict(d["boundary_condition"])
        )
    

################   Parser Class for getting simulation parameters  ###############
@dataclass
class SimulationParameterValues:
    """物理パラメータ保持"""
    inflow_velocity: float
    yaw_angle_vehicle: float = 0
    ground_height: float = 0
    tyre_merge_distance: float = 10
    density: float = 1.2041
    dynamic_viscosity: float = 1.8194e-5
    temperature: float = 20
    specific_gas_constant: float = 287.05
    simulation_time: float = 2
    simulation_time_FP: float = 30
    finest_resolution_size: float = 0.0015
    number_of_resolution: int = 7
    mach_factor: float = 2
    num_ramp_up_iter: int = 200

    @classmethod
    def from_dict(cls,d):
        return cls(**d)
    

################   Parser class for getting setup ###############
@dataclass
class XYValue:
    x: float = 1
    y: float = 1

    @classmethod
    def from_dict(cls, d: dict) -> 'XYValue':
        return cls(**d)


@dataclass
class BoxRefinement:
    level: int
    box: List[float]

    @classmethod
    def from_dict(cls, d: dict) -> 'BoxRefinement':
        return cls(level=d["level"], box=d["box"])

@dataclass
class PartBoxRefinement:
    level: int
    offset: float
    parts: List[str]

    @classmethod
    def from_dict(cls, d: dict) -> 'PartBoxRefinement':
        return cls(**d)

@dataclass
class OffsetRefinement:
    level: int
    num_offset: int
    parts: List[str]

    @classmethod
    def from_dict(cls, d: dict) -> 'OffsetRefinement':
        return cls(**d)

@dataclass
class CustomRefinement:
    level: int
    parts: List[str]

    @classmethod
    def from_dict(cls, d: dict) -> 'CustomRefinement':
        return cls(**d)


# --- meshing セクション ---
@dataclass
class Meshing:
    box_refinement: Dict[str, BoxRefinement]
    part_box_refinement: Dict[str, PartBoxRefinement]
    offset_refinement: Dict[str, OffsetRefinement]
    custom_refinement: Dict[str, CustomRefinement]

    @classmethod
    def from_dict(cls, d: dict) -> 'Meshing':
        return cls(
            box_refinement={k: BoxRefinement.from_dict(v) for k, v in d.get("box_refinement", {}).items()},
            part_box_refinement={k: PartBoxRefinement.from_dict(v) for k, v in d.get("part_box_refinement", {}).items()},
            offset_refinement={k: OffsetRefinement.from_dict(v) for k, v in d.get("offset_refinement", {}).items()},
            custom_refinement={k: CustomRefinement.from_dict(v) for k, v in d.get("custom_refinement", {}).items()},
        )
    
# --- boundary_condition_input セクション ---
@dataclass
class Belts:
    belt_size_wheel: XYValue
    belt_size_center: XYValue
    belt_center_position_fr_lh: XYValue
    belt_center_position_fr_rh: XYValue
    belt_center_position_rr_lh: XYValue
    belt_center_position_rr_rh: XYValue
    belt_center_position_center: XYValue

    @classmethod
    def from_dict(cls, d: dict) -> 'Belts':
        default_xy = {"x": 0, "y": 0}

        return cls(
            belt_size_wheel=XYValue.from_dict(d["belt_size_wheel"]),
            belt_size_center=XYValue.from_dict(d["belt_size_center"]),
            belt_center_position_fr_lh=XYValue.from_dict(d.get("belt_center_position_fr_lh", default_xy)),
            belt_center_position_fr_rh=XYValue.from_dict(d.get("belt_center_position_fr_rh", default_xy)),
            belt_center_position_rr_lh=XYValue.from_dict(d.get("belt_center_position_rr_lh", default_xy)),
            belt_center_position_rr_rh=XYValue.from_dict(d.get("belt_center_position_rr_rh", default_xy)),
            belt_center_position_center=XYValue.from_dict(d.get("belt_center_position_center", default_xy))
        )


@dataclass
class BoundaryConditionInput:
    belts: Belts
    boundary_layer_suction_xpos: float

    @classmethod
    def from_dict(cls, d: dict) -> 'BoundaryConditionInput':
        return cls(
            belts=Belts.from_dict(d["belts"]),
            boundary_layer_suction_xpos=d.get("boundary_layer_suction_xpos",-1.1)
        )


# --- setup 全体 ---

@dataclass
class Setup:
    domain_bounding_box: List[float]
    meshing: Meshing
    boundary_condition_input: BoundaryConditionInput

    @classmethod
    def from_dict(cls, d: dict) -> 'Setup':
        return cls(
            domain_bounding_box=d["domain_bounding_box"],
            meshing=Meshing.from_dict(d["meshing"]),
            boundary_condition_input=BoundaryConditionInput.from_dict(d["boundary_condition_input"])
        )



    
### 
### Parser class for geometry info (reading geometry_info.json)
###
    
@dataclass
class CarBoundaryBox:
    x: List[float]
    y: List[float]
    z: List[float]

@dataclass
class WheelInfo:
    solid_names: List[str]
    axis: List[float]
    center: List[float]
    rim_part_names: Optional[List[str]] = None

@dataclass
class PorousInfo:
    solid_names: List[str]
    axis: List[float]
    center: List[float]

@dataclass
class GeometryInfo:
    geometry_part_ID: List[str]
    car_bounding_box: List[float]
    car_dimention: List[float]
    bounding_box_list: Dict[str, list]
    wheel_info: Dict[str, WheelInfo]
    porous_info: Dict[str, PorousInfo]

    @classmethod
    def from_dict(cls, data: dict) -> 'GeometryInfo':
        # bounding_box_list: Dict[str, BoundaryBox]
        bounding_box_list = {
            part: bbox for part, bbox in data["bounding_box_list"].items()
        }
        wheel_info = {
            k: WheelInfo(
                solid_names=v["solid_names"],
                axis=v["axis"],
                center=v["center"],
                rim_part_names=v.get("rim_part_names", None),
            )
            for k, v in data["wheel_info"].items()
        }
        porous_info = {
            k: PorousInfo(**v) for k, v in data["porous_info"].items()
        }
        return cls(
            geometry_part_ID=data["geometry_part_ID"],
            car_bounding_box=data["car_bounding_box"],
            car_dimention=data["car_dimention"],
            bounding_box_list=bounding_box_list,
            wheel_info=wheel_info,
            porous_info=porous_info,
        )


###################### 
### Calculator section
######################

class SimulationSectionCalculator:
    """各種計算処理"""
    # 固定パラメータ
    parameter_preset = "default"
    material_name = "Air"
    wall_model = "GLW"
    coupling = "adaptive_two_way"
    heat_capacity_ratio = 1.4
    molecular_weight = 0.0289647

    def __init__(self, setup_option: SetupOption, param_values: SimulationParameterValues, geometry_info: GeometryInfo):
        self.setup_option = setup_option
        self.param = param_values
        self.geom = geometry_info

    def calculate_speed_of_sound(self):
        # Getting temperature in degrees
        if self.setup_option.simulation.temperature_degree:
            temperature = self.param.temperature
        else:
            temperature = self.param.temperature -  273.15

        # Calculating speed of sound
        return math.sqrt(
            self.heat_capacity_ratio * self.param.specific_gas_constant * temperature
        )

    def calculate_coarsest_resolution(self):
        """粗メッシュサイズ計算"""
        coarsest_resolution = self.param.finest_resolution_size * (2 ** self.param.number_of_resolution)
        if coarsest_resolution > 1:
            raise ValueError(f"Your coarsest resolution {coarsest_resolution:.3f} m is over a meter. Please use unit meter.")
        else:
            return coarsest_resolution

    def calculate_coarsest_timestep(self, cs=None, resolution=None):
        """時間ステップ計算"""
        if cs is None:
            cs = self.calculate_speed_of_sound()
        if resolution is None:
            resolution = self.calculate_coarsest_resolution()
        return self.param.mach_factor * (resolution / cs * math.sqrt(3))
    
    def calculate_coarsest_iteration(self):
        """Calculating coarsest timestep with given simulation physical time (s)"""
        coarsest_timestep = self.calculate_coarsest_timestep()
        
        if self.setup_option.simulation.simulation_time_with_FP:
            print("Simulation time set by Flow Passage")
            car_length = self.geom.car_dimention[0] # Getting length in x direction.
            
            simulation_time = self.param.simulation_time_FP*car_length/self.param.inflow_velocity
            return int(simulation_time/coarsest_timestep)

        else:
            print("Simulation time set by input parameter")
            simulation_time = self.param.simulation_time
            return int(simulation_time/coarsest_timestep)
        
    def get_calculated_values(self) -> Dict:
        '''
        This function execute calculations and returns dictionary'''
        cs = self.calculate_speed_of_sound()
        coarsest_resolution = self.calculate_coarsest_resolution()
        coarsest_timestep = self.calculate_coarsest_timestep(cs, coarsest_resolution)
        coarsest_iteration = self.calculate_coarsest_iteration()
        return {
            "speed_of_sound": cs,
            "coarsest_resolution": coarsest_resolution,
            "coarsest_timestep": coarsest_timestep,
            "coarsest_iteration": coarsest_iteration,
        }
    
class GeometrySectionCalculator:
    def __init__(self, setup_option: SetupOption, param_values: SimulationParameterValues, geometry_info: GeometryInfo):
        self.setup_option = setup_option
        self.param_values = param_values
        self.geometry_info = geometry_info
    
    @staticmethod
    def get_stl_files(stl_dir_path) -> List[Path]:
        """stl_dir_path配下のファイル一覧を返す"""
        stl_dir_path = Path(stl_dir_path)
        stl_files = [f for f in stl_dir_path.iterdir() if f.is_file()]
        return stl_files
    
    @staticmethod
    def get_target_part_list(target_names: List[str], target_parts: List[str]) -> List[str]:
        """target_parts から target_names に合致するパート名だけ抽出"""
        part_list = []
        for part in target_parts:
            if process_stl.match_name(part, target_names, mode="contains"):
                part_list.append(part)
        return part_list
    
    def calculate_bounding_box(self, target_bounding_box, car_bounding_box=None, car_dimention=None):
        
        if self.setup_option.boundary_condition.ground.ground_zmin_auto:
            if self.param_values.tyre_merge_distance is None:
                raise TypeError("Tyre merge distance is required for ground z-min auto calculation")
            else:
                zmin = self.geometry_info.car_bounding_box[4]
        else:
            if self.param_values.ground_height is None:
                raise TypeError("Ground height is required for manual definition of ground z-min value.")
            else:
                zmin = self.param_values.ground_height
        
        if self.setup_option.meshing.domain_bounding_box_relative:
            if car_bounding_box is None or car_dimention is None:  # ← 論理バグ修正
                raise TypeError("Relative bounding box option requires car_bounding_box and car_dimention input.")
            else:
                domain_bounding_box = []
                for indx in range(len(car_bounding_box)):
                    if indx == 0 or indx == 1:
                        domain_bounding_box.append(car_dimention[0] * car_dimention[indx] + car_bounding_box[indx])
                    elif indx == 2 or indx == 3:
                        domain_bounding_box.append(car_dimention[1] * car_dimention[indx] + car_bounding_box[indx])
                    elif indx == 4:
                        domain_bounding_box.append(zmin)
                    else:
                        domain_bounding_box.append(car_dimention[2] * car_dimention[indx] + car_bounding_box[indx])
                return domain_bounding_box  # ← return 追加
        else:
            return target_bounding_box  # ← 相対指定でない場合はそのまま返す
                    



    

    

def load_json_file(file_path):
    """JSONファイル読み込み"""
    try:
        with open(file_path, "r") as f:
            return json.load(f)
    except Exception as e:
        raise RuntimeError(f"Error loading {file_path}: {e}")


if __name__ == "__main__":
    # Base dir needs to be moved to run directory in future.
    BASE_DIR = Path(__file__).resolve().parent.parent
    output_dir = BASE_DIR / "ufx_case_setup" / "output_data"


    # ファイル読み込み
    geometry_info_input = load_json_file(output_dir / "geometry_info.json")
    #print(f"[INFO] Geometry Info Loaded: {geometry_info_input}")
    external_aero_template = load_json_file("external_aero_template.json")
    #print(f"[INFO] Setting Template Loaded: {external_aero_template}")

    # option and parameter parser with class
    setup_option = SetupOption.from_dict(external_aero_template["setup_option"])
    param_values = SimulationParameterValues.from_dict(external_aero_template["simulation_parameter"])
    geometry_info = GeometryInfo.from_dict(geometry_info_input)
    # option and parameter from json files loaded.
    stl_dir_path = external_aero_template["data_path"]["stl_dir"]
    target_names = external_aero_template["target_names"]


    ##### Calculation section #####
    # Simulation Section
    simulation_section_calculator = SimulationSectionCalculator(setup_option,param_values,geometry_info)
    simulation_section = simulation_section_calculator.get_calculated_values()

    # Geometrty Section
    geometry_section_calculator = GeometrySectionCalculator(setup_option,param_values,geometry_info)
    source_file = geometry_section_calculator.get_stl_files(stl_dir_path) #Source file is uFX teminology for stl files
    baffle_parts = geometry_section_calculator.get_target_part_list(target_names,geometry_info["geometry_part_ID"])
    




    # 結果出力
    output_file = output_dir / "calculated_values.json"
    with open(output_file,"w",encoding="utf-8") as f:
        json.dump(simulation_section,f,indent=2,ensure_ascii=False)
        json.dump(source_file,f,indent=2,ensure_ascii=False)

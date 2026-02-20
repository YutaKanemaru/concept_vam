### stl viewer script
### Version: 1.0
### Author: Yuta Kanemaru
### Date: 20250607
### Copy right: Utah Ka Engineering

import pyvista as pv
import os
import glob
from pathlib import Path

def read_and_merge_mesh_from_folder(folder_path):
    folder = Path(folder_path)
    mesh_files = list(folder.glob("*.stl")) + list(folder.glob("*.obj"))

    if not mesh_files:
        raise FileNotFoundError(f"No STL or OBJ files found in folder: {folder}")

    combined_mesh = None
    for path in mesh_files:
        try:
            mesh = pv.read(path)
            if combined_mesh is None:
                combined_mesh = mesh
            else:
                combined_mesh = combined_mesh.merge(mesh)
        except Exception as e:
            print(f"[Warning] Skipping {path.name}: {e}")

    return combined_mesh

# 使い方例
folder = "output_data/obj"
#folder = "output_data/stl/checks"

combined_mesh = read_and_merge_mesh_from_folder(folder)

plotter = pv.Plotter()
plotter.add_mesh(combined_mesh, color='lightblue')
plotter.add_orientation_widget(pv.AxesActor())
plotter.show()

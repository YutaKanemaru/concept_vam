

        wheel_info = {"FR-LH": [], "FR-RH": [], "RR-LH": [], "RR-RH": []}

        # COGの計算
        try:
            cog = self.calculate_cog_areaweighted()
        except ValueError as e:
            print(e)
            return wheel_info

        for stl_file in self.stl_files:
            solids = self.extract_solids_and_vertices()
            print(f"Calculating axis and centroid of rotation for: {target_names} in {stl_file}")
            for solid_name, vertices in solids:
                for target_name in target_names:
                    #Only do calculation for target names
                    if target_name in solid_name:
                        found_solid = True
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
                        
                        if group not in wheel_info:
                            wheel_info[group] = []

                        wheel_info[group].append({
                            "solid_name": solid_name,
                            "vertices": vertices,
                        })
                    else:
                        if DEBUG_MODE:
                            print(f'Solid name {solid_name} is not in Target name {target_name}')
                            
                        
                    

        if DEBUG_MODE:
            for group in wheel_info:
                print(f"Solids included in {group} is:")
                for item in wheel_info[group]:
                    print(f'   {item["solid_name"]}')
            
            print(f'wheel info is: {wheel_info}')
    
        wheels_centroid_axis = {}
        for group, solids in wheel_info.items():
            print(f"Group: {group}, solids count: {len(solids)}")
            if solids:
                if DEBUG_MODE:
                   for solid in solids:
                        print(f"  Solid: {solid['solid_name']}, vertices shape: {solid['vertices'].shape}")
                all_centroids = []
                all_areas = []
                for solid in solids:
                    vectors = solid['vectors']  # ここは stl_mesh.vectors に相当。もし 'vectors' がないなら mesh.Mesh.from_file で取得してください
                    p1 = vectors[:, 0, :]
                    p2 = vectors[:, 1, :]
                    p3 = vectors[:, 2, :]
                    cross_prod = np.cross(p2 - p1, p3 - p1)
                    areas = np.linalg.norm(cross_prod, axis=1) * 0.5
                    centroids = (p1 + p2 + p3) / 3
                    all_centroids.append(centroids)
                    all_areas.append(areas)

                all_centroids = np.vstack(all_centroids)
                all_areas = np.concatenate(all_areas)

                avg_centroid = np.average(all_centroids, weights=all_areas, axis=0)
                all_vertices = np.vstack([solid["vertices"] for solid in solids])
                all_vertices_centered = all_vertices - avg_centroid

                # Calculating rotation axis
                pca = PCA(n_components=3)
                pca.fit(all_vertices_centered)
                avg_rotation_axis = pca.components_[2]
                avg_rotation_axis_normalized = avg_rotation_axis / np.linalg.norm(avg_rotation_axis)
                if avg_rotation_axis_normalized[1] > 0:
                    avg_rotation_axis_normalized = -avg_rotation_axis_normalized

                wheels_centroid_axis[group] = {
                    "average_centroid": avg_centroid.tolist(),
                    "average_rotation_axis": avg_rotation_axis_normalized.tolist(),
                }
            else:
                wheels_centroid_axis[group] = {
                    "average_centroid": None,
                    "average_rotation_axis": None,
                }

        return wheels_centroid_axis
import os
import sys
import json
import numpy as np
import open3d as o3d
import logging
import shutil

logging.basicConfig(level=logging.INFO, format='[%(asctime)s - REFINERY] %(levelname)s: %(message)s')

def load_config():
    config_path = os.path.join("configs", "alpha_config.json")
    if not os.path.exists(config_path):
        logging.error(f"Configuration file missing at {config_path}")
        sys.exit(1)
    with open(config_path, 'r') as f:
        return json.load(f)

def classify_vault_assets(vault_path):
    """
    Intelligently sorts incoming raw files. In Beta, this will look for 
    specific metadata tags or file extensions (.laz, .las, .tif).
    For Alpha, it uses basic naming conventions.
    """
    files = [f for f in os.listdir(vault_path) if f.endswith(('.pcd', '.ply', '.las', '.laz'))]
    baseline_lidar = None
    ir_sweeps = []

    for f in files:
        if "baseline" in f.lower() or "lidar" in f.lower() or "usgs" in f.lower():
            baseline_lidar = os.path.join(vault_path, f)
        elif "thermal" in f.lower() or "sweep" in f.lower() or "ir" in f.lower():
            ir_sweeps.append(os.path.join(vault_path, f))
        else:
            # Fallback: if unclassified, just dump into IR sweeps for attempted alignment
            ir_sweeps.append(os.path.join(vault_path, f))

    # If no explicit baseline is named, assume the largest file is the LiDAR baseline
    if not baseline_lidar and ir_sweeps:
        ir_sweeps.sort(key=os.path.getsize, reverse=True)
        baseline_lidar = ir_sweeps.pop(0)
        logging.info("No explicit LiDAR baseline detected. Using largest file as spatial anchor.")

    return baseline_lidar, ir_sweeps

def preprocess_point_cloud(pcd, voxel_size):
    logging.info(f"Downsampling point cloud with voxel size {voxel_size}...")
    pcd_down = pcd.voxel_down_sample(voxel_size)
    logging.info("Estimating normals...")
    pcd_down.estimate_normals(o3d.geometry.KDTreeSearchParamHybrid(radius=voxel_size * 2, max_nn=30))
    return pcd_down

def execute_icp_registration(source_cloud, target_cloud, voxel_size=0.5):
    """Aligns an IR sweep (source) to the LiDAR matrix (target)."""
    source_down = preprocess_point_cloud(source_cloud, voxel_size)
    target_down = preprocess_point_cloud(target_cloud, voxel_size)

    trans_init = np.identity(4)
    distance_threshold = voxel_size * 1.5
    
    logging.info("Executing Point-to-Plane ICP algorithm...")
    reg_p2l = o3d.pipelines.registration.registration_icp(
        source_down, target_down, distance_threshold, trans_init,
        o3d.pipelines.registration.TransformationEstimationPointToPlane(),
        o3d.pipelines.registration.ICPConvergenceCriteria(max_iteration=2000)
    )
    
    logging.info(f"ICP Fitness: {reg_p2l.fitness:.4f} | RMSE: {reg_p2l.inlier_rmse:.4f}")
    source_cloud.transform(reg_p2l.transformation)
    return source_cloud

def generate_master_raster(merged_pcd, output_path):
    """
    [BETA PLACEHOLDER] 
    Converts the dense 3D point cloud matrix into a 2D 1-meter GeoTIFF Raster.
    Requires `rasterio` and `scipy.interpolate` in the future.
    """
    logging.info("[BETA FEATURE] Rasterizing final GeoTIFF DEM...")
    # TODO: Extract X, Y, Z from merged_pcd
    # TODO: Apply scipy griddata interpolation
    # TODO: Write to GeoTIFF using rasterio
    logging.info(f"Rasterization skipped in Alpha. Ready for Beta implementation.")
    pass

def run_refinery():
    config = load_config()
    vault_temp = config.get("vault_temp_path", "vault_temp_zarr")
    green_drive = config.get("green_drive_path", "Green_Drive_Master")
    site_id = config.get("site_id", "ALPHA_SITE")

    print("\n" + "="*65)
    print(f"   KABEIROI BETA REFINERY - STAGE 2: MULTI-LAYER STACKING")
    print(f"   LIDAR / IR ICP REGISTRATION ENGINE | SITE: {site_id}")
    print("="*65)

    baseline_path, ir_sweep_paths = classify_vault_assets(vault_temp)

    if not baseline_path:
        logging.warning("No valid 3D point clouds found in the Vault. Halting Stage 2.")
        return

    logging.info(f"Loading Base LiDAR Matrix: {os.path.basename(baseline_path)}")
    try:
        master_cloud = o3d.io.read_point_cloud(baseline_path)
    except Exception as e:
        logging.error(f"Failed to read LiDAR baseline: {e}")
        return

    # Iteratively align and merge all IR Drone Sweeps
    for sweep_path in ir_sweep_paths:
        logging.info(f"Processing IR Sweep: {os.path.basename(sweep_path)}")
        sweep_cloud = o3d.io.read_point_cloud(sweep_path)
        
        aligned_sweep = execute_icp_registration(sweep_cloud, master_cloud)
        
        logging.info("Merging aligned IR sweep into Master Cloud...")
        master_cloud += aligned_sweep  # Open3D allows direct matrix concatenation

    # Clean the final merged dense cloud
    logging.info("Executing Statistical Outlier Removal on Final Stack...")
    master_cloud, ind = master_cloud.remove_statistical_outlier(nb_neighbors=20, std_ratio=2.0)

    # 1. Export Master Point Cloud
    master_pcd_name = f"MASTER_{site_id}_LIDAR_IR_STACK.pcd"
    master_pcd_path = os.path.join(green_drive, master_pcd_name)
    o3d.io.write_point_cloud(master_pcd_path, master_cloud)
    print(f"[+] SUCCESS: High-Density 3D Stack written to: {master_pcd_name}")

    # 2. Trigger Beta Raster Export (Placeholder)
    master_tif_path = os.path.join(green_drive, f"MASTER_{site_id}_DEM.tif")
    generate_master_raster(master_cloud, master_tif_path)
    
    print("="*65 + "\n")

if __name__ == "__main__":
    run_refinery()
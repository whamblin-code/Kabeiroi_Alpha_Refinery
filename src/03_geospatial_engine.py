import os
import sys
import json
import numpy as np
import logging
from skyfield.api import load, wgs84

# Conditional import for GeoTIFF processing
try:
    import rasterio
    RASTER_ENABLED = True
except ImportError:
    RASTER_ENABLED = False

logging.basicConfig(level=logging.INFO, format='[%(asctime)s - GEOSPATIAL] %(levelname)s: %(message)s')

def load_config():
    config_path = os.path.join("configs", "alpha_config.json")
    if not os.path.exists(config_path):
        logging.error(f"Configuration file missing at {config_path}")
        sys.exit(1)
    with open(config_path, 'r') as f:
        return json.load(f)

# =========================================================================
#  MODULE 1: THE HYBRID HORIZON RAYCASTER
# =========================================================================
class HybridHorizonRaycaster:
    def __init__(self, dem_path):
        self.dem_path = dem_path

    def cast_15km_horizon(self, obs_x, obs_y, obs_elevation_m, max_dist_m=15000, az_steps=3600):
        """
        Casts rays out to 15km across a 2D GeoTIFF DEM to calculate the true physical horizon.
        Uses 3600 steps for extreme precision (0.1 degree increments).
        """
        logging.info(f"Initiating 15km Hybrid Raycast on DEM: {os.path.basename(self.dem_path)}")
        horizon_profile = []
        
        with rasterio.open(self.dem_path) as dem:
            transform = dem.transform
            dem_data = dem.read(1)
            
            # Create azimuth array from 0.0 to 359.9
            azimuths = np.linspace(0, 360, az_steps, endpoint=False)
            
            # Step size in meters for the ray (e.g., sample elevation every 10 meters)
            step_size = 10 
            distances = np.arange(10, max_dist_m, step_size)
            
            for az in azimuths:
                az_rad = np.radians(az)
                
                # Calculate X/Y coordinates for the entire ray line simultaneously
                ray_x = obs_x + (distances * np.sin(az_rad))
                ray_y = obs_y + (distances * np.cos(az_rad))
                
                # Convert real-world coordinates to DEM pixel rows/cols
                cols, rows = ~transform * (ray_x, ray_y)
                cols, rows = cols.astype(int), rows.astype(int)
                
                # Filter out points that fall off the edge of the loaded DEM
                valid_mask = (rows >= 0) & (rows < dem.height) & (cols >= 0) & (cols < dem.width)
                if not np.any(valid_mask):
                    horizon_profile.append({"azimuth": round(az, 2), "altitude": 0.0})
                    continue
                    
                valid_rows, valid_cols = rows[valid_mask], cols[valid_mask]
                valid_dists = distances[valid_mask]
                
                # Extract elevation values along the ray
                elevations = dem_data[valid_rows, valid_cols]
                
                # Calculate altitude angle: arctan((target_elev - observer_elev) / distance)
                # Correcting for Earth curvature and standard refraction: drop = dist^2 / (2 * R_earth) * 0.86
                earth_radius = 6371000
                curvature_correction = (valid_dists ** 2) / (2 * earth_radius) * 0.86
                adjusted_elevations = elevations - curvature_correction
                
                altitudes_rad = np.arctan2((adjusted_elevations - obs_elevation_m), valid_dists)
                max_alt_deg = np.degrees(np.max(altitudes_rad))
                
                # Floor the horizon at 0 degrees (true flat)
                max_alt_deg = max(0.0, max_alt_deg)
                horizon_profile.append({"azimuth": round(az, 2), "altitude": round(max_alt_deg, 3)})
                
        return horizon_profile

# =========================================================================
#  MODULE 2: THE MISSISSIPPIAN ASTROPHYSICS ENGINE
# =========================================================================
class MississippianAstroEngine:
    def __init__(self, site_lat, site_lon, elevation_m, target_year):
        logging.info(f"Initializing Astro Engine for Epoch: {target_year} CE")
        try:
            self.eph = load('de422.bsp')
        except OSError:
            logging.info("de422.bsp not found locally. Initiating once-off secure download...")
            self.eph = load('de422.bsp')
            
        self.earth = self.eph['earth']
        self.ts = load.timescale()
        self.target_year = target_year
        
    def calculate_obliquity(self):
        delta_years = 2000 - self.target_year
        return 23.439291 - (delta_years * 0.000130)

    def compile_target_matrix(self):
        eps = self.calculate_obliquity()
        inclination = 5.145
        
        targets = {
            "metadata": {"epoch_ce": self.target_year, "calculated_obliquity": eps},
            "solar_targets": {
                "summer_solstice": eps,
                "winter_solstice": -eps,
                "equinox": 0.0,
                "cumberland_cross_quarter_105": -11.5 
            },
            "lunar_targets": {
                "major_northern": eps + inclination,
                "major_southern": -(eps + inclination),
                "minor_northern": eps - inclination,
                "minor_southern": -(eps - inclination)
            },
            "mississippian_constellations": {
                "the_hand_portal_rigel": -8.20,
                "the_chief_antares": -26.43,
                "the_eye_sirius": -16.72
            }
        }
        return targets

# =========================================================================
#  MAIN EXECUTION
# =========================================================================
def run_geospatial_engine():
    config = load_config()
    vault_temp = config.get("vault_temp_path", "vault_temp_zarr")
    site_id = config.get("site_id", "40SU14")

    print("\n" + "="*65)
    print(f"   KABEIROI BETA REFINERY - STAGE 3: EXPERT GEOSPATIAL ENGINE")
    print(f"   HYBRID HORIZON RAYCASTER & ASTROPHYSICS | SITE: {site_id}")
    print("="*65)

    # 1. RUN ASTROPHYSICS ENGINE
    site_lat, site_lon, site_elevation = 36.3911, -86.3150, 165.0 
    target_epoch = 1250 

    astro = MississippianAstroEngine(site_lat, site_lon, site_elevation, target_epoch)
    master_targets = astro.compile_target_matrix()

    # 2. RUN HORIZON RAYCASTER (If DEM exists in vault)
    vault_files = os.listdir(vault_temp)
    dem_files = [f for f in vault_files if f.endswith('.tif') or f.endswith('.tiff')]
    
    horizon_matrix = []
    if dem_files and RASTER_ENABLED:
        dem_path = os.path.join(vault_temp, dem_files[0])
        raycaster = HybridHorizonRaycaster(dem_path)
        # Using UTM coordinates for the raycast origin (approx Castalian Springs center)
        utm_x, utm_y = 561400.0, 4027500.0 
        horizon_matrix = raycaster.cast_15km_horizon(utm_x, utm_y, site_elevation)
        logging.info("Hybrid Raycast Complete. Horizon masking matrix compiled.")
    else:
        logging.warning("No GeoTIFF DEM found in vault or rasterio not installed. Assuming 0.0 degree flat horizon.")

    # 3. COMPILE AND LOCK DATA PACKAGE
    geospatial_package = {
        "celestial_vectors": master_targets,
        "true_horizon_profile": horizon_matrix
    }

    output_filename = f"geospatial_matrix_{site_id}.json"
    output_path = os.path.join(vault_temp, output_filename)
    
    with open(output_path, 'w') as f:
        json.dump(geospatial_package, f, indent=4)
        
    print(f"[+] SUCCESS: Epoch {target_epoch} CE target configurations locked.")
    if horizon_matrix:
        print(f"[+] 15km True Horizon Topography successfully modeled.")
    print(f"[+] Spatial data package destination: {output_path}")
    print("="*65 + "\n")

if __name__ == "__main__":
    run_geospatial_engine()
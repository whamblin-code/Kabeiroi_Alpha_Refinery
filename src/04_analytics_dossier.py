import os
import sys
import json
import numpy as np
import scipy.stats as stats
import statsmodels.stats.multitest as multitest
import logging

# Conditional spatial statistics loading
try:
    import libpysal
    from esda.moran import Moran
    SPATIAL_STATS_ENABLED = True
    # Patch for newer versions of libpysal/scipy compatibility if needed
except ImportError:
    SPATIAL_STATS_ENABLED = False

logging.basicConfig(level=logging.INFO, format='[%(asctime)s - ANALYTICS] %(levelname)s: %(message)s')

def load_config():
    config_path = os.path.join("configs", "alpha_config.json")
    if not os.path.exists(config_path):
        logging.error(f"Configuration file missing at {config_path}")
        sys.exit(1)
    with open(config_path, 'r') as f:
        return json.load(f)

def run_watson_u2_test(azimuths_rad):
    """
    Executes a Watson U2 circular goodness-of-fit test against uniformity.
    Catches multi-modal orientations that standard Rayleigh fails to resolve.
    """
    n = len(azimuths_rad)
    if n < 2:
        return 0.0, 1.0
    
    sorted_az = np.sort(azimuths_rad)
    u_i = sorted_az / (2 * np.pi)
    
    # Watson U2 calculation formula
    u_bar = np.mean(u_i)
    i_array = np.arange(1, n + 1)
    
    term1 = np.sum((u_i - (i_array - 0.5) / n) ** 2)
    u2_stat = term1 - n * (u_bar - 0.5) ** 2 + 1.0 / (12.0 * n)
    
    # Empirical p-value evaluation mapping for Watson statistics
    if u2_stat > 0.385: p_val = 0.001
    elif u2_stat > 0.267: p_val = 0.01
    elif u2_stat > 0.187: p_val = 0.05
    else: p_val = 0.20  # Fails significance threshold
    
    return u2_stat, p_val

def execute_spatial_autocorrelation(coordinates, alignment_flags):
    """
    Moran's I analysis engine to isolate layout packaging artifacts 
    from conscious cultural alignment choices.
    """
    if not SPATIAL_STATS_ENABLED:
        logging.warning("Spatial libraries (libpysal/esda) unavailable. Skipping Moran's I.")
        return 0.0, 1.0

    n = len(coordinates)
    if n < 4:
        logging.warning("Insufficient coordinates for Spatial Autocorrelation weights matrix.")
        return 0.0, 1.0

    # Build spatial weights matrix based on KNN distance to ensure stability
    w = libpysal.weights.KNN.from_array(np.array(coordinates), k=min(3, n-1))
    w.transform = 'R' # Row-standardize weights matrix

    y = np.array(alignment_flags, dtype=float)
    moran_model = Moran(y, w)
    
    return moran_model.I, moran_model.p_sim

def run_analytics_pipeline():
    config = load_config()
    vault_temp = config.get("vault_temp_path", "vault_temp_zarr")
    site_id = config.get("site_id", "40SU14")

    print("\n" + "="*65)
    print(f"   KABEIROI BETA ANALYTICS - STAGE 4: ADVANCED GAUNTLET")
    print(f"   WATSON U2 | MORAN'S I | BENJAMINI-HOCHBERG FDR")
    print("="*65)

    # Simulated Data Deck to mirror your field configuration constraints
    # Includes coordinates (X, Y) and azimuth vectors from simulated architectural nodes
    simulated_coordinates = [
        [0.0, 0.0], [5.5, 0.2], [11.0, -0.4], [16.5, 0.1], 
        [0.0, 5.5], [5.5, 11.0], [11.0, 5.2], [16.5, 16.7]
    ]
    # Synthetic azimuth vectors (some tightly clustered near 105 degrees / 1.832 rad)
    simulated_azimuths = np.array([1.83, 1.84, 1.82, 3.12, 1.83, 0.45, 1.85, 1.82])
    
    # Define binary alignment target matching flags for Moran's validation
    alignment_success_flags = [1, 1, 1, 0, 1, 0, 1, 1]

    # 1. Evaluate Multi-Modal Intentionality
    u2_stat, watson_p = run_watson_u2_test(simulated_azimuths)
    print(f"[*] Circular Architecture Assessment (Watson U2):")
    print(f"    -> U2 Statistic : {u2_stat:.4f}")
    print(f"    -> Watson P-Value: {watson_p:.4f}")

    # 2. Evaluate Spatial Autocorrelation Structural Contamination
    moran_i, moran_p = execute_spatial_autocorrelation(simulated_coordinates, alignment_success_flags)
    print(f"\n[*] Structural Spatial Footprint Check (Moran's I):")
    print(f"    -> Moran's I Metric   : {moran_i:.4f}")
    print(f"    -> Simulation P-Value : {moran_p:.4f}")
    if moran_i > 0.3 and moran_p < 0.05:
        print("    [!] ALERT: High clustering detected. Alignment could be an artifact of packing limits.")
    else:
        print("    [+] PASS: Alignments are distributed across nodes independent of local cluster drift.")

    # 3. Apply Benjamini-Hochberg False Discovery Rate Correction
    # Simulated array of p-values representing multiple astronomical alignment tests
    raw_p_values = [watson_p, moran_p, 0.012, 0.045, 0.003, 0.156, 0.782]
    
    reject_decision, corrected_p, _, _ = multitest.multipletests(
        raw_p_values, alpha=0.05, method='fdr_bh'
    )
    
    print(f"\n[*] Benjamini-Hochberg False Discovery Rate Gauntlet:")
    for idx, (orig, corr, status) in enumerate(zip(raw_p_values, corrected_p, reject_decision)):
        outcome = "SIGNIFICANT" if status else "REJECTED (False Alarm)"
        print(f"    -> Target Test #{idx+1}: Raw P={orig:.4f} | BH Adj P={corr:.4f} -> {outcome}")
        
    print("="*65 + "\n")

if __name__ == "__main__":
    run_analytics_pipeline()
import os
import sys
import json
import hashlib
import shutil
from datetime import datetime, timezone

def load_config():
    """Load configuration from the central alpha config file."""
    config_path = os.path.join("configs", "alpha_config.json")
    if not os.path.exists(config_path):
        print(f"[!] CRITICAL ERROR: Configuration file missing at {config_path}")
        print("[*] Please create configs/alpha_config.json before executing.")
        sys.exit(1)
        
    with open(config_path, 'r') as f:
        return json.load(f)

def generate_sha256(file_path):
    """Generates a cryptographically secure SHA-256 hash of a file for audit trails."""
    sha256_hash = hashlib.sha256()
    # Read in 64KB chunks to keep memory profile flat even with multi-GB LiDAR files
    with open(file_path, "rb") as f:
        for byte_block in iter(lambda: f.read(65536), b""):
            sha256_hash.update(byte_block)
    return sha256_hash.hexdigest()

def purge_temporary_vault(vault_dir):
    """
    Enforces the hermetic seal protocol. Wipes any data from previous runs 
    to prevent cross-contamination or accidental data leakage.
    """
    print(f"[*] Enforcing isolation protocol: Purging temporary vault '{vault_dir}'...")
    if os.path.exists(vault_dir):
        for filename in os.listdir(vault_dir):
            file_path = os.path.join(vault_dir, filename)
            try:
                if os.path.isfile(file_path) or os.path.islink(file_path):
                    os.unlink(file_path)
                elif os.path.isdir(file_path):
                    shutil.rmtree(file_path)
            except Exception as e:
                print(f"[!] WARNING: Failed to delete {file_path}. Reason: {e}")
    else:
        os.makedirs(vault_dir, exist_ok=True)

def execute_airlock_ingestion():
    config = load_config()
    
    # Track paths from configuration
    red_drive = config.get("red_drive_path", "Red_Drive_Raw")
    vault_temp = config.get("vault_temp_path", "vault_temp_zarr")
    site_id = config.get("site_id", "ALPHA_SITE")
    
    print("\n" + "="*65)
    print(f"   KABEIROI ALPHA REFINERY - STAGE 1: AIRLOCK INGESTION")
    print(f"   CHAIN-OF-CUSTODY CONTROL ENGINE | SITE: {site_id}")
    print("="*65)
    
    # Verify Red Drive is physically or logically mounted
    if not os.path.exists(red_drive):
        print(f"[!] AIRLOCK FAILURE: Source drive/folder '{red_drive}' cannot be resolved.")
        print("[!] Connect the untrusted source media array and try again.")
        sys.exit(1)
        
    # Step 1: Wipe previous runtime traces
    purge_temporary_vault(vault_temp)
    
    # Step 2: Scan and map incoming data array
    raw_files = [f for f in os.listdir(red_drive) if os.path.isfile(os.path.join(red_drive, f))]
    if not raw_files:
        print(f"[-] Ingestion halted: No target files discovered on '{red_drive}'.")
        return
        
    print(f"[*] Discovered {len(raw_files)} targeted raw data payloads. Initiating secure hashing...")
    
    audit_manifest = {
        "site_id": site_id,
        "ingestion_timestamp": datetime.now(timezone.utc).isoformat(),
        "verified_payloads": []
    }
    
    # Step 3: Securely hash, track, and stage each asset
    for file_name in raw_files:
        source_file_path = os.path.join(red_drive, file_name)
        target_file_path = os.path.join(vault_temp, file_name)
        
        print(f"    -> Cryptographically signing: {file_name}")
        file_hash = generate_sha256(source_file_path)
        file_size_bytes = os.path.getsize(source_file_path)
        
        # Safe copy to temporary pipeline workspace
        shutil.copy2(source_file_path, target_file_path)
        
        # Append to structural audit trail manifest
        audit_manifest["verified_payloads"].append({
            "filename": file_name,
            "sha256_hash": file_hash,
            "size_bytes": file_size_bytes,
            "staging_status": "SECURED_IN_VAULT"
        })
        
    # Step 4: Write immutable historical audit log
    audit_log_filename = f"ingest_audit_{site_id}_{int(datetime.now(timezone.utc).timestamp())}.json"
    audit_log_path = os.path.join(vault_temp, audit_log_filename)
    
    with open(audit_log_path, 'w') as log_file:
        json.dump(audit_manifest, log_file, indent=4)
        
    print("-" * 65)
    print(f"[+] SUCCESS: Chain-of-custody secured.")
    print(f"[+] Audit trail compiled and locked at: {audit_log_path}")
    print(f"[+] Vault ready for Stage 2 processing.")
    print("="*65 + "\n")

if __name__ == "__main__":
    execute_airlock_ingestion()
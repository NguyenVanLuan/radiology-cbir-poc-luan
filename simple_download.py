import urllib.request
import tarfile
from pathlib import Path

# Just download first file as test
link = 'https://nihcc.box.com/shared/static/vfk49d74nhbxq3nqjg0900w5nvkorp5c.gz'

BASE_DIR = Path(r"D:\AI\ChestXray-NIHCC")
DATA_DIR = BASE_DIR / "data" / "images"

# Create directories
BASE_DIR.mkdir(parents=True, exist_ok=True)
DATA_DIR.mkdir(parents=True, exist_ok=True)

print(f"Downloading to: {BASE_DIR}")
print(f"Extracting to: {DATA_DIR}")

# Download
gz_path = BASE_DIR / "images_01.tar.gz"
print("Downloading images_01.tar.gz...")

try:
    urllib.request.urlretrieve(link, str(gz_path))
    print("✓ Download completed")
    
    # Extract
    print("Extracting...")
    with tarfile.open(str(gz_path), 'r:gz') as tar:
        tar.extractall(path=str(DATA_DIR))
    
    print("✓ Extraction completed")
    
    # Count files
    if DATA_DIR.exists():
        png_files = list(DATA_DIR.rglob("*.png"))
        print(f"Found {len(png_files)} PNG files")
        
        # Clean up
        gz_path.unlink()
        print("✓ Cleanup completed")
        
    else:
        print("✗ Extraction failed")
        
except Exception as e:
    print(f"✗ Error: {e}")

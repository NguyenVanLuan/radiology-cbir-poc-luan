import urllib.request
import tarfile
import os
from pathlib import Path

# URLs for files 7-12 (index 6-11)
links = [
    'https://nihcc.box.com/shared/static/jn1b4mw4n6lnh74ovmcjb8y48h8xj07n.gz',  # file 7
    'https://nihcc.box.com/shared/static/tvpxmn7qyrgl0w8wfh9kqfjskv6nmm1j.gz',  # file 8
    'https://nihcc.box.com/shared/static/upyy3ml7qdumlgk2rfcvlb9k6gvqq2pj.gz',  # file 9
    'https://nihcc.box.com/shared/static/l6nilvfa9cg3s28tqv1qc1olm3gnz54p.gz',  # file 10
    'https://nihcc.box.com/shared/static/hhq8fkdgvcari67vfhs7ppg2w6ni4jze.gz',  # file 11
    'https://nihcc.box.com/shared/static/ioqwiy20ihqwyr8pf4c24eazhh281pbu.gz'   # file 12
]

# Target directories
BASE_DIR = Path(r"D:\AI\ChestXray-NIHCC")
DATA_DIR = BASE_DIR / "data" / "images"
CSV_DIR = BASE_DIR / "data"

def download_remaining_files():
    """Download and extract remaining NIH chest X-ray images (files 7-12)"""
    
    # Create directories if they don't exist
    print("Creating directories...")
    BASE_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    CSV_DIR.mkdir(parents=True, exist_ok=True)
    
    print(f"Base directory: {BASE_DIR}")
    print(f"Images will be extracted to: {DATA_DIR}")
    
    total_files = 0
    successful_downloads = 0
    
    for idx, link in enumerate(links):
        file_num = idx + 7  # Files 7-12
        # Download file
        gz_filename = f'images_{file_num:02d}.tar.gz'
        gz_path = BASE_DIR / gz_filename
        
        print(f'\n[{file_num:2d}/12] Downloading {gz_filename}...')
        
        try:
            # Download with progress indication
            urllib.request.urlretrieve(link, str(gz_path))
            
            # Check file size
            if gz_path.exists():
                size_mb = gz_path.stat().st_size / 1024 / 1024
                print(f'✓ Downloaded {gz_filename} ({size_mb:.1f} MB)')
            else:
                print(f'✗ Failed to download {gz_filename}')
                continue
            
            # Extract .tar.gz file
            print(f'Extracting {gz_filename}...')
            with tarfile.open(str(gz_path), 'r:gz') as tar:
                members = tar.getmembers()
                for member in members:
                    if member.isfile() and member.name.endswith('.png'):
                        tar.extract(member, path=str(DATA_DIR))
                        total_files += 1
                
            print(f'✓ Extracted {gz_filename}')
            
            # Remove the .tar.gz file to save space
            gz_path.unlink()
            print(f'✓ Removed {gz_filename}')
            successful_downloads += 1
            
        except Exception as e:
            print(f'✗ Error processing {gz_filename}: {e}')
            # Clean up partial download
            if gz_path.exists():
                gz_path.unlink()
            continue
    
    print(f"\n{'='*50}")
    print(f"Download Summary:")
    print(f"Successful downloads: {successful_downloads}/6")
    print(f"Total PNG files extracted: {total_files}")
    print(f"Images directory: {DATA_DIR}")
    print(f"{'='*50}")
    
    # Verify extraction
    if DATA_DIR.exists():
        image_files = list(DATA_DIR.rglob("*.png"))
        print(f"Verification: Found {len(image_files)} PNG files")
        
        if len(image_files) > 0:
            print("✓ Download and extraction completed successfully!")
            print(f"Ready to run: python app/ingest_nih.py")
        else:
            print("✗ No PNG files found. Check download/extraction.")
    else:
        print("✗ Images directory not created")

if __name__ == "__main__":
    download_remaining_files()

import os
from datetime import datetime
from sentinelhub import (
    SHConfig,
    SentinelHubRequest,
    DataCollection,
    MimeType,
    CRS,
    BBox,
    bbox_to_dimensions,
)
from PIL import Image

# === CONFIGURATION ===
config = SHConfig()
config.sh_client_id = 'd5f6d463-b6e1-4e61-a8b2-fdc2491c276b'  # Replace with your Sentinel Hub Client ID
config.sh_client_secret = 'iAgvz7Hq5o0zxv0Si0lMDv6pTHB79Uxg'  # Replace with your Sentinel Hub Client Secret

# === GALAMSEY HOTSPOT (WIDER BOX) ===
AOI_NAME = "Adom_Site_Wide"
# Wider Bounding Box (~4km x 4km around your point)
AOI_COORDS = [-2.0675469, 5.1462714, -2.0275469, 5.1862714]  # [min_lon, min_lat, max_lon, max_lat]
bbox = BBox(bbox=AOI_COORDS, crs=CRS.WGS84)
size = bbox_to_dimensions(bbox, resolution=10)  # Sentinel-2 resolution (10m)
print(f"[INFO] Fetching for AOI: {AOI_NAME} at size {size}")

# === TRUE COLOR EVALSCRIPT ===
evalscript_true_color = """
//VERSION=3
function setup() {
    return {
        input: ["B04", "B03", "B02"], // Red, Green, Blue
        output: {
            bands: 3,
            sampleType: "UINT8"
        }
    };
}
function evaluatePixel(sample) {
    return [sample.B04 * 255, sample.B03 * 255, sample.B02 * 255];
}
"""

# === SAR (RADAR) EVALSCRIPT ===
evalscript_sar = """
//VERSION=3
function setup() {
    return {
        input: ["VV"],
        output: {
            bands: 1,
            sampleType: "UINT8"
        }
    };
}
function evaluatePixel(sample) {
    return [sample.VV * 255];
}
"""

def fetch_and_save_image(time_interval, filename, use_sar=False):
    """
    Fetches Sentinel-2 or Sentinel-1 image and saves it.
    """
    data_collection = DataCollection.SENTINEL1_IW if use_sar else DataCollection.SENTINEL2_L1C
    evalscript = evalscript_sar if use_sar else evalscript_true_color
    sensor = "Sentinel-1 SAR" if use_sar else "Sentinel-2"

    print(f"[INFO] Fetching {sensor} image for {filename} ({time_interval})...")
    request = SentinelHubRequest(
        evalscript=evalscript,
        input_data=[SentinelHubRequest.input_data(
            data_collection=data_collection,
            time_interval=time_interval,
            mosaicking_order='leastCC'  # Get least cloudy
        )],
        responses=[SentinelHubRequest.output_response("default", MimeType.PNG)],
        bbox=bbox,
        size=size,
        config=config,
    )

    try:
        image_data = request.get_data()[0]
        os.makedirs('data', exist_ok=True)
        filepath = os.path.join('data', filename)
        Image.fromarray(image_data).save(filepath)
        print(f"[SUCCESS] Saved {sensor} image: {filepath}")
        return filepath
    except Exception as e:
        print(f"[ERROR] {sensor} fetch failed: {e}")
        if not use_sar:
            print("[INFO] Trying Sentinel-1 SAR as fallback...")
            return fetch_and_save_image(time_interval, filename.replace('.png', '_SAR.png'), use_sar=True)
        else:
            return None

def stitch_images(before_path, after_path, output_path):
    """
    Combines two images side-by-side for comparison.
    """
    try:
        img_before = Image.open(before_path)
        img_after = Image.open(after_path)
        combined_width = img_before.width + img_after.width
        combined = Image.new('RGB', (combined_width, img_before.height))
        combined.paste(img_before, (0, 0))
        combined.paste(img_after, (img_before.width, 0))
        combined.save(output_path)
        print(f"[SUCCESS] Comparison image saved: {output_path}")
    except Exception as e:
        print(f"[ERROR] Failed to stitch images: {e}")

# === FETCH IMAGES ===
before_file = fetch_and_save_image(
    time_interval=('2017-01-01', '2017-12-31'),
    filename=f"{AOI_NAME}_BEFORE.png"
)

after_file = fetch_and_save_image(
    time_interval=('2025-06-15', '2025-07-20'),
    filename=f"{AOI_NAME}_AFTER.png"
)

# === CREATE COMPARISON ===
if before_file and after_file:
    comparison_file = os.path.join('data', f"{AOI_NAME}_COMPARISON.png")
    stitch_images(before_file, after_file, comparison_file)
else:
    print("[ERROR] Could not create comparison image due to missing data.")

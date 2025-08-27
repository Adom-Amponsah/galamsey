import os
import numpy as np
from datetime import datetime, timedelta
from sentinelhub import (
    SHConfig,
    SentinelHubRequest,
    DataCollection,
    MimeType,
    CRS,
    BBox,
    bbox_to_dimensions,
)
from PIL import Image, ImageEnhance, ImageDraw, ImageFont
import cv2
from sklearn.cluster import KMeans
import json

# ================== CONFIGURATION ==================
config = SHConfig()
config.sh_client_id = "bbd420f2-bd52-4778-b035-fbae799abb22"
config.sh_client_secret = "YFEYBf5LtpG9T9fwHQ3mt3qH9YLt9ogl"

# ================== ENHANCED HOTSPOT LIST ==================
AOIS = {
    "Tarkwa": {
        "coords": [-1.826, 5.278, -1.766, 5.318],
        "description": "Major gold mining area in Western Region",
        "risk_level": "High"
    },
    "Prestea": {
        "coords": [-2.167, 5.417, -2.097, 5.457],
        "description": "Historic mining town with ongoing activities",
        "risk_level": "High"
    },
    "Dunkwa_On_Offin": {
        "coords": [-1.812, 6.088, -1.752, 6.128],
        "description": "Mining activities along Offin River",
        "risk_level": "Medium"
    },
    "Tontokrom": {
        "coords": [-1.866, 6.010, -1.806, 6.050],
        "description": "Small scale mining operations",
        "risk_level": "Medium"
    },
    "Gbane": {
        "coords": [-0.856, 10.618, -0.796, 10.658],
        "description": "Northern Region mining activities",
        "risk_level": "Medium"
    },
}

# Multiple time periods for trend analysis
TIME_PERIODS = {
    "baseline": ("2017-01-01", "2017-12-31"),
    "mid_term": ("2020-01-01", "2020-12-31"), 
    "recent": ("2023-01-01", "2023-12-31"),
    "current": ("2024-11-01", "2025-02-28")
}

# ================== ENHANCED EVALSCRIPTS ==================
evalscript_enhanced_color = """
//VERSION=3
function setup() {
  return {
    input: ["B04", "B03", "B02", "B08", "B11", "SCL"],
    output: { bands: 4, sampleType: "UINT8" }
  };
}

function evaluatePixel(s) {
  // Cloud masking using Scene Classification Layer
  if (s.SCL == 3 || s.SCL == 8 || s.SCL == 9 || s.SCL == 10) {
    return [0, 0, 0, 0]; // Transparent for clouds/shadows
  }
  
  // Enhanced true color with atmospheric correction
  let r = Math.min(1, Math.max(0, s.B04 * 2.5));
  let g = Math.min(1, Math.max(0, s.B03 * 2.5));
  let b = Math.min(1, Math.max(0, s.B02 * 2.5));
  
  return [r * 255, g * 255, b * 255, 255];
}
"""

evalscript_ndvi = """
//VERSION=3
function setup() {
  return {
    input: ["B04", "B08", "SCL"],
    output: { bands: 3, sampleType: "UINT8" }
  };
}

function evaluatePixel(s) {
  if (s.SCL == 3 || s.SCL == 8 || s.SCL == 9 || s.SCL == 10) {
    return [0, 0, 0];
  }
  
  let ndvi = (s.B08 - s.B04) / (s.B08 + s.B04);
  
  // Color coding for NDVI
  if (ndvi < 0.2) return [139, 69, 19];  // Brown - bare soil/mining
  if (ndvi < 0.4) return [255, 255, 0];  // Yellow - sparse vegetation
  if (ndvi < 0.6) return [154, 205, 50]; // Yellow-green
  return [34, 139, 34];  // Green - healthy vegetation
}
"""

evalscript_water_detection = """
//VERSION=3
function setup() {
  return {
    input: ["B03", "B08", "B11", "SCL"],
    output: { bands: 3, sampleType: "UINT8" }
  };
}

function evaluatePixel(s) {
  if (s.SCL == 3 || s.SCL == 8 || s.SCL == 9 || s.SCL == 10) {
    return [0, 0, 0];
  }
  
  // Modified Normalized Difference Water Index
  let mndwi = (s.B03 - s.B11) / (s.B03 + s.B11);
  
  if (mndwi > 0.3) return [0, 0, 255];    // Blue - water bodies
  if (mndwi > 0.1) return [173, 216, 230]; // Light blue - wet areas
  return [139, 69, 19];  // Brown - land
}
"""

# ================== ENHANCED FUNCTIONS ==================
class GalamseyMonitor:
    def __init__(self, config):
        self.config = config
        self.results = {}
        
    def fetch_enhanced_image(self, aoi_name, bbox, size, time_interval, analysis_type="color"):
        """Fetch enhanced satellite imagery with better quality."""
        
        evalscripts = {
            "color": evalscript_enhanced_color,
            "ndvi": evalscript_ndvi,
            "water": evalscript_water_detection
        }
        
        evalscript = evalscripts.get(analysis_type, evalscript_enhanced_color)
        
        print(f"[INFO] Fetching {analysis_type} analysis for {aoi_name} ({time_interval})...")
        
        request = SentinelHubRequest(
            evalscript=evalscript,
            input_data=[SentinelHubRequest.input_data(
                data_collection=DataCollection.SENTINEL2_L2A,  # Use L2A for atmospheric correction
                time_interval=time_interval,
                mosaicking_order="leastCC",
                maxcc=0.3  # Maximum cloud coverage 30%
            )],
            responses=[SentinelHubRequest.output_response("default", MimeType.PNG)],
            bbox=bbox,
            size=size,
            config=self.config,
        )

        try:
            image_data = request.get_data()[0]
            
            # Enhance image quality
            enhanced_image = self.enhance_image_quality(image_data)
            
            # Save image
            os.makedirs(f"data/{aoi_name}/{analysis_type}", exist_ok=True)
            filename = f"{aoi_name}_{time_interval[0][:4]}_{analysis_type}.png"
            filepath = os.path.join("data", aoi_name, analysis_type, filename)
            
            Image.fromarray(enhanced_image).save(filepath)
            print(f"[SUCCESS] Saved enhanced {analysis_type} image: {filepath}")
            return filepath, enhanced_image
            
        except Exception as e:
            print(f"[ERROR] Fetch failed for {aoi_name}: {e}")
            return None, None

    def enhance_image_quality(self, image_data):
        """Apply image enhancement techniques."""
        # Convert to PIL Image
        img = Image.fromarray(image_data)
        
        # Enhance contrast
        enhancer = ImageEnhance.Contrast(img)
        img = enhancer.enhance(1.2)
        
        # Enhance sharpness
        enhancer = ImageEnhance.Sharpness(img)
        img = enhancer.enhance(1.1)
        
        # Enhance color
        enhancer = ImageEnhance.Color(img)
        img = enhancer.enhance(1.1)
        
        return np.array(img)

    def detect_mining_areas(self, ndvi_image, water_image):
        """Detect potential mining areas using image analysis."""
        # Convert to grayscale for analysis
        ndvi_gray = cv2.cvtColor(ndvi_image, cv2.COLOR_RGB2GRAY)
        
        # Find low NDVI areas (potential bare soil/mining)
        _, mining_mask = cv2.threshold(ndvi_gray, 50, 255, cv2.THRESH_BINARY_INV)
        
        # Find contours of mining areas
        contours, _ = cv2.findContours(mining_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        mining_areas = []
        for contour in contours:
            area = cv2.contourArea(contour)
            if area > 100:  # Filter small noise
                x, y, w, h = cv2.boundingRect(contour)
                mining_areas.append({
                    'bbox': [x, y, w, h],
                    'area_pixels': area,
                    'area_hectares': area * 0.01  # Rough conversion
                })
        
        return mining_areas

    def calculate_change_metrics(self, before_image, after_image):
        """Calculate quantitative change metrics."""
        # Convert to grayscale
        before_gray = cv2.cvtColor(before_image, cv2.COLOR_RGB2GRAY)
        after_gray = cv2.cvtColor(after_image, cv2.COLOR_RGB2GRAY)
        
        # Calculate difference
        diff = cv2.absdiff(before_gray, after_gray)
        
        # Calculate change percentage
        change_pixels = np.sum(diff > 30)  # Threshold for significant change
        total_pixels = diff.shape[0] * diff.shape[1]
        change_percentage = (change_pixels / total_pixels) * 100
        
        return {
            'change_percentage': change_percentage,
            'changed_pixels': change_pixels,
            'total_pixels': total_pixels
        }

    def create_analysis_report(self, aoi_name, aoi_data, results):
        """Generate detailed analysis report."""
        report = {
            'aoi_name': aoi_name,
            'description': aoi_data['description'],
            'risk_level': aoi_data['risk_level'],
            'analysis_date': datetime.now().isoformat(),
            'coordinates': aoi_data['coords'],
            'time_series_analysis': results,
            'recommendations': self.generate_recommendations(results)
        }
        
        # Save report
        os.makedirs(f"reports", exist_ok=True)
        report_path = f"reports/{aoi_name}_analysis_report.json"
        with open(report_path, 'w') as f:
            json.dump(report, f, indent=2)
        
        return report

    def generate_recommendations(self, results):
        """Generate recommendations based on analysis."""
        recommendations = []
        
        # Analyze trends
        if 'change_metrics' in results:
            change_pct = results['change_metrics'].get('change_percentage', 0)
            
            if change_pct > 15:
                recommendations.append("HIGH PRIORITY: Significant environmental changes detected. Immediate field verification recommended.")
            elif change_pct > 8:
                recommendations.append("MEDIUM PRIORITY: Moderate changes observed. Schedule monitoring visit within 30 days.")
            else:
                recommendations.append("LOW PRIORITY: Minimal changes detected. Continue routine monitoring.")
        
        if 'mining_areas' in results and len(results['mining_areas']) > 0:
            recommendations.append(f"Potential mining activity detected in {len(results['mining_areas'])} locations. GPS coordinates provided for field investigation.")
        
        return recommendations

    def process_aoi(self, aoi_name, aoi_data):
        """Process a single Area of Interest."""
        coords = aoi_data['coords']
        bbox = BBox(bbox=coords, crs=CRS.WGS84)
        size = bbox_to_dimensions(bbox, resolution=10)
        
        print(f"\n=== Processing AOI: {aoi_name} ({size}) ===")
        
        results = {}
        
        # Fetch different types of analysis for recent period
        recent_period = TIME_PERIODS['current']
        baseline_period = TIME_PERIODS['baseline']
        
        # Get color images
        recent_color_path, recent_color_img = self.fetch_enhanced_image(
            aoi_name, bbox, size, recent_period, "color"
        )
        baseline_color_path, baseline_color_img = self.fetch_enhanced_image(
            aoi_name, bbox, size, baseline_period, "color"
        )
        
        # Get NDVI analysis
        recent_ndvi_path, recent_ndvi_img = self.fetch_enhanced_image(
            aoi_name, bbox, size, recent_period, "ndvi"
        )
        
        # Get water analysis
        recent_water_path, recent_water_img = self.fetch_enhanced_image(
            aoi_name, bbox, size, recent_period, "water"
        )
        
        if recent_ndvi_img is not None and recent_water_img is not None:
            # Detect mining areas
            mining_areas = self.detect_mining_areas(recent_ndvi_img, recent_water_img)
            results['mining_areas'] = mining_areas
            
        if recent_color_img is not None and baseline_color_img is not None:
            # Calculate change metrics
            change_metrics = self.calculate_change_metrics(baseline_color_img, recent_color_img)
            results['change_metrics'] = change_metrics
            
            # Create comparison image
            self.create_enhanced_comparison(
                baseline_color_path, recent_color_path, 
                f"data/{aoi_name}/{aoi_name}_COMPARISON.png",
                aoi_name, change_metrics
            )
        
        # Generate report
        report = self.create_analysis_report(aoi_name, aoi_data, results)
        self.results[aoi_name] = report
        
        return results

    def create_enhanced_comparison(self, before_path, after_path, output_path, aoi_name, metrics):
        """Create enhanced side-by-side comparison with annotations."""
        try:
            img_before = Image.open(before_path)
            img_after = Image.open(after_path)
            
            # Create canvas
            padding = 10
            text_height = 100
            combined_width = img_before.width + img_after.width + padding * 3
            combined_height = img_before.height + text_height + padding * 2
            
            combined = Image.new("RGB", (combined_width, combined_height), "white")
            
            # Paste images
            combined.paste(img_before, (padding, text_height))
            combined.paste(img_after, (img_before.width + padding * 2, text_height))
            
            # Add text annotations
            draw = ImageDraw.Draw(combined)
            try:
                font = ImageFont.truetype("arial.ttf", 16)
            except:
                font = ImageFont.load_default()
            
            # Title
            draw.text((padding, 10), f"{aoi_name} - Mining Activity Analysis", fill="black", font=font)
            draw.text((padding, 30), f"Change Detected: {metrics['change_percentage']:.2f}%", fill="red", font=font)
            
            # Labels
            draw.text((padding, text_height - 25), "Baseline (2017)", fill="blue", font=font)
            draw.text((img_before.width + padding * 2, text_height - 25), "Current (2024-2025)", fill="red", font=font)
            
            combined.save(output_path)
            print(f"[SUCCESS] Enhanced comparison saved: {output_path}")
            
        except Exception as e:
            print(f"[ERROR] Enhanced comparison failed: {e}")

    def generate_summary_report(self):
        """Generate overall summary report."""
        summary = {
            'analysis_date': datetime.now().isoformat(),
            'total_aois_analyzed': len(self.results),
            'high_risk_areas': [],
            'medium_risk_areas': [],
            'low_risk_areas': [],
            'overall_recommendations': []
        }
        
        for aoi_name, report in self.results.items():
            change_pct = report.get('time_series_analysis', {}).get('change_metrics', {}).get('change_percentage', 0)
            mining_areas = len(report.get('time_series_analysis', {}).get('mining_areas', []))
            
            risk_assessment = {
                'name': aoi_name,
                'change_percentage': change_pct,
                'mining_areas_detected': mining_areas,
                'risk_level': report['risk_level']
            }
            
            if change_pct > 15 or mining_areas > 5:
                summary['high_risk_areas'].append(risk_assessment)
            elif change_pct > 8 or mining_areas > 2:
                summary['medium_risk_areas'].append(risk_assessment)
            else:
                summary['low_risk_areas'].append(risk_assessment)
        
        # Overall recommendations
        if len(summary['high_risk_areas']) > 0:
            summary['overall_recommendations'].append("URGENT: Deploy field teams to high-risk areas immediately.")
        
        summary['overall_recommendations'].append(f"Continue monitoring {len(summary['medium_risk_areas'])} medium-risk locations.")
        summary['overall_recommendations'].append("Consider expanding monitoring to adjacent areas showing signs of change.")
        
        # Save summary
        with open('reports/galamsey_summary_report.json', 'w') as f:
            json.dump(summary, f, indent=2)
        
        print(f"\n=== SUMMARY REPORT ===")
        print(f"High Risk Areas: {len(summary['high_risk_areas'])}")
        print(f"Medium Risk Areas: {len(summary['medium_risk_areas'])}")
        print(f"Low Risk Areas: {len(summary['low_risk_areas'])}")
        
        return summary

# ================== MAIN EXECUTION ==================
def main():
    monitor = GalamseyMonitor(config)
    
    # Process all AOIs
    for aoi_name, aoi_data in AOIS.items():
        try:
            monitor.process_aoi(aoi_name, aoi_data)
        except Exception as e:
            print(f"[ERROR] Failed to process {aoi_name}: {e}")
    
    # Generate summary report
    monitor.generate_summary_report()
    print("\n[INFO] Analysis complete. Check the 'reports' folder for detailed results.")

if __name__ == "__main__":
    main()
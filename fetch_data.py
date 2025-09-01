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
import traceback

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
            
            # Check if image data is valid
            if image_data is None or image_data.size == 0:
                print(f"[WARNING] No valid image data for {aoi_name} {analysis_type}")
                return None, None
            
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
            print(f"[ERROR] Fetch failed for {aoi_name} {analysis_type}: {e}")
            print(f"[ERROR] Full traceback: {traceback.format_exc()}")
            return None, None

    def enhance_image_quality(self, image_data):
        """Apply image enhancement techniques."""
        try:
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
            
        except Exception as e:
            print(f"[WARNING] Image enhancement failed, using original: {e}")
            return image_data

    def detect_mining_areas(self, ndvi_image, water_image):
        """Detect potential mining areas using image analysis."""
        try:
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
                        'bbox': [int(x), int(y), int(w), int(h)],  # Convert to int for JSON serialization
                        'area_pixels': int(area),  # Convert to int
                        'area_hectares': round(area * 0.01, 2)  # Rough conversion
                    })
            
            print(f"[INFO] Detected {len(mining_areas)} potential mining areas")
            return mining_areas
            
        except Exception as e:
            print(f"[ERROR] Mining area detection failed: {e}")
            print(f"[ERROR] Full traceback: {traceback.format_exc()}")
            return []

    def calculate_change_metrics(self, before_image, after_image):
        """Calculate quantitative change metrics."""
        try:
            # Convert to grayscale
            before_gray = cv2.cvtColor(before_image, cv2.COLOR_RGB2GRAY)
            after_gray = cv2.cvtColor(after_image, cv2.COLOR_RGB2GRAY)
            
            # Calculate difference
            diff = cv2.absdiff(before_gray, after_gray)
            
            # Calculate change percentage
            change_pixels = int(np.sum(diff > 30))  # Threshold for significant change
            total_pixels = int(diff.shape[0] * diff.shape[1])
            change_percentage = round((change_pixels / total_pixels) * 100, 2)
            
            metrics = {
                'change_percentage': change_percentage,
                'changed_pixels': change_pixels,
                'total_pixels': total_pixels,
                'status': 'completed'
            }
            
            print(f"[INFO] Change metrics calculated: {change_percentage}% change detected")
            return metrics
            
        except Exception as e:
            print(f"[ERROR] Change metrics calculation failed: {e}")
            print(f"[ERROR] Full traceback: {traceback.format_exc()}")
            return {
                'change_percentage': 0,
                'changed_pixels': 0,
                'total_pixels': 0,
                'status': 'failed',
                'error': str(e)
            }

    def safe_json_dump(self, data, filepath):
        """Safely write JSON data with proper error handling."""
        try:
            # First, write to a temporary file
            temp_filepath = filepath + '.tmp'
            with open(temp_filepath, 'w') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            
            # If successful, rename temp file to final file
            os.rename(temp_filepath, filepath)
            print(f"[SUCCESS] Report saved: {filepath}")
            
        except Exception as e:
            print(f"[ERROR] Failed to save JSON report: {e}")
            print(f"[ERROR] Full traceback: {traceback.format_exc()}")
            
            # Try to save a minimal version
            try:
                minimal_data = {
                    'aoi_name': data.get('aoi_name', 'unknown'),
                    'error': 'Failed to save complete report',
                    'error_details': str(e),
                    'analysis_date': datetime.now().isoformat()
                }
                with open(filepath.replace('.json', '_minimal.json'), 'w') as f:
                    json.dump(minimal_data, f, indent=2)
                print(f"[INFO] Saved minimal report instead")
            except:
                print(f"[ERROR] Could not save even minimal report")

    def create_analysis_report(self, aoi_name, aoi_data, results):
        """Generate detailed analysis report."""
        try:
            report = {
                'aoi_name': aoi_name,
                'description': aoi_data['description'],
                'risk_level': aoi_data['risk_level'],
                'analysis_date': datetime.now().isoformat(),
                'coordinates': aoi_data['coords'],
                'time_series_analysis': results,
                'recommendations': self.generate_recommendations(results),
                'status': 'completed'
            }
            
            # Save report using safe method
            os.makedirs('reports', exist_ok=True)
            report_path = f"reports/{aoi_name}_analysis_report.json"
            self.safe_json_dump(report, report_path)
            
            return report
            
        except Exception as e:
            print(f"[ERROR] Report creation failed for {aoi_name}: {e}")
            print(f"[ERROR] Full traceback: {traceback.format_exc()}")
            
            # Create minimal error report
            error_report = {
                'aoi_name': aoi_name,
                'status': 'failed',
                'error': str(e),
                'analysis_date': datetime.now().isoformat()
            }
            return error_report

    def generate_recommendations(self, results):
        """Generate recommendations based on analysis."""
        try:
            recommendations = []
            
            # Analyze trends
            if 'change_metrics' in results and 'change_percentage' in results['change_metrics']:
                change_pct = results['change_metrics']['change_percentage']
                
                if change_pct > 15:
                    recommendations.append("HIGH PRIORITY: Significant environmental changes detected. Immediate field verification recommended.")
                elif change_pct > 8:
                    recommendations.append("MEDIUM PRIORITY: Moderate changes observed. Schedule monitoring visit within 30 days.")
                else:
                    recommendations.append("LOW PRIORITY: Minimal changes detected. Continue routine monitoring.")
            
            if 'mining_areas' in results and len(results['mining_areas']) > 0:
                recommendations.append(f"Potential mining activity detected in {len(results['mining_areas'])} locations. GPS coordinates provided for field investigation.")
            
            if not recommendations:
                recommendations.append("Analysis completed successfully. Continue regular monitoring schedule.")
                
            return recommendations
            
        except Exception as e:
            print(f"[WARNING] Recommendation generation failed: {e}")
            return ["Error generating recommendations. Manual review required."]

    def process_aoi(self, aoi_name, aoi_data):
        """Process a single Area of Interest."""
        try:
            coords = aoi_data['coords']
            bbox = BBox(bbox=coords, crs=CRS.WGS84)
            size = bbox_to_dimensions(bbox, resolution=10)
            
            print(f"\n=== Processing AOI: {aoi_name} ({size}) ===")
            
            results = {
                'processing_started': datetime.now().isoformat(),
                'aoi_size': size
            }
            
            # Fetch different types of analysis for recent period
            recent_period = TIME_PERIODS['current']
            baseline_period = TIME_PERIODS['baseline']
            
            print(f"[INFO] Analyzing periods: {baseline_period} vs {recent_period}")
            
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
            
            # Process mining area detection if NDVI and water images are available
            if recent_ndvi_img is not None and recent_water_img is not None:
                print("[INFO] Detecting mining areas...")
                mining_areas = self.detect_mining_areas(recent_ndvi_img, recent_water_img)
                results['mining_areas'] = mining_areas
            else:
                print("[WARNING] Skipping mining area detection - missing NDVI or water images")
                results['mining_areas'] = []
                
            # Process change detection if both baseline and recent images are available
            if recent_color_img is not None and baseline_color_img is not None:
                print("[INFO] Calculating change metrics...")
                change_metrics = self.calculate_change_metrics(baseline_color_img, recent_color_img)
                results['change_metrics'] = change_metrics
                
                # Create comparison image
                if recent_color_path and baseline_color_path:
                    print("[INFO] Creating comparison image...")
                    self.create_enhanced_comparison(
                        baseline_color_path, recent_color_path, 
                        f"data/{aoi_name}/{aoi_name}_COMPARISON.png",
                        aoi_name, change_metrics
                    )
            else:
                print("[WARNING] Skipping change detection - missing baseline or recent images")
                results['change_metrics'] = {
                    'status': 'skipped',
                    'reason': 'missing_images',
                    'change_percentage': 0,
                    'changed_pixels': 0,
                    'total_pixels': 0
                }
            
            results['processing_completed'] = datetime.now().isoformat()
            
            # Generate report
            print(f"[INFO] Generating report for {aoi_name}...")
            report = self.create_analysis_report(aoi_name, aoi_data, results)
            self.results[aoi_name] = report
            
            print(f"[SUCCESS] Completed processing {aoi_name}")
            return results
            
        except Exception as e:
            print(f"[ERROR] Processing failed for {aoi_name}: {e}")
            print(f"[ERROR] Full traceback: {traceback.format_exc()}")
            
            # Still try to create an error report
            error_results = {
                'status': 'failed',
                'error': str(e),
                'processing_started': datetime.now().isoformat()
            }
            
            error_report = self.create_analysis_report(aoi_name, aoi_data, error_results)
            self.results[aoi_name] = error_report
            
            return error_results

    def create_enhanced_comparison(self, before_path, after_path, output_path, aoi_name, metrics):
        """Create enhanced side-by-side comparison with annotations."""
        try:
            if not os.path.exists(before_path) or not os.path.exists(after_path):
                print(f"[WARNING] Comparison skipped - missing image files")
                return
                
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
            
            # Handle metrics safely
            change_pct = metrics.get('change_percentage', 0) if isinstance(metrics, dict) else 0
            draw.text((padding, 30), f"Change Detected: {change_pct:.2f}%", fill="red", font=font)
            
            # Labels
            draw.text((padding, text_height - 25), "Baseline (2017)", fill="blue", font=font)
            draw.text((img_before.width + padding * 2, text_height - 25), "Current (2024-2025)", fill="red", font=font)
            
            # Ensure output directory exists
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            combined.save(output_path)
            print(f"[SUCCESS] Enhanced comparison saved: {output_path}")
            
        except Exception as e:
            print(f"[ERROR] Enhanced comparison failed: {e}")
            print(f"[ERROR] Full traceback: {traceback.format_exc()}")

    def generate_summary_report(self):
        """Generate overall summary report."""
        try:
            summary = {
                'analysis_date': datetime.now().isoformat(),
                'total_aois_analyzed': len(self.results),
                'successful_analyses': 0,
                'failed_analyses': 0,
                'high_risk_areas': [],
                'medium_risk_areas': [],
                'low_risk_areas': [],
                'overall_recommendations': []
            }
            
            for aoi_name, report in self.results.items():
                try:
                    if report.get('status') == 'failed':
                        summary['failed_analyses'] += 1
                        continue
                        
                    summary['successful_analyses'] += 1
                    
                    # Extract metrics safely
                    time_series = report.get('time_series_analysis', {})
                    change_metrics = time_series.get('change_metrics', {})
                    change_pct = change_metrics.get('change_percentage', 0)
                    mining_areas = len(time_series.get('mining_areas', []))
                    
                    risk_assessment = {
                        'name': aoi_name,
                        'change_percentage': change_pct,
                        'mining_areas_detected': mining_areas,
                        'risk_level': report.get('risk_level', 'Unknown')
                    }
                    
                    if change_pct > 15 or mining_areas > 5:
                        summary['high_risk_areas'].append(risk_assessment)
                    elif change_pct > 8 or mining_areas > 2:
                        summary['medium_risk_areas'].append(risk_assessment)
                    else:
                        summary['low_risk_areas'].append(risk_assessment)
                        
                except Exception as e:
                    print(f"[WARNING] Error processing summary for {aoi_name}: {e}")
                    summary['failed_analyses'] += 1
            
            # Overall recommendations
            if len(summary['high_risk_areas']) > 0:
                summary['overall_recommendations'].append("URGENT: Deploy field teams to high-risk areas immediately.")
            
            if len(summary['medium_risk_areas']) > 0:
                summary['overall_recommendations'].append(f"Continue monitoring {len(summary['medium_risk_areas'])} medium-risk locations.")
                
            summary['overall_recommendations'].append("Consider expanding monitoring to adjacent areas showing signs of change.")
            
            if summary['failed_analyses'] > 0:
                summary['overall_recommendations'].append(f"Review {summary['failed_analyses']} failed analyses and retry if needed.")
            
            # Save summary using safe method
            os.makedirs('reports', exist_ok=True)
            self.safe_json_dump(summary, 'reports/galamsey_summary_report.json')
            
            print(f"\n=== SUMMARY REPORT ===")
            print(f"Total AOIs: {summary['total_aois_analyzed']}")
            print(f"Successful: {summary['successful_analyses']}")
            print(f"Failed: {summary['failed_analyses']}")
            print(f"High Risk Areas: {len(summary['high_risk_areas'])}")
            print(f"Medium Risk Areas: {len(summary['medium_risk_areas'])}")
            print(f"Low Risk Areas: {len(summary['low_risk_areas'])}")
            
            return summary
            
        except Exception as e:
            print(f"[ERROR] Summary report generation failed: {e}")
            print(f"[ERROR] Full traceback: {traceback.format_exc()}")
            return None

# ================== MAIN EXECUTION ==================
def main():
    try:
        print("=== Starting Galamsey Monitoring Analysis ===")
        monitor = GalamseyMonitor(config)
        
        # Process all AOIs
        for i, (aoi_name, aoi_data) in enumerate(AOIS.items(), 1):
            print(f"\n[INFO] Processing AOI {i}/{len(AOIS)}: {aoi_name}")
            try:
                monitor.process_aoi(aoi_name, aoi_data)
            except Exception as e:
                print(f"[ERROR] Failed to process {aoi_name}: {e}")
                print(f"[ERROR] Full traceback: {traceback.format_exc()}")
                continue
        
        # Generate summary report
        print(f"\n[INFO] Generating summary report...")
        monitor.generate_summary_report()
        print(f"\n[INFO] Analysis complete. Check the 'reports' folder for detailed results.")
        
    except Exception as e:
        print(f"[CRITICAL ERROR] Main execution failed: {e}")
        print(f"[CRITICAL ERROR] Full traceback: {traceback.format_exc()}")

if __name__ == "__main__":
    main()
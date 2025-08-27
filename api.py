from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
import json
import os
from datetime import datetime
import asyncio
import uvicorn

# Initialize FastAPI app
app = FastAPI(
    title="Galamsey Monitoring API",
    description="RESTful API for accessing galamsey (illegal mining) monitoring data",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Data models
class AOICoordinates(BaseModel):
    min_lon: float
    min_lat: float
    max_lon: float
    max_lat: float

class ChangeMetrics(BaseModel):
    change_percentage: float
    changed_pixels: int
    total_pixels: int

class MiningArea(BaseModel):
    bbox: List[int]
    area_pixels: int
    area_hectares: float

class AnalysisResult(BaseModel):
    change_metrics: Optional[ChangeMetrics] = None
    mining_areas: List[MiningArea] = []

class AOIReport(BaseModel):
    aoi_name: str
    description: str
    risk_level: str
    analysis_date: str
    coordinates: List[float]
    time_series_analysis: AnalysisResult
    recommendations: List[str]

class SummaryReport(BaseModel):
    analysis_date: str
    total_aois_analyzed: int
    high_risk_areas: List[Dict[str, Any]]
    medium_risk_areas: List[Dict[str, Any]]
    low_risk_areas: List[Dict[str, Any]]
    overall_recommendations: List[str]

class AlertRequest(BaseModel):
    aoi_name: str
    alert_type: str  # 'high_change', 'new_mining', 'water_contamination'
    threshold: Optional[float] = None
    email: Optional[str] = None

# Data storage
class DataManager:
    def __init__(self):
        self.reports_dir = "reports"
        self.data_dir = "data"
        self.cache = {}
        self.load_data()
    
    def load_data(self):
        """Load all reports from disk."""
        self.cache = {
            'reports': {},
            'summary': {},
            'last_updated': None
        }
        
        if not os.path.exists(self.reports_dir):
            return
        
        # Load individual reports
        for filename in os.listdir(self.reports_dir):
            if filename.endswith('_analysis_report.json'):
                aoi_name = filename.replace('_analysis_report.json', '')
                try:
                    with open(os.path.join(self.reports_dir, filename), 'r') as f:
                        self.cache['reports'][aoi_name] = json.load(f)
                except Exception as e:
                    print(f"Error loading {filename}: {e}")
            
            elif filename == 'galamsey_summary_report.json':
                try:
                    with open(os.path.join(self.reports_dir, filename), 'r') as f:
                        self.cache['summary'] = json.load(f)
                except Exception as e:
                    print(f"Error loading summary: {e}")
        
        self.cache['last_updated'] = datetime.now().isoformat()
    
    def get_aoi_report(self, aoi_name: str) -> Dict[str, Any]:
        """Get report for specific AOI."""
        return self.cache['reports'].get(aoi_name)
    
    def get_all_reports(self) -> Dict[str, Any]:
        """Get all AOI reports."""
        return self.cache['reports']
    
    def get_summary(self) -> Dict[str, Any]:
        """Get summary report."""
        return self.cache['summary']
    
    def get_high_risk_areas(self) -> List[Dict[str, Any]]:
        """Get list of high-risk areas."""
        summary = self.get_summary()
        return summary.get('high_risk_areas', [])
    
    def refresh_data(self):
        """Refresh data from disk."""
        self.load_data()

# Initialize data manager
data_manager = DataManager()

# API Routes
@app.get("/", tags=["Root"])
async def root():
    """Root endpoint with API information."""
    return {
        "message": "Galamsey Monitoring API",
        "version": "1.0.0",
        "description": "RESTful API for accessing illegal mining monitoring data",
        "docs": "/docs",
        "endpoints": {
            "summary": "/api/v1/summary",
            "areas": "/api/v1/areas",
            "specific_area": "/api/v1/areas/{aoi_name}",
            "high_risk": "/api/v1/high-risk",
            "alerts": "/api/v1/alerts",
            "images": "/api/v1/images/{aoi_name}/{image_type}",
            "health": "/health"
        }
    }

@app.get("/health", tags=["System"])
async def health_check():
    """Health check endpoint."""
    reports_available = len(data_manager.get_all_reports())
    summary_available = bool(data_manager.get_summary())
    
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "data_status": {
            "reports_loaded": reports_available,
            "summary_available": summary_available,
            "last_updated": data_manager.cache.get('last_updated')
        }
    }

@app.get("/api/v1/summary", response_model=SummaryReport, tags=["Reports"])
async def get_summary():
    """Get overall summary of all monitoring areas."""
    summary = data_manager.get_summary()
    if not summary:
        raise HTTPException(status_code=404, detail="Summary report not found")
    return summary

@app.get("/api/v1/areas", tags=["Areas"])
async def get_all_areas():
    """Get list of all monitoring areas with basic info."""
    reports = data_manager.get_all_reports()
    
    areas = []
    for aoi_name, report in reports.items():
        change_pct = 0
        mining_areas = 0
        
        if 'time_series_analysis' in report:
            analysis = report['time_series_analysis']
            if 'change_metrics' in analysis:
                change_pct = analysis['change_metrics'].get('change_percentage', 0)
            if 'mining_areas' in analysis:
                mining_areas = len(analysis['mining_areas'])
        
        areas.append({
            "aoi_name": aoi_name,
            "risk_level": report.get('risk_level', 'Unknown'),
            "description": report.get('description', ''),
            "coordinates": report.get('coordinates', []),
            "change_percentage": change_pct,
            "mining_areas_detected": mining_areas,
            "analysis_date": report.get('analysis_date', '')
        })
    
    return {"areas": areas, "total_count": len(areas)}

@app.get("/api/v1/areas/{aoi_name}", response_model=AOIReport, tags=["Areas"])
async def get_area_details(aoi_name: str):
    """Get detailed information for a specific area."""
    report = data_manager.get_aoi_report(aoi_name)
    if not report:
        raise HTTPException(status_code=404, detail=f"Area '{aoi_name}' not found")
    return report

@app.get("/api/v1/high-risk", tags=["Alerts"])
async def get_high_risk_areas():
    """Get list of high-risk areas requiring immediate attention."""
    high_risk = data_manager.get_high_risk_areas()
    return {
        "high_risk_areas": high_risk,
        "count": len(high_risk),
        "alert_level": "HIGH",
        "recommendation": "Immediate field verification required"
    }

@app.get("/api/v1/areas/{aoi_name}/images", tags=["Images"])
async def get_area_images(aoi_name: str):
    """Get list of available images for an area."""
    area_data_dir = os.path.join(data_manager.data_dir, aoi_name)
    
    if not os.path.exists(area_data_dir):
        raise HTTPException(status_code=404, detail=f"No images found for area '{aoi_name}'")
    
    images = {}
    
    # Check for comparison image
    comparison_path = os.path.join(area_data_dir, f"{aoi_name}_COMPARISON.png")
    if os.path.exists(comparison_path):
        images['comparison'] = f"/api/v1/images/{aoi_name}/comparison"
    
    # Check for analysis type directories
    analysis_types = ['color', 'ndvi', 'water']
    for analysis_type in analysis_types:
        analysis_dir = os.path.join(area_data_dir, analysis_type)
        if os.path.exists(analysis_dir):
            image_files = [f for f in os.listdir(analysis_dir) if f.endswith('.png')]
            if image_files:
                images[analysis_type] = [
                    f"/api/v1/images/{aoi_name}/{analysis_type}/{img}"
                    for img in image_files
                ]
    
    return {
        "aoi_name": aoi_name,
        "available_images": images,
        "total_images": sum(len(v) if isinstance(v, list) else 1 for v in images.values())
    }

@app.get("/api/v1/images/{aoi_name}/comparison", tags=["Images"])
async def get_comparison_image(aoi_name: str):
    """Get before/after comparison image for an area."""
    image_path = os.path.join(data_manager.data_dir, aoi_name, f"{aoi_name}_COMPARISON.png")
    
    if not os.path.exists(image_path):
        raise HTTPException(status_code=404, detail="Comparison image not found")
    
    return FileResponse(image_path, media_type="image/png")

@app.get("/api/v1/images/{aoi_name}/{analysis_type}/{image_name}", tags=["Images"])
async def get_analysis_image(aoi_name: str, analysis_type: str, image_name: str):
    """Get specific analysis image."""
    image_path = os.path.join(data_manager.data_dir, aoi_name, analysis_type, image_name)
    
    if not os.path.exists(image_path):
        raise HTTPException(status_code=404, detail="Image not found")
    
    return FileResponse(image_path, media_type="image/png")

@app.post("/api/v1/alerts/register", tags=["Alerts"])
async def register_alert(alert: AlertRequest):
    """Register an alert for specific conditions."""
    # In a real implementation, this would store alert preferences
    return {
        "message": f"Alert registered for area '{alert.aoi_name}'",
        "alert_type": alert.alert_type,
        "threshold": alert.threshold,
        "status": "active"
    }

@app.post("/api/v1/refresh", tags=["System"])
async def refresh_data(background_tasks: BackgroundTasks):
    """Refresh data from disk in the background."""
    background_tasks.add_task(data_manager.refresh_data)
    return {"message": "Data refresh initiated"}

@app.get("/api/v1/statistics", tags=["Analytics"])
async def get_statistics():
    """Get overall statistics and analytics."""
    reports = data_manager.get_all_reports()
    summary = data_manager.get_summary()
    
    if not reports:
        raise HTTPException(status_code=404, detail="No data available")
    
    # Calculate statistics
    total_areas = len(reports)
    total_change = 0
    total_mining_areas = 0
    risk_distribution = {'High': 0, 'Medium': 0, 'Low': 0}
    
    for report in reports.values():
        # Risk level distribution
        risk_level = report.get('risk_level', 'Unknown')
        if risk_level in risk_distribution:
            risk_distribution[risk_level] += 1
        
        # Change and mining statistics
        if 'time_series_analysis' in report:
            analysis = report['time_series_analysis']
            if 'change_metrics' in analysis:
                total_change += analysis['change_metrics'].get('change_percentage', 0)
            if 'mining_areas' in analysis:
                total_mining_areas += len(analysis['mining_areas'])
    
    avg_change = total_change / total_areas if total_areas > 0 else 0
    
    return {
        "total_areas_monitored": total_areas,
        "average_change_percentage": round(avg_change, 2),
        "total_mining_areas_detected": total_mining_areas,
        "risk_distribution": risk_distribution,
        "high_priority_areas": len(summary.get('high_risk_areas', [])),
        "analysis_coverage": "100%" if total_areas > 0 else "0%",
        "last_updated": data_manager.cache.get('last_updated')
    }

# Background task to periodically refresh data
@app.on_event("startup")
async def startup_event():
    """Initialize the application."""
    print("🛰️ Galamsey Monitoring API starting up...")
    data_manager.load_data()
    print(f"📊 Loaded {len(data_manager.get_all_reports())} area reports")

if __name__ == "__main__":
    uvicorn.run(
        "galamsey_api:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )
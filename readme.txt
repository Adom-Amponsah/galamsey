# Galamsey Monitoring System - Setup Guide

## 🚀 Quick Start

This enhanced galamsey monitoring system provides:
- **Improved image quality** with atmospheric correction and cloud masking
- **Multi-temporal analysis** with NDVI and water detection
- **Interactive Streamlit dashboard** for visualization
- **RESTful API** for data access
- **Automated change detection** and mining area identification

## 📋 Requirements

### Python Dependencies

Create a `requirements.txt` file:

```txt
# Core satellite data processing
sentinelhub==3.9.0
pillow>=9.0.0
numpy>=1.21.0
opencv-python>=4.5.0
scikit-learn>=1.0.0

# Web dashboard
streamlit>=1.28.0
streamlit-folium>=0.15.0
plotly>=5.15.0
folium>=0.14.0

# API service
fastapi>=0.100.0
uvicorn[standard]>=0.23.0
pydantic>=2.0.0

# Data processing
pandas>=1.5.0
geopandas>=0.13.0

# Optional: Enhanced image processing
rasterio>=1.3.0
```

### System Requirements

- Python 3.8+
- 4GB+ RAM (8GB+ recommended for large areas)
- Internet connection for Sentinel Hub API
- 1GB+ free disk space for image storage

## 🛠️ Installation

### 1. Clone/Download the Code

Save the three Python files:
- `enhanced_galamsey_monitor.py` (main monitoring system)
- `streamlit_dashboard.py` (web dashboard)
- `galamsey_api.py` (REST API service)

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure Sentinel Hub

1. Sign up at [Sentinel Hub](https://www.sentinel-hub.com/)
2. Create a new configuration
3. Update your credentials in the monitoring script:

```python
config.sh_client_id = "your-client-id-here"
config.sh_client_secret = "your-client-secret-here"
```

## 🎯 Usage

### Option 1: Command Line Analysis

Run the enhanced monitoring system:

```bash
python enhanced_galamsey_monitor.py
```

This will:
- Download satellite imagery for all AOIs
- Perform multi-spectral analysis (RGB, NDVI, water detection)
- Generate comparison images
- Create detailed JSON reports
- Calculate change metrics and detect mining areas

### Option 2: Interactive Dashboard

Launch the Streamlit dashboard:

```bash
streamlit run streamlit_dashboard.py
```

Features:
- 🗺️ Interactive map with all monitoring locations
- 📊 Real-time metrics and risk assessments
- 📸 Before/after image comparisons
- 📈 Trend analysis and charts
- 💾 Data export capabilities

### Option 3: API Service

Start the REST API server:

```bash
python galamsey_api.py
```

Or with uvicorn:

```bash
uvicorn galamsey_api:app --host 0.0.0.0 --port 8000 --reload
```

API Documentation: http://localhost:8000/docs

## 📊 Key Improvements

### Enhanced Image Quality
- **Atmospheric correction** using Sentinel-2 L2A data
- **Cloud masking** with Scene Classification Layer (SCL)
- **Image enhancement** (contrast, sharpness, color)
- **Multi-temporal analysis** for better change detection

### Advanced Analysis
- **NDVI analysis** for vegetation health monitoring
- **Water body detection** using Modified NDWI
- **Automated mining area detection** using computer vision
- **Quantitative change metrics** with pixel-level analysis

### Better Monitoring Areas
Each AOI now includes:
- Detailed descriptions
- Risk level assessments
- GPS coordinates
- Historical context

### Professional Reporting
- JSON reports with structured data
- Quantitative metrics and recommendations
- Export capabilities (JSON, CSV)
- Integration-ready format

## 🚨 Alert System

The system automatically categorizes areas by risk:

### High Risk (🔴)
- Change > 15% OR Mining areas > 5
- **Action**: Immediate field verification
- **Timeline**: Within 24-48 hours

### Medium Risk (🟡)  
- Change 8-15% OR Mining areas 2-5
- **Action**: Schedule monitoring visit
- **Timeline**: Within 30 days

### Low Risk (🟢)
- Change < 8% AND Mining areas < 2
- **Action**: Continue routine monitoring
- **Timeline**: Next quarterly review

## 📡 API Endpoints

### Core Data
- `GET /api/v1/summary` - Overall summary report
- `GET /api/v1/areas` - List all monitoring areas
- `GET /api/v1/areas/{name}` - Detailed area analysis
- `GET /api/v1/high-risk` - High-priority areas

### Images & Analysis
- `GET /api/v1/areas/{name}/images` - Available images list
- `GET /api/v1/images/{name}/comparison` - Before/after comparison
- `GET /api/v1/images/{name}/{type}/{file}` - Specific analysis image

### System & Analytics
- `GET /api/v1/statistics` - System-wide analytics
- `GET /health` - API health check
- `POST /api/v1/refresh` - Refresh data from disk

## 🔧 Configuration Options

### Time Periods
Modify `TIME_PERIODS` in the monitoring script:

```python
TIME_PERIODS = {
    "baseline": ("2017-01-01", "2017-12-31"),
    "mid_term": ("2020-01-01", "2020-12-31"), 
    "recent": ("2023-01-01", "2023-12-31"),
    "current": ("2024-11-01", "2025-02-28")
}
```

### Add New Monitoring Areas
Update the `AOIS` dictionary:

```python
AOIS = {
    "New_Area": {
        "coords": [min_lon, min_lat, max_lon, max_lat],
        "description": "Description of the area",
        "risk_level": "Medium"  # High, Medium, or Low
    }
}
```

### Analysis Parameters
- **Resolution**: Modify `resolution=10` for different detail levels (10m, 20m, 60m)
- **Cloud coverage**: Adjust `maxcc=0.3` for cloud tolerance (0.1-0.9)
- **Change threshold**: Update detection thresholds in `calculate_change_metrics()`

## 📁 Output Structure

```
project/
├── data/
│   ├── Tarkwa/
│   │   ├── color/           # True color images
│   │   ├── ndvi/            # Vegetation analysis
│   │   ├── water/           # Water body detection
│   │   └── Tarkwa_COMPARISON.png
│   ├── Prestea/
│   └── ...
├── reports/
│   ├── Tarkwa_analysis_report.json
│   ├── Prestea_analysis_report.json
│   └── galamsey_summary_report.json
└── scripts/
    ├── enhanced_galamsey_monitor.py
    ├── streamlit_dashboard.py
    └── galamsey_api.py
```

## 🐛 Troubleshooting

### Common Issues

1. **Sentinel Hub API Errors**
   - Check your client ID and secret
   - Verify account has processing units
   - Ensure internet connectivity

2. **Image Quality Issues**
   - High cloud coverage: Adjust `maxcc` parameter
   - No data: Try different time periods
   - Resolution too high: Reduce to 20m or 60m

3. **Dashboard Not Loading**
   - Install streamlit: `pip install streamlit`
   - Run with: `streamlit run streamlit_dashboard.py`
   - Check port 8501 is available

4. **API Errors**
   - Ensure reports exist: Run monitoring first
   - Check file permissions in reports directory
   - Verify FastAPI installation: `pip install fastapi uvicorn`

### Performance Optimization

For large areas or multiple locations:
- Use lower resolution (20m or 60m)
- Process areas sequentially rather than parallel
- Implement caching for repeated requests
- Consider using Sentinel Hub Batch Processing

## 🔄 Automation

### Scheduled Monitoring
Set up cron job for automatic updates:

```bash
# Daily monitoring at 6 AM
0 6 * * * /usr/bin/python3 /path/to/enhanced_galamsey_monitor.py

# Weekly dashboard refresh
0 8 * * 1 systemctl restart galamsey-dashboard
```

### Docker Deployment

Create `Dockerfile`:

```dockerfile
FROM python:3.9-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

EXPOSE 8000 8501

CMD ["python", "galamsey_api.py"]
```

## 📞 Support & Next Steps

### Immediate Improvements You Can Make:
1. **Add more AOIs** - Include other known mining hotspots
2. **Refine thresholds** - Adjust change detection sensitivity
3. **Field validation** - Compare results with ground truth
4. **Integration** - Connect to existing monitoring systems

### Advanced Features to Consider:
- **Machine learning** for automated mining detection
- **Real-time alerts** via email/SMS
- **Mobile app** for field teams
- **Drone integration** for high-resolution validation
- **Community reporting** system

### Data Sources Integration:
- **Ghana EPA data** - Official mining permits
- **Ghana Geological Survey** - Geological maps
- **Forest Commission** - Protected areas
- **Water Resources Commission** - Water quality data

## 🎯 Success Metrics

Track these KPIs:
- **Detection accuracy**: % of confirmed mining activities detected
- **False positive rate**: % of alerts that were not actual mining
- **Response time**: Hours from detection to field verification  
- **Coverage**: % of known mining areas under monitoring
- **Change trend**: Month-over-month environmental impact

---

## 🚀 Ready to Deploy?

1. **Test with small area first** - Start with one AOI
2. **Validate results** - Compare with known mining locations  
3. **Scale gradually** - Add more areas as system proves reliable
4. **Train users** - Ensure team understands dashboard and reports
5. **Establish workflows** - Define response procedures for alerts

The system is designed to be production-ready while remaining flexible for your specific needs. Start with the basic monitoring, then add the dashboard and API as your requirements grow.
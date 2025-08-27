import streamlit as st
import pandas as pd
import json
import os
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import folium
from streamlit_folium import folium_static
from PIL import Image
from datetime import datetime, timedelta
import numpy as np

# Page config
st.set_page_config(
    page_title="Galamsey Monitor", 
    page_icon="🛰️", 
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
    .main-header {
        color: #2E8B57;
        text-align: center;
        padding: 1rem 0;
        margin-bottom: 2rem;
        border-bottom: 3px solid #2E8B57;
    }
    .metric-card {
        background-color: #f0f2f6;
        padding: 1rem;
        border-radius: 10px;
        border-left: 4px solid #2E8B57;
        margin: 0.5rem 0;
    }
    .alert-high {
        background-color: #ffebee;
        border-left: 4px solid #f44336;
        padding: 1rem;
        border-radius: 5px;
        margin: 0.5rem 0;
    }
    .alert-medium {
        background-color: #fff3e0;
        border-left: 4px solid #ff9800;
        padding: 1rem;
        border-radius: 5px;
        margin: 0.5rem 0;
    }
    .alert-low {
        background-color: #e8f5e8;
        border-left: 4px solid #4caf50;
        padding: 1rem;
        border-radius: 5px;
        margin: 0.5rem 0;
    }
</style>
""", unsafe_allow_html=True)

class GalamseyDashboard:
    def __init__(self):
        self.load_data()
    
    def load_data(self):
        """Load analysis results and reports."""
        self.reports = {}
        self.summary = {}
        
        # Load individual reports
        reports_dir = 'reports'
        if os.path.exists(reports_dir):
            for filename in os.listdir(reports_dir):
                if filename.endswith('_analysis_report.json'):
                    aoi_name = filename.replace('_analysis_report.json', '')
                    try:
                        with open(os.path.join(reports_dir, filename), 'r') as f:
                            self.reports[aoi_name] = json.load(f)
                    except Exception as e:
                        st.error(f"Error loading {filename}: {e}")
                        
                elif filename == 'galamsey_summary_report.json':
                    try:
                        with open(os.path.join(reports_dir, filename), 'r') as f:
                            self.summary = json.load(f)
                    except Exception as e:
                        st.error(f"Error loading summary: {e}")
    
    def render_header(self):
        """Render main header."""
        st.markdown("""
        <h1 class="main-header">🛰️ Galamsey Monitoring System</h1>
        <p style="text-align: center; color: #666; font-size: 18px;">
        Real-time satellite monitoring of illegal mining activities in Ghana
        </p>
        """, unsafe_allow_html=True)
    
    def render_summary_metrics(self):
        """Render key metrics in the sidebar."""
        st.sidebar.markdown("## 📊 Quick Stats")
        
        if self.summary:
            total_aois = self.summary.get('total_aois_analyzed', 0)
            high_risk = len(self.summary.get('high_risk_areas', []))
            medium_risk = len(self.summary.get('medium_risk_areas', []))
            low_risk = len(self.summary.get('low_risk_areas', []))
            
            col1, col2 = st.sidebar.columns(2)
            with col1:
                st.metric("Total Areas", total_aois)
                st.metric("High Risk", high_risk, delta=None if high_risk == 0 else f"+{high_risk}")
            with col2:
                st.metric("Medium Risk", medium_risk)
                st.metric("Low Risk", low_risk)
        
        # Last updated
        if self.summary.get('analysis_date'):
            analysis_date = datetime.fromisoformat(self.summary['analysis_date'].replace('Z', '+00:00'))
            st.sidebar.markdown(f"**Last Updated:** {analysis_date.strftime('%Y-%m-%d %H:%M')}")
    
    def render_risk_overview(self):
        """Render risk level overview."""
        st.markdown("## 🚨 Risk Assessment Overview")
        
        if not self.summary:
            st.warning("No summary data available. Run the analysis first.")
            return
        
        col1, col2, col3 = st.columns(3)
        
        # High Risk Areas
        with col1:
            high_risk_areas = self.summary.get('high_risk_areas', [])
            st.markdown(f"### 🔴 High Risk ({len(high_risk_areas)})")
            for area in high_risk_areas:
                st.markdown(f"""
                <div class="alert-high">
                    <strong>{area['name']}</strong><br>
                    Change: {area['change_percentage']:.1f}%<br>
                    Mining Areas: {area['mining_areas_detected']}
                </div>
                """, unsafe_allow_html=True)
        
        # Medium Risk Areas  
        with col2:
            medium_risk_areas = self.summary.get('medium_risk_areas', [])
            st.markdown(f"### 🟡 Medium Risk ({len(medium_risk_areas)})")
            for area in medium_risk_areas:
                st.markdown(f"""
                <div class="alert-medium">
                    <strong>{area['name']}</strong><br>
                    Change: {area['change_percentage']:.1f}%<br>
                    Mining Areas: {area['mining_areas_detected']}
                </div>
                """, unsafe_allow_html=True)
        
        # Low Risk Areas
        with col3:
            low_risk_areas = self.summary.get('low_risk_areas', [])
            st.markdown(f"### 🟢 Low Risk ({len(low_risk_areas)})")
            for area in low_risk_areas:
                st.markdown(f"""
                <div class="alert-low">
                    <strong>{area['name']}</strong><br>
                    Change: {area['change_percentage']:.1f}%<br>
                    Mining Areas: {area['mining_areas_detected']}
                </div>
                """, unsafe_allow_html=True)
    
    def render_interactive_map(self):
        """Render interactive map of monitoring areas."""
        st.markdown("## 🗺️ Monitoring Locations")
        
        # Create map centered on Ghana
        m = folium.Map(location=[7.5, -1.0], zoom_start=7)
        
        # Add monitoring areas
        for aoi_name, report in self.reports.items():
            coords = report.get('coordinates', [])
            if len(coords) == 4:
                # Calculate center point
                center_lat = (coords[1] + coords[3]) / 2
                center_lon = (coords[0] + coords[2]) / 2
                
                # Determine color based on risk
                risk_level = report.get('risk_level', 'Unknown')
                color = {'High': 'red', 'Medium': 'orange', 'Low': 'green'}.get(risk_level, 'gray')
                
                # Get change percentage if available
                change_pct = 0
                if 'time_series_analysis' in report and 'change_metrics' in report['time_series_analysis']:
                    change_pct = report['time_series_analysis']['change_metrics'].get('change_percentage', 0)
                
                # Create popup content
                popup_content = f"""
                <b>{aoi_name}</b><br>
                Risk Level: {risk_level}<br>
                Change: {change_pct:.1f}%<br>
                {report.get('description', '')}
                """
                
                folium.CircleMarker(
                    location=[center_lat, center_lon],
                    radius=10 + (change_pct * 0.5),  # Size based on change
                    popup=folium.Popup(popup_content, max_width=300),
                    color=color,
                    fillColor=color,
                    fillOpacity=0.7,
                    weight=2
                ).add_to(m)
                
                # Add bounding box
                folium.Rectangle(
                    bounds=[[coords[1], coords[0]], [coords[3], coords[2]]],
                    color=color,
                    fillOpacity=0.1,
                    weight=2
                ).add_to(m)
        
        folium_static(m, width=1200, height=500)
    
    def render_detailed_analysis(self):
        """Render detailed analysis for selected area."""
        st.markdown("## 🔍 Detailed Analysis")
        
        if not self.reports:
            st.warning("No analysis reports available.")
            return
        
        # Area selection
        selected_area = st.selectbox(
            "Select area for detailed analysis:",
            options=list(self.reports.keys())
        )
        
        if selected_area and selected_area in self.reports:
            report = self.reports[selected_area]
            
            # Basic info
            col1, col2 = st.columns(2)
            with col1:
                st.markdown(f"### {selected_area}")
                st.markdown(f"**Description:** {report.get('description', 'N/A')}")
                st.markdown(f"**Risk Level:** {report.get('risk_level', 'N/A')}")
                
                # Coordinates
                coords = report.get('coordinates', [])
                if coords:
                    st.markdown(f"**Coordinates:** {coords[0]:.3f}, {coords[1]:.3f} to {coords[2]:.3f}, {coords[3]:.3f}")
            
            with col2:
                # Analysis metrics
                if 'time_series_analysis' in report:
                    analysis = report['time_series_analysis']
                    
                    if 'change_metrics' in analysis:
                        metrics = analysis['change_metrics']
                        st.metric("Land Change", f"{metrics.get('change_percentage', 0):.2f}%")
                        st.metric("Changed Pixels", f"{metrics.get('changed_pixels', 0):,}")
                    
                    if 'mining_areas' in analysis:
                        mining_areas = analysis['mining_areas']
                        st.metric("Mining Areas Detected", len(mining_areas))
                        total_area = sum(area.get('area_hectares', 0) for area in mining_areas)
                        st.metric("Total Mining Area", f"{total_area:.2f} hectares")
            
            # Display comparison images
            self.display_comparison_images(selected_area)
            
            # Recommendations
            st.markdown("### 📋 Recommendations")
            recommendations = report.get('recommendations', [])
            if recommendations:
                for i, rec in enumerate(recommendations, 1):
                    if "HIGH PRIORITY" in rec:
                        st.error(f"{i}. {rec}")
                    elif "MEDIUM PRIORITY" in rec:
                        st.warning(f"{i}. {rec}")
                    else:
                        st.info(f"{i}. {rec}")
            else:
                st.info("No specific recommendations available.")
            
            # Mining areas details
            if 'time_series_analysis' in report and 'mining_areas' in report['time_series_analysis']:
                mining_areas = report['time_series_analysis']['mining_areas']
                if mining_areas:
                    st.markdown("### 🏭 Detected Mining Areas")
                    
                    # Create DataFrame for mining areas
                    mining_df = pd.DataFrame([
                        {
                            'Area ID': i+1,
                            'Size (hectares)': area.get('area_hectares', 0),
                            'Size (pixels)': area.get('area_pixels', 0),
                            'Bounding Box': f"({area.get('bbox', [0,0,0,0])[0]}, {area.get('bbox', [0,0,0,0])[1]}, {area.get('bbox', [0,0,0,0])[2]}, {area.get('bbox', [0,0,0,0])[3]})"
                        }
                        for i, area in enumerate(mining_areas)
                    ])
                    
                    st.dataframe(mining_df, use_container_width=True)
    
    def display_comparison_images(self, area_name):
        """Display before/after comparison images."""
        st.markdown("### 📸 Satellite Imagery Analysis")
        
        # Check for comparison image
        comparison_path = f"data/{area_name}/{area_name}_COMPARISON.png"
        if os.path.exists(comparison_path):
            try:
                img = Image.open(comparison_path)
                st.image(img, caption=f"{area_name} - Before vs After Comparison", use_column_width=True)
            except Exception as e:
                st.error(f"Error loading comparison image: {e}")
        
        # Check for individual analysis images
        analysis_types = ['color', 'ndvi', 'water']
        tabs = st.tabs(['True Color', 'Vegetation (NDVI)', 'Water Bodies'])
        
        for i, analysis_type in enumerate(analysis_types):
            with tabs[i]:
                analysis_dir = f"data/{area_name}/{analysis_type}"
                if os.path.exists(analysis_dir):
                    images = [f for f in os.listdir(analysis_dir) if f.endswith('.png')]
                    if images:
                        # Sort by year (assuming filename contains year)
                        images.sort()
                        
                        cols = st.columns(min(len(images), 3))
                        for j, img_file in enumerate(images):
                            with cols[j % 3]:
                                try:
                                    img_path = os.path.join(analysis_dir, img_file)
                                    img = Image.open(img_path)
                                    year = img_file.split('_')[1] if len(img_file.split('_')) > 1 else 'Unknown'
                                    st.image(img, caption=f"{analysis_type.title()} - {year}", use_column_width=True)
                                except Exception as e:
                                    st.error(f"Error loading {img_file}: {e}")
                    else:
                        st.info(f"No {analysis_type} images available for {area_name}")
                else:
                    st.info(f"No {analysis_type} analysis available for {area_name}")
    
    def render_trends_analysis(self):
        """Render trends and analytics."""
        st.markdown("## 📈 Trends & Analytics")
        
        if not self.reports:
            st.warning("No data available for trends analysis.")
            return
        
        # Prepare data for visualization
        trend_data = []
        for aoi_name, report in self.reports.items():
            if 'time_series_analysis' in report and 'change_metrics' in report['time_series_analysis']:
                metrics = report['time_series_analysis']['change_metrics']
                mining_areas = len(report['time_series_analysis'].get('mining_areas', []))
                
                trend_data.append({
                    'Area': aoi_name,
                    'Risk Level': report.get('risk_level', 'Unknown'),
                    'Change Percentage': metrics.get('change_percentage', 0),
                    'Mining Areas': mining_areas,
                    'Description': report.get('description', '')
                })
        
        if trend_data:
            df = pd.DataFrame(trend_data)
            
            # Change percentage chart
            col1, col2 = st.columns(2)
            
            with col1:
                st.markdown("#### Land Change by Area")
                fig = px.bar(
                    df.sort_values('Change Percentage', ascending=True),
                    x='Change Percentage',
                    y='Area',
                    color='Risk Level',
                    color_discrete_map={'High': '#ff4444', 'Medium': '#ffaa00', 'Low': '#44aa44'},
                    title="Environmental Change Detection (%)",
                    orientation='h'
                )
                fig.update_layout(height=400)
                st.plotly_chart(fig, use_container_width=True)
            
            with col2:
                st.markdown("#### Mining Areas Detected")
                fig = px.scatter(
                    df,
                    x='Change Percentage',
                    y='Mining Areas',
                    color='Risk Level',
                    size='Mining Areas',
                    hover_data=['Area', 'Description'],
                    color_discrete_map={'High': '#ff4444', 'Medium': '#ffaa00', 'Low': '#44aa44'},
                    title="Change vs Mining Activity"
                )
                fig.update_layout(height=400)
                st.plotly_chart(fig, use_container_width=True)
            
            # Risk distribution
            risk_counts = df['Risk Level'].value_counts()
            fig = px.pie(
                values=risk_counts.values,
                names=risk_counts.index,
                title="Risk Level Distribution",
                color_discrete_map={'High': '#ff4444', 'Medium': '#ffaa00', 'Low': '#44aa44'}
            )
            st.plotly_chart(fig, use_container_width=True)
    
    def render_data_export(self):
        """Render data export options."""
        st.markdown("## 💾 Data Export")
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            if st.button("📊 Export Summary Report"):
                if self.summary:
                    summary_json = json.dumps(self.summary, indent=2)
                    st.download_button(
                        label="Download Summary JSON",
                        data=summary_json,
                        file_name=f"galamsey_summary_{datetime.now().strftime('%Y%m%d')}.json",
                        mime="application/json"
                    )
        
        with col2:
            if st.button("📄 Export All Reports"):
                if self.reports:
                    all_reports = json.dumps(self.reports, indent=2)
                    st.download_button(
                        label="Download All Reports JSON",
                        data=all_reports,
                        file_name=f"galamsey_all_reports_{datetime.now().strftime('%Y%m%d')}.json",
                        mime="application/json"
                    )
        
        with col3:
            if st.button("📋 Export CSV Data"):
                if self.reports:
                    # Create CSV data
                    csv_data = []
                    for aoi_name, report in self.reports.items():
                        row = {
                            'Area': aoi_name,
                            'Risk_Level': report.get('risk_level', ''),
                            'Description': report.get('description', ''),
                            'Analysis_Date': report.get('analysis_date', ''),
                            'Coordinates': str(report.get('coordinates', [])),
                        }
                        
                        # Add analysis metrics
                        if 'time_series_analysis' in report:
                            analysis = report['time_series_analysis']
                            if 'change_metrics' in analysis:
                                metrics = analysis['change_metrics']
                                row.update({
                                    'Change_Percentage': metrics.get('change_percentage', 0),
                                    'Changed_Pixels': metrics.get('changed_pixels', 0),
                                    'Total_Pixels': metrics.get('total_pixels', 0)
                                })
                            
                            if 'mining_areas' in analysis:
                                mining_areas = analysis['mining_areas']
                                row.update({
                                    'Mining_Areas_Count': len(mining_areas),
                                    'Total_Mining_Hectares': sum(area.get('area_hectares', 0) for area in mining_areas)
                                })
                        
                        csv_data.append(row)
                    
                    df = pd.DataFrame(csv_data)
                    csv_string = df.to_csv(index=False)
                    st.download_button(
                        label="Download CSV Data",
                        data=csv_string,
                        file_name=f"galamsey_data_{datetime.now().strftime('%Y%m%d')}.csv",
                        mime="text/csv"
                    )
    
    def render_system_status(self):
        """Render system status and controls."""
        st.sidebar.markdown("## ⚙️ System Controls")
        
        # Refresh data button
        if st.sidebar.button("🔄 Refresh Data"):
            st.cache_data.clear()
            self.load_data()
            st.sidebar.success("Data refreshed!")
        
        # System status
        st.sidebar.markdown("### System Status")
        
        # Check data directories
        data_status = "✅ Online" if os.path.exists("data") else "❌ No Data"
        reports_status = "✅ Available" if os.path.exists("reports") and self.reports else "❌ No Reports"
        
        st.sidebar.markdown(f"**Data Collection:** {data_status}")
        st.sidebar.markdown(f"**Analysis Reports:** {reports_status}")
        
        # Data statistics
        if self.reports:
            st.sidebar.markdown("### Data Statistics")
            total_areas = len(self.reports)
            st.sidebar.metric("Total Areas Monitored", total_areas)
            
            # Calculate total change
            total_change = 0
            total_mining_areas = 0
            for report in self.reports.values():
                if 'time_series_analysis' in report:
                    analysis = report['time_series_analysis']
                    if 'change_metrics' in analysis:
                        total_change += analysis['change_metrics'].get('change_percentage', 0)
                    if 'mining_areas' in analysis:
                        total_mining_areas += len(analysis['mining_areas'])
            
            avg_change = total_change / total_areas if total_areas > 0 else 0
            st.sidebar.metric("Average Change", f"{avg_change:.2f}%")
            st.sidebar.metric("Total Mining Areas", total_mining_areas)

def main():
    """Main dashboard application."""
    dashboard = GalamseyDashboard()
    
    # Render header
    dashboard.render_header()
    
    # Sidebar
    dashboard.render_summary_metrics()
    dashboard.render_system_status()
    
    # Main content
    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "🏠 Overview", 
        "🗺️ Interactive Map", 
        "🔍 Detailed Analysis", 
        "📈 Trends & Analytics", 
        "💾 Data Export"
    ])
    
    with tab1:
        dashboard.render_risk_overview()
        
        # Quick actions
        st.markdown("## 🚀 Quick Actions")
        col1, col2, col3 = st.columns(3)
        
        with col1:
            if st.button("📊 Generate New Analysis", type="primary"):
                st.info("Analysis functionality would trigger the main monitoring script here.")
        
        with col2:
            if st.button("📧 Send Alerts"):
                st.info("Alert system would send notifications to relevant authorities.")
        
        with col3:
            if st.button("📋 Create Field Report"):
                st.info("Field report template would be generated for on-site verification.")
    
    with tab2:
        dashboard.render_interactive_map()
    
    with tab3:
        dashboard.render_detailed_analysis()
    
    with tab4:
        dashboard.render_trends_analysis()
    
    with tab5:
        dashboard.render_data_export()
    
    # Footer
    st.markdown("---")
    st.markdown("""
    <div style="text-align: center; color: #666; padding: 2rem;">
        <p>🛰️ Galamsey Monitoring System | Powered by Sentinel Hub & Streamlit</p>
        <p>For technical support or data requests, contact the monitoring team.</p>
    </div>
    """, unsafe_allow_html=True)

if __name__ == "__main__":
    main()
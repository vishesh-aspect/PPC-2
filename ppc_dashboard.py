import sys
import traceback
import pandas as pd
import streamlit as st
from simple_salesforce.login import SalesforceLogin
from simple_salesforce import Salesforce
from datetime import datetime, timedelta, date
import plotly.express as px
import plotly.graph_objects as go

# ----------------- STREAMLIT CONFIG -----------------
st.set_page_config(
    page_title="PPC Marketing Performance Dashboard", 
    page_icon="📊", 
    layout="wide"
)

# Custom CSS for better UI
st.markdown("""
<style>
    .metric-card {
        background: white;
        border-radius: 10px;
        padding: 15px;
        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        border-left: 4px solid #4F46E5;
    }
    .stTabs [data-baseweb="tab-list"] {
        gap: 24px;
    }
    .stTabs [data-baseweb="tab"] {
        height: 50px;
        padding-left: 20px;
        padding-right: 20px;
    }
</style>
""", unsafe_allow_html=True)

st.title("📊 PPC Marketing Performance Dashboard")

# ----------------- SIDEBAR -----------------
with st.sidebar:
    st.header("⚙️ Settings")
    
    # Date Selection Mode
    st.subheader("📅 Date Selection")
    date_mode = st.radio(
        "Select Date Mode",
        ["Single Day", "Date Range"],
        help="Choose between single day or date range analysis"
    )
    
    if date_mode == "Single Day":
        selected_date = st.date_input(
            "Select Date",
            value=date.today() - timedelta(days=1),  # Default to yesterday
            min_value=date(2023, 7, 1),
            max_value=date.today()
        )
        start_date = selected_date
        end_date = selected_date
    else:
        col1, col2 = st.columns(2)
        with col1:
            start_date = st.date_input(
                "Start Date",
                value=date(2025, 9, 15),
                min_value=date(2023, 7, 1),
                max_value=date.today()
            )
        with col2:
            end_date = st.date_input(
                "End Date", 
                value=date(2025, 9, 19),
                min_value=date(2023, 7, 1),
                max_value=date.today()
            )
    
    st.markdown("---")
    st.subheader("📊 Google Ads Data")
    uploaded_file = st.file_uploader(
        "Upload Google Ads Export",
        type=['xlsx', 'csv'],
        help="Upload Google Ads data for complete ROI analysis"
    )
    
    # Refresh button
    st.markdown("---")
    if st.button("🔄 Refresh Data", type="primary", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

# ----------------- SALESFORCE AUTH -----------------
@st.cache_data(ttl=300, show_spinner=False)
def sf_client():
    try:
        username = st.secrets.get("SF_USERNAME")
        password = st.secrets.get("SF_PASSWORD")
        token = st.secrets.get("SF_TOKEN")
        domain = st.secrets.get("SF_DOMAIN", "login")
        session_id, instance = SalesforceLogin(
            username=username,
            password=password,
            security_token=token,
            domain=domain
        )
        return Salesforce(session_id=session_id, instance=instance), instance
    except Exception as e:
        st.error(f"Failed to connect to Salesforce: {str(e)}")
        return None, None

# ----------------- NEW FUNNEL FUNCTIONS -----------------
def get_not_rejected_bookings(sf, start_date, end_date):
    """Get count of PPC bookings that are Complete or Accepted/Live"""
    
    start_str = start_date.strftime('%Y-%m-%d')
    end_str = end_date.strftime('%Y-%m-%d')
    
    # OLB Not Rejected Query
    try:
        olb_not_rejected_query = f"""
            SELECT COUNT(Id)
            FROM Online_Bookings__c 
            WHERE CreatedDate >= {start_str}T00:00:00Z 
            AND CreatedDate <= {end_str}T23:59:59Z
            AND Work_Order__r.Status IN ('Complete','Accepted/Live')
            AND AFL_UTM_Medium__c LIKE '%Paid%'
        """
        result = sf.query(olb_not_rejected_query)
        olb_not_rejected = result['records'][0].get('expr0', 0) if result['records'] else 0
    except Exception as e:
        st.warning(f"Could not fetch OLB not rejected: {str(e)}")
        olb_not_rejected = 0
    
    # Call Not Rejected Query
    try:
        call_not_rejected_query = f"""
            SELECT COUNT(Id)
            FROM Task 
            WHERE ResponseTap_Call__r.RTap__Medium__c LIKE '%Paid%' 
            AND Predicted_Outcome__c LIKE '%Lead - Booked%' 
            AND CreatedDate >= {start_str}T00:00:00Z 
            AND CreatedDate <= {end_str}T23:59:59Z
            AND Work_Order__r.Status IN ('Complete','Accepted/Live')
        """
        result = sf.query(call_not_rejected_query)
        call_not_rejected = result['records'][0].get('expr0', 0) if result['records'] else 0
    except Exception as e:
        st.warning(f"Could not fetch Call not rejected: {str(e)}")
        call_not_rejected = 0
    
    return olb_not_rejected + call_not_rejected

def get_booking_opportunities(sf, start_date, end_date):
    """Get both Call and OLB booking opportunities"""
    
    start_str = start_date.strftime('%Y-%m-%d')
    end_str = end_date.strftime('%Y-%m-%d')
    
    # Call Booking Opportunities
    try:
        call_booking_opps_query = f"""
            SELECT COUNT(Id)
            FROM RTap__ResponseTap_Call__c 
            WHERE Call_Date__c >= {start_str} AND Call_Date__c <= {end_str}
            AND RTap__Medium__c = 'Paid Search'
            AND Predicted_Type_of_Call__c LIKE '%Booking Opportunity%'
        """
        result = sf.query(call_booking_opps_query)
        call_booking_opps = result['records'][0].get('expr0', 0) if result['records'] else 0
    except Exception as e:
        st.warning(f"Could not fetch call booking opportunities: {str(e)}")
        call_booking_opps = 0
    
    # OLB Booking Opportunities (all OLBs are opportunities)
    try:
        olb_booking_opps_query = f"""
            SELECT COUNT(Id)
            FROM Online_Bookings__c 
            WHERE CreatedDate >= {start_str}T00:00:00Z AND CreatedDate <= {end_str}T23:59:59Z
            AND AFL_UTM_Medium__c = 'Paid Search'
        """
        result = sf.query(olb_booking_opps_query)
        olb_booking_opps = result['records'][0].get('expr0', 0) if result['records'] else 0
    except Exception as e:
        st.warning(f"Could not fetch OLB booking opportunities: {str(e)}")
        olb_booking_opps = 0
    
    return call_booking_opps + olb_booking_opps

# ----------------- PPC REVENUE FUNCTIONS FOR ROI -----------------
def get_ppc_olb_revenue(sf, start_date, end_date):
    """Get PPC OLB revenue data for ROI calculation"""
    
    start_str = start_date.strftime('%Y-%m-%d')
    end_str = end_date.strftime('%Y-%m-%d')
    
    try:
        olb_revenue_query = f"""
            SELECT 
                Name,
                AFL_UTM_Medium__c,
                Work_Order__r.WorkOrderNumber, 
                Work_Order__r.CCT_Charge_NET__c, 
                Work_Order__r.Status
            FROM Online_Bookings__c 
            WHERE CreatedDate >= {start_str}T00:00:00Z 
            AND CreatedDate <= {end_str}T23:59:59Z
            AND Work_Order__r.Status = 'Complete'
            AND AFL_UTM_Medium__c LIKE '%Paid%'
        """
        
        result = sf.query_all(olb_revenue_query)
        
        if result['records']:
            df = pd.DataFrame(result['records'])
            
            # Clean up the nested structure
            if 'Work_Order__r' in df.columns:
                df['CCT_Charge_NET'] = df['Work_Order__r'].apply(
                    lambda x: x.get('CCT_Charge_NET__c') if isinstance(x, dict) and x else None
                )
                df['WorkOrderNumber'] = df['Work_Order__r'].apply(
                    lambda x: x.get('WorkOrderNumber') if isinstance(x, dict) and x else None
                )
                df['Status'] = df['Work_Order__r'].apply(
                    lambda x: x.get('Status') if isinstance(x, dict) and x else None
                )
            
            # Drop nested columns and attributes
            columns_to_drop = ['Work_Order__r', 'attributes']
            df = df.drop(columns=[col for col in columns_to_drop if col in df.columns])
            
            # Convert to numeric and sum
            df['CCT_Charge_NET'] = pd.to_numeric(df['CCT_Charge_NET'], errors='coerce').fillna(0)
            total_olb_revenue = df['CCT_Charge_NET'].sum()
            
            return total_olb_revenue, len(df), df
        else:
            return 0, 0, pd.DataFrame()
            
    except Exception as e:
        st.warning(f"Could not fetch OLB revenue data: {str(e)}")
        return 0, 0, pd.DataFrame()

def get_ppc_rtc_revenue(sf, start_date, end_date):
    """Get PPC RTC (ResponseTap Call) revenue data for ROI calculation"""
    
    start_str = start_date.strftime('%Y-%m-%d')
    end_str = end_date.strftime('%Y-%m-%d')
    
    try:
        rtc_revenue_query = f"""
            SELECT 
                Id, 
                Work_Order__r.CCT_Charge_NET__c, 
                Predicted_Outcome__c, 
                ResponseTap_Call__r.RTap__Medium__c
            FROM Task 
            WHERE ResponseTap_Call__r.RTap__Medium__c LIKE '%Paid%' 
            AND Predicted_Outcome__c LIKE '%Lead - Booked%' 
            AND CreatedDate >= {start_str}T00:00:00Z 
            AND CreatedDate <= {end_str}T23:59:59Z
        """
        
        result = sf.query_all(rtc_revenue_query)
        
        if result['records']:
            df = pd.DataFrame(result['records'])
            
            # Clean up the nested structure
            if 'Work_Order__r' in df.columns:
                df['CCT_Charge_NET'] = df['Work_Order__r'].apply(
                    lambda x: x.get('CCT_Charge_NET__c') if isinstance(x, dict) and x else None
                )
            
            if 'ResponseTap_Call__r' in df.columns:
                df['RTap_Medium'] = df['ResponseTap_Call__r'].apply(
                    lambda x: x.get('RTap__Medium__c') if isinstance(x, dict) and x else None
                )
            
            # Drop nested columns and attributes
            columns_to_drop = ['Work_Order__r', 'ResponseTap_Call__r', 'attributes']
            df = df.drop(columns=[col for col in columns_to_drop if col in df.columns])
            
            # Convert to numeric and sum
            df['CCT_Charge_NET'] = pd.to_numeric(df['CCT_Charge_NET'], errors='coerce').fillna(0)
            total_rtc_revenue = df['CCT_Charge_NET'].sum()
            
            return total_rtc_revenue, len(df), df
        else:
            return 0, 0, pd.DataFrame()
            
    except Exception as e:
        st.warning(f"Could not fetch RTC revenue data: {str(e)}")
        return 0, 0, pd.DataFrame()

def calculate_roi(ppc_revenue, ppc_spend):
    """Calculate ROI: Revenue / Spend"""
    if ppc_spend > 0:
        return ppc_revenue / ppc_spend
    else:
        return 0

def calculate_roas(ppc_revenue, ppc_bookings):
    """Calculate ROAS: Revenue / Number of Bookings (Revenue per Booking)"""
    if ppc_bookings > 0:
        return ppc_revenue / ppc_bookings
    else:
        return 0

def get_campaign_rtc_data(sf, query_date):
    """Get RTC (ResponseTap Call) data by campaign for a specific date"""
    
    date_str = query_date.strftime('%Y-%m-%d')
    
    try:
        rtc_query = f"""
            SELECT 
                Id, 
                Work_Order__r.CCT_Charge_NET__c, 
                Predicted_Outcome__c, 
                ResponseTap_Call__r.RTap__Medium__c, 
                ResponseTap_Call__r.RTap__Campaign__c
            FROM Task 
            WHERE ResponseTap_Call__r.RTap__Medium__c LIKE '%Paid%' 
            AND Predicted_Outcome__c LIKE '%Lead - Booked%' 
            AND DAY_ONLY(CreatedDate) = {date_str}
        """
        
        result = sf.query_all(rtc_query)
        
        if result['records']:
            df = pd.DataFrame(result['records'])
            
            # Clean up the nested structure
            if 'Work_Order__r' in df.columns:
                df['CCT_Charge_NET'] = df['Work_Order__r'].apply(
                    lambda x: x.get('CCT_Charge_NET__c') if isinstance(x, dict) and x else None
                )
            
            if 'ResponseTap_Call__r' in df.columns:
                df['RTap_Medium'] = df['ResponseTap_Call__r'].apply(
                    lambda x: x.get('RTap__Medium__c') if isinstance(x, dict) and x else None
                )
                df['RTap_Campaign'] = df['ResponseTap_Call__r'].apply(
                    lambda x: x.get('RTap__Campaign__c') if isinstance(x, dict) and x else None
                )
            
            # Drop the nested columns and attributes
            columns_to_drop = ['Work_Order__r', 'ResponseTap_Call__r', 'attributes']
            df = df.drop(columns=[col for col in columns_to_drop if col in df.columns])
            
            # Convert charge to numeric
            df['CCT_Charge_NET'] = pd.to_numeric(df['CCT_Charge_NET'], errors='coerce')
            
            return df
        else:
            return pd.DataFrame()
            
    except Exception as e:
        st.error(f"Error fetching RTC campaign data: {str(e)}")
        return pd.DataFrame()

def get_campaign_olb_data(sf, query_date):
    """Get OLB (Online Bookings) data by campaign for a specific date"""
    
    date_str = query_date.strftime('%Y-%m-%d')
    
    try:
        olb_query = f"""
            SELECT 
                Name,
                AFL_UTM_Medium__c,
                Work_Order__r.WorkOrderNumber, 
                Work_Order__r.CCT_Charge_NET__c, 
                Work_Order__r.Status, 
                AFL_UTM_Campaign__c 
            FROM Online_Bookings__c  
            WHERE DAY_ONLY(CreatedDate) = {date_str}  
            AND Work_Order__r.Status = 'Complete' 
            AND AFL_UTM_Medium__c LIKE '%Paid%'
        """
        
        result = sf.query_all(olb_query)
        
        if result['records']:
            df = pd.DataFrame(result['records'])
            
            # Clean up the nested structure
            if 'Work_Order__r' in df.columns:
                df['WorkOrderNumber'] = df['Work_Order__r'].apply(
                    lambda x: x.get('WorkOrderNumber') if isinstance(x, dict) and x else None
                )
                df['CCT_Charge_NET'] = df['Work_Order__r'].apply(
                    lambda x: x.get('CCT_Charge_NET__c') if isinstance(x, dict) and x else None
                )
                df['WO_Status'] = df['Work_Order__r'].apply(
                    lambda x: x.get('Status') if isinstance(x, dict) and x else None
                )
            
            # Drop the nested columns and attributes
            columns_to_drop = ['Work_Order__r', 'attributes']
            df = df.drop(columns=[col for col in columns_to_drop if col in df.columns])
            
            # Convert charge to numeric
            df['CCT_Charge_NET'] = pd.to_numeric(df['CCT_Charge_NET'], errors='coerce')
            
            return df
        else:
            return pd.DataFrame()
            
    except Exception as e:
        st.error(f"Error fetching OLB campaign data: {str(e)}")
        return pd.DataFrame()

def get_campaign_olb_data(sf, query_date):
    """Get OLB (Online Bookings) data by campaign for a specific date"""
    
    date_str = query_date.strftime('%Y-%m-%d')
    
    try:
        olb_query = f"""
            SELECT 
                Name,
                AFL_UTM_Medium__c,
                Work_Order__r.WorkOrderNumber, 
                Work_Order__r.CCT_Charge_NET__c, 
                Work_Order__r.Status, 
                AFL_UTM_Campaign__c 
            FROM Online_Bookings__c  
            WHERE DAY_ONLY(CreatedDate) = {date_str}  
            AND Work_Order__r.Status = 'Complete' 
            AND AFL_UTM_Medium__c LIKE '%Paid%'
        """
        
        result = sf.query_all(olb_query)
        
        if result['records']:
            df = pd.DataFrame(result['records'])
            
            # Clean up the nested structure
            if 'Work_Order__r' in df.columns:
                df['WorkOrderNumber'] = df['Work_Order__r'].apply(
                    lambda x: x.get('WorkOrderNumber') if isinstance(x, dict) and x else None
                )
                df['CCT_Charge_NET'] = df['Work_Order__r'].apply(
                    lambda x: x.get('CCT_Charge_NET__c') if isinstance(x, dict) and x else None
                )
                df['WO_Status'] = df['Work_Order__r'].apply(
                    lambda x: x.get('Status') if isinstance(x, dict) and x else None
                )
            
            # Drop the nested columns and attributes
            columns_to_drop = ['Work_Order__r', 'attributes']
            df = df.drop(columns=[col for col in columns_to_drop if col in df.columns])
            
            # Convert charge to numeric
            df['CCT_Charge_NET'] = pd.to_numeric(df['CCT_Charge_NET'], errors='coerce')
            
            return df
        else:
            return pd.DataFrame()
            
    except Exception as e:
        st.error(f"Error fetching OLB campaign data: {str(e)}")
        return pd.DataFrame()

def get_subsequent_jobs_from_calls(sf, start_date, end_date):
    """Get subsequent jobs generated from PPC calls"""
    
    start_str = start_date.strftime('%Y-%m-%d')
    end_str = end_date.strftime('%Y-%m-%d')
    
    try:
        subsequent_jobs_query = f"""
            SELECT Id,
                TYPEOF What WHEN WorkOrder THEN Job__r.Raised_from_Root_Job__r.Name,
                Job__r.Name,
                Job__r.Charge_Net__c
            END 
            FROM Task
            WHERE ResponseTap_Call__r.RTap__Medium__c LIKE '%Paid Search%' 
            AND CreatedDate >= {start_str}T00:00:00Z AND CreatedDate <= {end_str}T23:59:59Z
            AND WhatId IN (SELECT Id FROM WorkOrder WHERE Job__r.Raised_from_Job__c != null)
            ORDER BY Job__r.Raised_from_Root_Job__r.Name DESC
        """
        
        result = sf.query_all(subsequent_jobs_query)
        
        if result['records']:
            df = pd.DataFrame(result['records'])
            
            # Clean up the nested structure for TYPEOF fields
            if 'What' in df.columns:
                # Extract the nested fields from TYPEOF What WHEN WorkOrder
                df['Root_Job_Name'] = df['What'].apply(
                    lambda x: x.get('Job__r', {}).get('Raised_from_Root_Job__r', {}).get('Name') 
                    if isinstance(x, dict) and x else None
                )
                df['Job_Name'] = df['What'].apply(
                    lambda x: x.get('Job__r', {}).get('Name') 
                    if isinstance(x, dict) and x else None
                )
                df['Job_Charge_Net'] = df['What'].apply(
                    lambda x: x.get('Job__r', {}).get('Charge_Net__c') 
                    if isinstance(x, dict) and x else None
                )
            
            # Drop the nested columns and attributes
            columns_to_drop = ['What', 'attributes']
            df = df.drop(columns=[col for col in columns_to_drop if col in df.columns])
            
            # Convert charge to numeric
            df['Job_Charge_Net'] = pd.to_numeric(df['Job_Charge_Net'], errors='coerce').fillna(0)
            
            return df
        else:
            return pd.DataFrame()
            
    except Exception as e:
        st.warning(f"Could not fetch subsequent jobs from calls: {str(e)}")
        return pd.DataFrame()

def analyze_subsequent_jobs(df_subsequent):
    """Analyze the subsequent jobs data and return summary metrics"""
    
    if df_subsequent.empty:
        return {
            'total_subsequent_jobs': 0,
            'total_subsequent_revenue': 0,
            'unique_parent_jobs': 0,
            'avg_revenue_per_subsequent': 0,
            'breakdown_by_parent': pd.DataFrame()
        }
    
    # Calculate summary metrics
    total_jobs = len(df_subsequent)
    total_revenue = df_subsequent['Job_Charge_Net'].sum()
    unique_parents = df_subsequent['Root_Job_Name'].nunique()
    avg_revenue = total_revenue / total_jobs if total_jobs > 0 else 0
    
    # Create breakdown by parent job
    breakdown = df_subsequent.groupby('Root_Job_Name').agg({
        'Id': 'count',
        'Job_Charge_Net': ['sum', 'mean']
    }).round(2)
    
    # Flatten column names
    breakdown.columns = ['Subsequent_Jobs_Count', 'Total_Revenue', 'Avg_Revenue_Per_Job']
    breakdown = breakdown.reset_index()
    breakdown = breakdown.sort_values('Total_Revenue', ascending=False)
    
    return {
        'total_subsequent_jobs': total_jobs,
        'total_subsequent_revenue': total_revenue,
        'unique_parent_jobs': unique_parents,
        'avg_revenue_per_subsequent': avg_revenue,
        'breakdown_by_parent': breakdown
    }
    
import pandas as pd
import streamlit as st
from datetime import datetime, timedelta

def load_olb_aftermath_data():
    """Load OLB subsequent jobs data from the Excel file"""
    try:
        # Try multiple possible file locations
        possible_paths = [
            'OLB_RFR_Sept2025.xlsx',
            '/Users/visheshsahijwani/Downloads/OLB_RFR_Sept2025.xlsx',
            './OLB_RFR_Sept2025.xlsx'
        ]
        
        df = None
        for path in possible_paths:
            try:
                df = pd.read_excel(path)
                st.success(f"Successfully loaded OLB data from: {path}")
                break
            except FileNotFoundError:
                continue
        
        if df is None:
            st.error("Could not find OLB_RFR_Sept2025.xlsx file. Please ensure it's in the correct directory.")
            return pd.DataFrame()
        
        # Clean column names and prepare data
        df['Revenue'] = pd.to_numeric(df['Charge_Net__c'], errors='coerce').fillna(0)
        df['CreatedDate'] = pd.to_datetime(df['CreatedDate'], errors='coerce')
        df['ParentJob'] = df['Raised_from_Root_Job__r.Name']
        df['OBReference'] = df['Match Column']
        df['JobName'] = df['Name']
        
        return df
        
    except Exception as e:
        st.error(f"Error loading OLB aftermath data: {str(e)}")
        return pd.DataFrame()

def get_olb_aftermath_for_period(start_date, end_date):
    """Filter OLB aftermath data for the specified date range"""
    df = load_olb_aftermath_data()
    
    if df.empty:
        return pd.DataFrame()
    
    # Convert dates to timezone-naive for comparison
    start_dt = pd.to_datetime(start_date)
    end_dt = pd.to_datetime(end_date)
    
    # For end date, we want to include the entire day, so set time to 23:59:59
    end_dt = end_dt.replace(hour=23, minute=59, second=59)
    
    # Make sure CreatedDate is properly parsed and handle timezone
    if df['CreatedDate'].dt.tz is not None:
        # If timezone-aware, convert to UTC then make timezone-naive
        df['CreatedDate'] = df['CreatedDate'].dt.tz_convert('UTC').dt.tz_localize(None)
    
    # Make comparison dates timezone-naive
    start_dt = start_dt.tz_localize(None) if start_dt.tz is not None else start_dt
    end_dt = end_dt.tz_localize(None) if end_dt.tz is not None else end_dt
    
    # Filter by date range (now comparing full datetimes)
    mask = (df['CreatedDate'] >= start_dt) & (df['CreatedDate'] <= end_dt)
    filtered_df = df[mask]
    
    if filtered_df.empty:
        st.warning(f"No OLB data found between {start_dt} and {end_dt}")
        st.write(f"Sample dates in data: {df['CreatedDate'].head(3).tolist()}")
    
    return filtered_df
    
    return filtered_df

def analyze_olb_aftermath(start_date, end_date):
    """Analyze OLB subsequent jobs data and return summary metrics"""
    
    df_olb_subsequent = get_olb_aftermath_for_period(start_date, end_date)
    
    if df_olb_subsequent.empty:
        return {
            'total_subsequent_jobs': 0,
            'total_subsequent_revenue': 0,
            'unique_parent_jobs': 0,
            'avg_revenue_per_subsequent': 0,
            'success_rate': 0,
            'breakdown_by_parent': pd.DataFrame()
        }
    
    # Calculate summary metrics
    total_jobs = len(df_olb_subsequent)
    total_revenue = df_olb_subsequent['Revenue'].sum()
    positive_revenue_jobs = len(df_olb_subsequent[df_olb_subsequent['Revenue'] > 0])
    unique_parents = df_olb_subsequent['ParentJob'].nunique()
    avg_revenue = total_revenue / total_jobs if total_jobs > 0 else 0
    success_rate = (positive_revenue_jobs / total_jobs * 100) if total_jobs > 0 else 0
    
    # Create breakdown by parent job (OLB)
    breakdown = df_olb_subsequent.groupby(['ParentJob', 'OBReference']).agg({
        'JobName': 'count',
        'Revenue': ['sum', 'mean']
    }).round(2)
    
    # Flatten column names
    breakdown.columns = ['Subsequent_Jobs_Count', 'Total_Revenue', 'Avg_Revenue_Per_Job']
    breakdown = breakdown.reset_index()
    breakdown = breakdown.sort_values('Total_Revenue', ascending=False)
    
    return {
        'total_subsequent_jobs': total_jobs,
        'total_subsequent_revenue': total_revenue,
        'unique_parent_jobs': unique_parents,
        'avg_revenue_per_subsequent': avg_revenue,
        'success_rate': success_rate,
        'positive_revenue_jobs': positive_revenue_jobs,
        'breakdown_by_parent': breakdown
    }

def get_combined_aftermath_analysis(sf, start_date, end_date):
    """Combine both RTC and OLB aftermath data for comprehensive analysis"""
    
    # Get RTC aftermath (existing function)
    df_rtc_subsequent = get_subsequent_jobs_from_calls(sf, start_date, end_date)
    rtc_analysis = analyze_subsequent_jobs(df_rtc_subsequent)
    
    # Get OLB aftermath (new function)
    olb_analysis = analyze_olb_aftermath(start_date, end_date)
    
    # Combined metrics
    combined_analysis = {
        'rtc_metrics': rtc_analysis,
        'olb_metrics': olb_analysis,
        'combined_total_jobs': rtc_analysis['total_subsequent_jobs'] + olb_analysis['total_subsequent_jobs'],
        'combined_total_revenue': rtc_analysis['total_subsequent_revenue'] + olb_analysis['total_subsequent_revenue'],
        'combined_parent_jobs': rtc_analysis['unique_parent_jobs'] + olb_analysis['unique_parent_jobs']
    }
    
    return combined_analysis

# Updated aftermath display function for the dashboard
def display_enhanced_aftermath_section(sf, start_date, end_date):
    """Display enhanced aftermath section with both RTC and OLB data"""
    
    st.subheader("⚡ Enhanced Aftermath Analysis")
    
    with st.spinner("Analyzing aftermath data (RTC + OLB)..."):
        # Get combined analysis
        combined_data = get_combined_aftermath_analysis(sf, start_date, end_date)
        
        rtc_metrics = combined_data['rtc_metrics']
        olb_metrics = combined_data['olb_metrics']
    
    # Display combined key metrics
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("Total Subsequent Jobs", 
                 f"{combined_data['combined_total_jobs']:,}",
                 help="RTC + OLB subsequent jobs")
    
    with col2:
        st.metric("Total Subsequent Revenue", 
                 f"£{combined_data['combined_total_revenue']:,.2f}",
                 help="Combined revenue from all subsequent jobs")
    
    with col3:
        st.metric("Total Parent Jobs", 
                 f"{combined_data['combined_parent_jobs']:,}",
                 help="RTC calls + OLBs that generated subsequent work")
    
    with col4:
        avg_combined_revenue = combined_data['combined_total_revenue'] / combined_data['combined_total_jobs'] if combined_data['combined_total_jobs'] > 0 else 0
        st.metric("Avg Revenue per Job", 
                 f"£{avg_combined_revenue:.2f}",
                 help="Average revenue across all subsequent jobs")
    
    # Channel comparison
    st.markdown("---")
    st.subheader("📊 Channel Comparison: RTC vs OLB Aftermath")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.write("**📞 RTC (Call) Aftermath:**")
        st.metric("RTC Subsequent Jobs", f"{rtc_metrics['total_subsequent_jobs']:,}")
        st.metric("RTC Subsequent Revenue", f"£{rtc_metrics['total_subsequent_revenue']:,.2f}")
        st.metric("RTC Parent Calls", f"{rtc_metrics['unique_parent_jobs']:,}")
        if rtc_metrics['total_subsequent_jobs'] > 0:
            rtc_avg = rtc_metrics['total_subsequent_revenue'] / rtc_metrics['total_subsequent_jobs']
            st.metric("RTC Avg per Job", f"£{rtc_avg:.2f}")
    
    with col2:
        st.write("**🌐 OLB (Online) Aftermath:**")
        st.metric("OLB Subsequent Jobs", f"{olb_metrics['total_subsequent_jobs']:,}")
        st.metric("OLB Subsequent Revenue", f"£{olb_metrics['total_subsequent_revenue']:,.2f}")
        st.metric("OLB Parent Bookings", f"{olb_metrics['unique_parent_jobs']:,}")
        st.metric("OLB Success Rate", f"{olb_metrics['success_rate']:.1f}%")
        st.metric("OLB Avg per Job", f"£{olb_metrics['avg_revenue_per_subsequent']:.2f}")
    
    # Detailed breakdown tables
    if not olb_metrics['breakdown_by_parent'].empty:
        st.markdown("---")
        st.subheader("📋 OLB Subsequent Jobs Breakdown")
        
        # Format the OLB breakdown for display
        olb_breakdown_display = olb_metrics['breakdown_by_parent'].copy()
        olb_breakdown_display['Total_Revenue'] = olb_breakdown_display['Total_Revenue'].apply(lambda x: f"£{x:,.2f}")
        olb_breakdown_display['Avg_Revenue_Per_Job'] = olb_breakdown_display['Avg_Revenue_Per_Job'].apply(lambda x: f"£{x:.2f}")
        
        st.dataframe(olb_breakdown_display.head(20), use_container_width=True)
        
        # Download button for OLB breakdown
        csv_olb_breakdown = olb_metrics['breakdown_by_parent'].to_csv(index=False)
        st.download_button(
            "⬇️ Download OLB Aftermath Breakdown",
            data=csv_olb_breakdown.encode("utf-8"),
            file_name=f"olb_aftermath_breakdown_{start_date}_{end_date}.csv",
            mime="text/csv"
        )
    
    return combined_data


import pandas as pd
import streamlit as st
import plotly.graph_objects as go
from datetime import datetime, timedelta

def load_olb_forecast_data():
    """Load OLB forecast data from Excel file"""
    try:
        # Try multiple possible file locations
        possible_paths = [
            'booked_forecast_olb.xlsx',
            '/Users/visheshsahijwani/Downloads/booked_forecast_olb.xlsx',
            './booked_forecast_olb.xlsx'
        ]
        
        df = None
        for path in possible_paths:
            try:
                df = pd.read_excel(path)
                st.success(f"Successfully loaded forecast data from: {path}")
                break
            except FileNotFoundError:
                continue
        
        if df is None:
            st.error("Could not find booked_forecast_olb.xlsx file. Please ensure it's in the correct directory.")
            return pd.DataFrame()
        
        # Clean and prepare forecast data
        df = df.dropna()  # Remove empty rows
        df['date'] = pd.to_datetime(df['date'], errors='coerce')
        df['predicted_booked'] = pd.to_numeric(df['predicted_booked'], errors='coerce')
        df['lower_bound'] = pd.to_numeric(df['lower_bound'], errors='coerce')
        df['upper_bound'] = pd.to_numeric(df['upper_bound'], errors='coerce')
        
        # Remove rows with invalid data
        df = df.dropna(subset=['date', 'predicted_booked'])
        
        return df
        
    except Exception as e:
        st.error(f"Error loading forecast data: {str(e)}")
        return pd.DataFrame()

def get_actual_olb_for_comparison(sf, start_date, end_date):
    """Get actual OLB data for comparison with forecast"""
    
    start_str = start_date.strftime('%Y-%m-%d')
    end_str = end_date.strftime('%Y-%m-%d')
    
    try:
        # Get actual OLB bookings by date
        actual_olb_query = f"""
            SELECT 
                DAY_ONLY(CreatedDate) as booking_date,
                COUNT(Id) as actual_count
            FROM Online_Bookings__c 
            WHERE CreatedDate >= {start_str}T00:00:00Z 
            AND CreatedDate <= {end_str}T23:59:59Z
            AND AFL_UTM_Medium__c = 'Paid Search'
            GROUP BY DAY_ONLY(CreatedDate)
            ORDER BY DAY_ONLY(CreatedDate)
        """
        
        result = sf.query_all(actual_olb_query)
        
        if result['records']:
            df = pd.DataFrame(result['records'])
            
            # Clean up the data
            if 'attributes' in df.columns:
                df = df.drop('attributes', axis=1)
            
            # Convert date and ensure it's properly formatted
            df['booking_date'] = pd.to_datetime(df['booking_date'])
            df['actual_count'] = pd.to_numeric(df['actual_count'], errors='coerce').fillna(0)
            
            return df
        else:
            return pd.DataFrame()
            
    except Exception as e:
        st.warning(f"Could not fetch actual OLB data: {str(e)}")
        return pd.DataFrame()

def create_olb_forecast_comparison(sf, start_date, end_date):
    """Create comparison between actual and forecast OLB data"""
    
    # Load forecast data
    forecast_df = load_olb_forecast_data()
    if forecast_df.empty:
        st.error("No forecast data available")
        return None
    
    # Get actual OLB data
    actual_df = get_actual_olb_for_comparison(sf, start_date, end_date)
    
    # Filter forecast data to match selected date range
    forecast_filtered = forecast_df[
        (forecast_df['date'] >= pd.to_datetime(start_date)) & 
        (forecast_df['date'] <= pd.to_datetime(end_date))
    ].copy()
    
    if forecast_filtered.empty:
        st.warning(f"No forecast data available for selected period ({start_date} to {end_date})")
        return None
    
    # Create date range for comparison
    date_range = pd.date_range(start=start_date, end=end_date, freq='D')
    comparison_data = []
    
    for single_date in date_range:
        # Get actual count for this date
        actual_count = 0
        if not actual_df.empty:
            actual_row = actual_df[actual_df['booking_date'].dt.date == single_date.date()]
            if not actual_row.empty:
                actual_count = actual_row['actual_count'].iloc[0]
        
        # Get forecast count for this date
        forecast_count = 0
        lower_bound = 0
        upper_bound = 0
        if not forecast_filtered.empty:
            forecast_row = forecast_filtered[forecast_filtered['date'].dt.date == single_date.date()]
            if not forecast_row.empty:
                forecast_count = forecast_row['predicted_booked'].iloc[0]
                lower_bound = forecast_row['lower_bound'].iloc[0]
                upper_bound = forecast_row['upper_bound'].iloc[0]
        
        comparison_data.append({
            'date': single_date.strftime('%Y-%m-%d'),
            'actual_olb': actual_count,
            'forecast_olb': forecast_count,
            'lower_bound': lower_bound,
            'upper_bound': upper_bound
        })
    
    comparison_df = pd.DataFrame(comparison_data)
    
    return comparison_df

def display_olb_forecast_comparison(sf, start_date, end_date):
    """Display the OLB forecast vs actual comparison visualization"""
    
    st.subheader("📊 OLB Bookings: Actual vs Forecast Comparison")
    
    with st.spinner("Loading forecast comparison data..."):
        comparison_df = create_olb_forecast_comparison(sf, start_date, end_date)
    
    if comparison_df is None or comparison_df.empty:
        st.info("No comparison data available for the selected period")
        return
    
    # Calculate summary metrics
    total_actual = comparison_df['actual_olb'].sum()
    total_forecast = comparison_df['forecast_olb'].sum()
    accuracy = (1 - abs(total_actual - total_forecast) / total_forecast * 100) if total_forecast > 0 else 0
    variance = total_actual - total_forecast
    
    # Display summary metrics
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("Total Actual OLB", f"{total_actual:,}")
    
    with col2:
        st.metric("Total Forecast OLB", f"{total_forecast:,}")
    
    with col3:
        variance_delta = f"+{variance:,}" if variance >= 0 else f"{variance:,}"
        st.metric("Variance", variance_delta, help="Actual - Forecast")
    
    with col4:
        accuracy_color = "normal"
        if accuracy >= 90:
            accuracy_color = "normal"
        elif accuracy >= 75:
            accuracy_color = "normal" 
        else:
            accuracy_color = "inverse"
        
        st.metric("Forecast Accuracy", f"{accuracy:.1f}%", help="How close forecast was to actual")
    
    # Create bar chart comparison
    fig = go.Figure()
    
    # Add actual OLB bars
    fig.add_trace(go.Bar(
        x=comparison_df['date'],
        y=comparison_df['actual_olb'],
        name='Actual OLB',
        marker_color='#1f77b4',
        text=comparison_df['actual_olb'],
        textposition='auto'
    ))
    
    # Add forecast OLB bars
    fig.add_trace(go.Bar(
        x=comparison_df['date'],
        y=comparison_df['forecast_olb'],
        name='Forecast OLB',
        marker_color='#ff7f0e',
        text=comparison_df['forecast_olb'],
        textposition='auto',
        opacity=0.7
    ))
    
    # Add error bars for forecast confidence intervals
    fig.add_trace(go.Scatter(
        x=comparison_df['date'],
        y=comparison_df['upper_bound'],
        fill=None,
        mode='lines',
        line_color='rgba(255,127,14,0)',
        showlegend=False,
        hoverinfo='skip'
    ))
    
    fig.add_trace(go.Scatter(
        x=comparison_df['date'],
        y=comparison_df['lower_bound'],
        fill='tonexty',
        mode='lines',
        line_color='rgba(255,127,14,0)',
        name='Forecast Range',
        fillcolor='rgba(255,127,14,0.2)',
        hovertemplate='<b>Forecast Range</b><br>' +
                     'Date: %{x}<br>' +
                     'Lower: %{y}<br>' +
                     '<extra></extra>'
    ))
    
    fig.update_layout(
        title='Daily OLB Bookings: Actual vs Forecast',
        xaxis_title='Date',
        yaxis_title='Number of Bookings',
        hovermode='x unified',
        height=500,
        barmode='group',
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1
        )
    )
    
    # Rotate x-axis labels if many dates
    if len(comparison_df) > 7:
        fig.update_xaxes(tickangle=45)
    
    st.plotly_chart(fig, use_container_width=True)
    
    # Show detailed comparison table
    with st.expander("📋 Detailed Daily Comparison"):
        # Format the data for display
        display_df = comparison_df.copy()
        display_df['date'] = pd.to_datetime(display_df['date']).dt.strftime('%Y-%m-%d')
        display_df['variance'] = display_df['actual_olb'] - display_df['forecast_olb']
        display_df['accuracy'] = (
            100 - abs(display_df['variance']) / display_df['forecast_olb'] * 100
        ).round(1)
        display_df.loc[display_df['forecast_olb'] == 0, 'accuracy'] = 0
        
        # Rename columns for display
        display_df = display_df.rename(columns={
            'date': 'Date',
            'actual_olb': 'Actual OLB',
            'forecast_olb': 'Forecast OLB',
            'variance': 'Variance',
            'accuracy': 'Daily Accuracy %',
            'lower_bound': 'Forecast Lower',
            'upper_bound': 'Forecast Upper'
        })
        
        st.dataframe(display_df, use_container_width=True)
    
    # Download option
    csv_data = comparison_df.to_csv(index=False)
    st.download_button(
        "⬇️ Download Comparison Data",
        data=csv_data.encode("utf-8"),
        file_name=f"olb_actual_vs_forecast_{start_date}_{end_date}.csv",
        mime="text/csv"
    )
    
    # Performance insights
    st.markdown("---")
    col1, col2 = st.columns(2)
    
    with col1:
        st.write("**📈 Performance Analysis:**")
        if variance > 0:
            st.success(f"Actual bookings exceeded forecast by {variance:,} bookings")
        elif variance < 0:
            st.warning(f"Actual bookings fell short of forecast by {abs(variance):,} bookings")
        else:
            st.success("Actual bookings matched forecast exactly")
        
        # Daily accuracy insights
        daily_accuracy = display_df['Daily Accuracy %'].mean()
        if daily_accuracy >= 90:
            st.success(f"High forecast accuracy: {daily_accuracy:.1f}% average")
        elif daily_accuracy >= 75:
            st.info(f"Good forecast accuracy: {daily_accuracy:.1f}% average")
        else:
            st.warning(f"Forecast accuracy needs improvement: {daily_accuracy:.1f}% average")
    
    with col2:
        st.write("**🎯 Key Insights:**")
        st.write(f"• Total period: {len(comparison_df)} days")
        st.write(f"• Average actual: {total_actual/len(comparison_df):.1f} bookings/day")
        st.write(f"• Average forecast: {total_forecast/len(comparison_df):.1f} bookings/day")
        
        # Best and worst performing days
        if len(comparison_df) > 1:
            best_day = display_df.loc[display_df['Daily Accuracy %'].idxmax()]
            worst_day = display_df.loc[display_df['Daily Accuracy %'].idxmin()]
            st.write(f"• Best forecast day: {best_day['Date']} ({best_day['Daily Accuracy %']:.1f}%)")
            st.write(f"• Worst forecast day: {worst_day['Date']} ({worst_day['Daily Accuracy %']:.1f}%)")
    
    return comparison_df


import pandas as pd
import streamlit as st
import re

def get_london_area_from_postcode(postcode):
    """Map postcode to London area based on the provided logic"""
    if not postcode:
        return "Unknown"
    
    # Extract postcode prefix (e.g., "SW1A" from "SW1A 1AA")
    postcode_clean = postcode.upper().strip().replace(' ', '')
    postcode_prefix = re.sub(r'\d.*', '', postcode_clean)
    
    central_london = [
        "E1", "E1W", "E2", "EC1A", "EC1M", "EC1N", "EC1R", "EC1V", "EC1Y", 
        "EC2A", "EC2M", "EC2N", "EC2P", "EC2R", "EC2V", "EC2Y", "EC3A", "EC3M", 
        "EC3N", "EC3P", "EC3R", "EC3V", "EC4A", "EC4M", "EC4N", "EC4R", "EC4V", 
        "EC4Y", "N1", "N1C", "NW1", "SE1", "SE11", "SW1A", "SW1E", "SW1H", "SW1P", 
        "SW1V", "SW1W", "SW1X", "SW1Y", "W1B", "W1C", "W1D", "W1F", "W1G", "W1H", 
        "W1J", "W1K", "W1S", "W1T", "W1U", "W1W", "WC1A", "WC1B", "WC1E", "WC1H", 
        "WC1N", "WC1R", "WC1V", "WC1X", "WC2A", "WC2B", "WC2E", "WC2H", "WC2N", 
        "WC2R"
    ]
    
    inner_london = [
        "E3", "E5", "E8", "E9", "E10", "E14", "E15", "E20", "N4", "N5", "N6", 
        "N7", "N8", "N15", "N16", "N19", "NW3", "NW5", "NW6", "NW8", "SE4", "SE5", 
        "SE8", "SE14", "SE15", "SE16", "SE17", "SW2", "SW3", "SW4", "SW5", "SW6", 
        "SW7", "SW8", "SW9", "SW10", "SW11", "SW12", "SW18", "W2", "W8", "W9", 
        "W10", "W11", "W14", "SW13", "SW14", "SW15", "SW16", "SW17", "SW19", "SW20"
    ]
    
    # Check if it matches any London area
    if postcode_prefix in central_london:
        return "Central London"
    elif postcode_prefix in inner_london:
        return "Inner London"
    else:
        # Return the actual city/area name instead of generic "Outer London/Other"
        return postcode_clean  # Return the actual postcode for non-London areas


def process_google_ads_data(uploaded_file, start_date, end_date):
    """Process uploaded Google Ads data and extract Impressions, Clicks, and Conversions"""
    if not uploaded_file:
        return pd.DataFrame()
    
    try:
        # Read the file based on extension
        if uploaded_file.name.endswith('.xlsx'):
            df = pd.read_excel(uploaded_file)
        else:
            df = pd.read_csv(uploaded_file)
        
        # Print original columns for debugging
        st.write("Original columns:", df.columns.tolist())
        
        # Standardize column names - updated mapping based on your data
        column_mapping = {
            'Day': 'Date',
            'Campaign': 'Campaign',
            'Conversions': 'Conversions',
            'Impr.': 'Impressions',
            'Impressions': 'Impressions',
            'CTR': 'CTR',
            'Currency code': 'Currency',
            'Cost': 'Cost',
            'Clicks': 'Clicks'
        }
        
        # Apply column mapping
        df_renamed = df.rename(columns=column_mapping)
        
        # Ensure we have the required columns
        required_columns = ['Date', 'Campaign', 'Impressions', 'Clicks', 'Conversions', 'Cost']
        missing_columns = [col for col in required_columns if col not in df_renamed.columns]
        
        if missing_columns:
            st.warning(f"Missing columns in uploaded data: {missing_columns}")
            # Show available columns to help user
            st.write("Available columns after mapping:", df_renamed.columns.tolist())
        
        # Convert Date column to datetime
        df_renamed['Date'] = pd.to_datetime(df_renamed['Date'], errors='coerce')
        
        # Filter by date range
        df_filtered = df_renamed[
            (df_renamed['Date'] >= pd.to_datetime(start_date)) & 
            (df_renamed['Date'] <= pd.to_datetime(end_date))
        ]
        
        # Convert numeric columns to proper data types
        numeric_columns = ['Impressions', 'Clicks', 'Conversions', 'Cost']
        for col in numeric_columns:
            if col in df_filtered.columns:
                df_filtered[col] = pd.to_numeric(df_filtered[col], errors='coerce').fillna(0)
        
        # Add CTR calculation if not present
        if 'CTR' not in df_filtered.columns and 'Impressions' in df_filtered.columns and 'Clicks' in df_filtered.columns:
            df_filtered['CTR'] = (df_filtered['Clicks'] / df_filtered['Impressions'] * 100).round(2)
        
        # Add Conversion Rate calculation
        if 'Conversion_Rate' not in df_filtered.columns and 'Conversions' in df_filtered.columns and 'Clicks' in df_filtered.columns:
            df_filtered['Conversion_Rate'] = (df_filtered['Conversions'] / df_filtered['Clicks'] * 100).round(2)
        
        # Add Cost per Conversion
        if 'Cost_Per_Conversion' not in df_filtered.columns and 'Cost' in df_filtered.columns and 'Conversions' in df_filtered.columns:
            df_filtered['Cost_Per_Conversion'] = (df_filtered['Cost'] / df_filtered['Conversions']).round(2)
            df_filtered['Cost_Per_Conversion'] = df_filtered['Cost_Per_Conversion'].replace([float('inf'), -float('inf')], 0)
        
        st.success(f"Successfully processed {len(df_filtered)} rows of Google Ads data")
        
        return df_filtered
        
    except Exception as e:
        st.error(f"Error processing Google Ads data: {str(e)}")
        st.write("Please ensure your file has the following columns: Day, Campaign, Impressions, Clicks, Conversions, Cost")
        return pd.DataFrame()

def get_google_ads_summary(df_ads):
    """Get summary metrics from Google Ads data"""
    if df_ads.empty:
        return {}
    
    total_impressions = df_ads['Impressions'].sum() if 'Impressions' in df_ads.columns else 0
    total_clicks = df_ads['Clicks'].sum() if 'Clicks' in df_ads.columns else 0
    total_conversions = df_ads['Conversions'].sum() if 'Conversions' in df_ads.columns else 0
    total_cost = df_ads['Cost'].sum() if 'Cost' in df_ads.columns else 0
    
    summary = {
        'Total_Impressions': int(total_impressions),
        'Total_Clicks': int(total_clicks),
        'Total_Conversions': int(total_conversions),
        'Total_Cost': round(total_cost, 2),
        # Calculate proper CTR from totals, not average of individual CTRs
        'Overall_CTR': round((total_clicks / total_impressions * 100), 2) if total_impressions > 0 else 0,
        # Calculate proper Conversion Rate from totals
        'Overall_Conversion_Rate': round((total_conversions / total_clicks * 100), 2) if total_clicks > 0 else 0,
        'Cost_Per_Click': round(total_cost / total_clicks, 2) if total_clicks > 0 else 0,
        'Cost_Per_Conversion': round(total_cost / total_conversions, 2) if total_conversions > 0 else 0
    }
    
    return summary

def get_google_ads_daily_breakdown(df_ads):
    """Create daily breakdown of Google Ads metrics"""
    if df_ads.empty:
        return pd.DataFrame()
    
    daily_breakdown = df_ads.groupby('Date').agg({
        'Impressions': 'sum',
        'Clicks': 'sum',
        'Conversions': 'sum',
        'Cost': 'sum'
    }).reset_index()
    
    # Calculate daily CTR and Conversion Rate
    daily_breakdown['CTR'] = (daily_breakdown['Clicks'] / daily_breakdown['Impressions'] * 100).round(2)
    daily_breakdown['Conversion_Rate'] = (daily_breakdown['Conversions'] / daily_breakdown['Clicks'] * 100).round(2)
    daily_breakdown['Cost_Per_Conversion'] = (daily_breakdown['Cost'] / daily_breakdown['Conversions']).round(2)
    daily_breakdown['Cost_Per_Click'] = (daily_breakdown['Cost'] / daily_breakdown['Clicks']).round(2)
    
    # Replace infinite values with 0
    daily_breakdown = daily_breakdown.replace([float('inf'), -float('inf')], 0)
    
    return daily_breakdown

# ----------------- NEW CLIENTS QUERY FUNCTION -----------------
def get_new_clients_count(sf, query_date):
    """Get count of new PPC clients for a specific date"""
    
    date_str = query_date.strftime('%Y-%m-%d')
    next_date_str = (query_date + timedelta(days=1)).strftime('%Y-%m-%d')
    
    new_clients = {
        'OLB_New_Clients': 0,
        'Call_New_Clients': 0
    }
    
    # Query for OLB New Clients
    try:
        olb_new_clients_query = f"""
            SELECT COUNT(Id)
            FROM WorkOrder
            WHERE DAY_ONLY(Job__r.CreatedDate) = {date_str}
            AND DAY_ONLY(Account.CreatedDate) = {date_str}
            AND Id IN (
                SELECT Work_Order__c
                FROM Online_Bookings__c
                WHERE AFL_UTM_Medium__c LIKE '%Paid Search%'
            )
        """
        
        result = sf.query(olb_new_clients_query)
        
        # COUNT queries return the count in 'expr0' field of the first record
        if result['records'] and len(result['records']) > 0:
            new_clients['OLB_New_Clients'] = result['records'][0].get('expr0', 0)
        else:
            new_clients['OLB_New_Clients'] = 0
            
    except Exception as e:
        # Try alternative query structure
        try:
            alt_query = f"""
                SELECT COUNT(Id) cnt
                FROM WorkOrder
                WHERE DAY_ONLY(Job__r.CreatedDate) = {date_str}
                AND DAY_ONLY(Account.CreatedDate) = {date_str}
                AND Id IN (
                    SELECT Work_Order__c
                    FROM Online_Bookings__c
                    WHERE AFL_UTM_Medium__c = 'Paid Search'
                )
            """
            result = sf.query(alt_query)
            if result['records'] and len(result['records']) > 0:
                new_clients['OLB_New_Clients'] = result['records'][0].get('cnt', 0)
        except:
            st.warning(f"Could not fetch OLB new clients for {date_str}: {str(e)}")
    
    # Query for Call New Clients
    try:
        # Using the provided query adapted for the specific date
        call_new_clients_query = f"""
            SELECT COUNT(Name)
            FROM RTap__ResponseTap_Call__c  
            WHERE DAY_ONLY(CreatedDate) = {date_str}
            AND Predicted_Summary__c = 'Booked'
            AND Predicted_Contact_Purpose__c = 'New Client'
            AND RTap__Medium__c = 'Paid Search'
        """
        
        result = sf.query(call_new_clients_query)
        
        # COUNT queries return the count in 'expr0' field of the first record
        if result['records'] and len(result['records']) > 0:
            new_clients['Call_New_Clients'] = result['records'][0].get('expr0', 0)
        else:
            new_clients['Call_New_Clients'] = 0
            
    except Exception as e:
        # Try with alias for better field naming
        try:
            alt_call_query = f"""
                SELECT COUNT(Name) cnt
                FROM RTap__ResponseTap_Call__c  
                WHERE DAY_ONLY(CreatedDate) = {date_str}
                AND Predicted_Summary__c = 'Booked'
                AND Predicted_Contact_Purpose__c = 'New Client'
                AND RTap__Medium__c = 'Paid Search'
            """
            result = sf.query(alt_call_query)
            if result['records'] and len(result['records']) > 0:
                new_clients['Call_New_Clients'] = result['records'][0].get('cnt', 0)
        except:
            st.warning(f"Could not fetch Call new clients for {date_str}: {str(e)}")
    
    return new_clients

# ----------------- SINGLE DAY OLB QUERY FUNCTION -----------------
def get_single_day_olb_count(sf, query_date):
    """Get OLB count for a single specific date"""
    
    date_str = query_date.strftime('%Y-%m-%d')
    next_date_str = (query_date + timedelta(days=1)).strftime('%Y-%m-%d')
    
    try:
        olb_query = f"""
            SELECT COUNT(Id)
            FROM Online_Bookings__c 
            WHERE CreatedDate >= {date_str}T00:00:00Z 
            AND CreatedDate < {next_date_str}T00:00:00Z
            AND AFL_UTM_Medium__c = 'Paid Search'
        """
        
        result = sf.query(olb_query)
        
        if result['records'] and len(result['records']) > 0:
            count_value = result['records'][0].get('expr0', 0)
            if count_value is None:
                count_value = result['records'][0].get('cnt', 0)
            return count_value if count_value is not None else 0
        else:
            return 0
            
    except Exception as e:
        st.warning(f"Could not fetch OLB data for {date_str}: {str(e)}")
        return 0
    
# ----------------- QUERY FUNCTIONS -----------------
def get_daily_breakdown(sf, start_date, end_date):
    """Fetch daily breakdown of all metrics"""
    
    # Format dates for SOQL
    start_str = start_date.strftime('%Y-%m-%d')
    end_str = end_date.strftime('%Y-%m-%d')
    
    # Initialize data structure for each day
    date_range = pd.date_range(start=start_date, end=end_date, freq='D')
    daily_data = {}
    for date in date_range:
        date_str = date.strftime('%Y-%m-%d')
        daily_data[date_str] = {
            'Date': date_str,
            'All Calls': 0,
            'PPC Calls': 0,
            'PPC Booking Opps': 0,
            'PPC Calls Booked': 0,
            'PPC OLB': 0,  # Initialize PPC OLB here
            'PPC New Clients': 0
        }
    
    # Query 1: Get ALL calls by date
    try:
        all_calls_query = f"""
            SELECT Call_Date__c, COUNT(Id) cnt
            FROM RTap__ResponseTap_Call__c 
            WHERE Call_Date__c >= {start_str} 
            AND Call_Date__c <= {end_str}
            GROUP BY Call_Date__c
        """
        result = sf.query_all(all_calls_query)
        for record in result['records']:
            if record['Call_Date__c'] in daily_data:
                daily_data[record['Call_Date__c']]['All Calls'] = record['cnt']
    except Exception as e:
        st.warning(f"Could not fetch all calls: {str(e)}")
    
    # Query 2: Get PPC calls by date
    try:
        ppc_calls_query = f"""
            SELECT Call_Date__c, COUNT(Id) cnt
            FROM RTap__ResponseTap_Call__c 
            WHERE Call_Date__c >= {start_str} 
            AND Call_Date__c <= {end_str}
            AND RTap__Medium__c = 'Paid Search'
            GROUP BY Call_Date__c
        """
        result = sf.query_all(ppc_calls_query)
        for record in result['records']:
            if record['Call_Date__c'] in daily_data:
                daily_data[record['Call_Date__c']]['PPC Calls'] = record['cnt']
    except Exception as e:
        st.warning(f"Could not fetch PPC calls: {str(e)}")
    
    # Query 3: Get PPC Booking Opportunities by date
    try:
        booking_opps_query = f"""
            SELECT Call_Date__c, COUNT(Id) cnt
            FROM RTap__ResponseTap_Call__c 
            WHERE Call_Date__c >= {start_str} 
            AND Call_Date__c <= {end_str}
            AND RTap__Medium__c = 'Paid Search'
            AND Predicted_Type_of_Call__c LIKE '%Booking Opportunity%'
            GROUP BY Call_Date__c
        """
        result = sf.query_all(booking_opps_query)
        for record in result['records']:
            if record['Call_Date__c'] in daily_data:
                daily_data[record['Call_Date__c']]['PPC Booking Opps'] = record['cnt']
    except Exception as e:
        st.warning(f"Could not fetch booking opportunities: {str(e)}")
    
    # Query 4: Get PPC Calls Booked by date
    try:
        calls_booked_query = f"""
            SELECT Call_Date__c, COUNT(Id) cnt
            FROM RTap__ResponseTap_Call__c 
            WHERE Call_Date__c >= {start_str} 
            AND Call_Date__c <= {end_str}
            AND RTap__Medium__c = 'Paid Search'
            AND Predicted_Summary__c = 'Booked'
            GROUP BY Call_Date__c
        """
        result = sf.query_all(calls_booked_query)
        for record in result['records']:
            if record['Call_Date__c'] in daily_data:
                daily_data[record['Call_Date__c']]['PPC Calls Booked'] = record['cnt']
    except Exception as e:
        st.warning(f"Could not fetch calls booked: {str(e)}")
    
    # Query 5: Get PPC OLB by date  
    try:
        # For OLB, we need to convert CreatedDate to date format
        for single_date in date_range:
            date_str = single_date.strftime('%Y-%m-%d')
            next_date = (single_date + timedelta(days=1)).strftime('%Y-%m-%d')
            
            olb_query = f"""
                SELECT COUNT(Id) cnt
                FROM Online_Bookings__c 
                WHERE CreatedDate >= {date_str}T00:00:00Z 
                AND CreatedDate < {next_date}T00:00:00Z
                AND AFL_UTM_Medium__c = 'Paid Search'
            """
            
            result = sf.query(olb_query)
            
            # Fix: Get the actual count value, not just checking if > 0
            if result['records'] and len(result['records']) > 0:
                # COUNT queries return the count in 'expr0' field
                count_value = result['records'][0].get('expr0', 0)
                if count_value is None:
                    # Try with 'cnt' alias
                    count_value = result['records'][0].get('cnt', 0)
                daily_data[date_str]['PPC OLB'] = count_value if count_value is not None else 0
            
            # Get new clients for this date
            new_clients = get_new_clients_count(sf, single_date)
            daily_data[date_str]['PPC New Clients'] = new_clients['OLB_New_Clients'] + new_clients['Call_New_Clients']
                
    except Exception as e:
        st.warning(f"Could not fetch OLB data: {str(e)}")
    
    # Convert to DataFrame
    if daily_data:
        df = pd.DataFrame(list(daily_data.values()))
        df['Date'] = pd.to_datetime(df['Date'])
        df = df.sort_values('Date')
        df['Total PPC Bookings'] = df['PPC Calls Booked'] + df['PPC OLB']
        return df
    else:
        return pd.DataFrame()

def get_summary_kpis(sf, start_date, end_date):
    """Get summary KPIs using the working queries"""
    
    start_str = start_date.strftime('%Y-%m-%d')
    end_str = end_date.strftime('%Y-%m-%d')
    
    QUERIES = {
        "All Calls": f"""
            SELECT Id 
            FROM RTap__ResponseTap_Call__c 
            WHERE Call_Date__c >= {start_str} AND Call_Date__c <= {end_str}
        """,
        "PPC Calls": f"""
            SELECT Id 
            FROM RTap__ResponseTap_Call__c 
            WHERE Call_Date__c >= {start_str} AND Call_Date__c <= {end_str}
            AND RTap__Medium__c = 'Paid Search'
        """,
        "PPC OLB": f"""
            SELECT Id, CreatedDate
            FROM Online_Bookings__c 
            WHERE CreatedDate >= {start_str}T00:00:00Z AND CreatedDate <= {end_str}T23:59:59Z
            AND AFL_UTM_Medium__c = 'Paid Search'
        """,
        "PPC Calls Booked": f"""
            SELECT Id 
            FROM RTap__ResponseTap_Call__c 
            WHERE Call_Date__c >= {start_str} AND Call_Date__c <= {end_str}
            AND RTap__Medium__c = 'Paid Search'
            AND Predicted_Summary__c = 'Booked'
        """
    }
    
    results = {}
    
    for label, q in QUERIES.items():
        try:
            res = sf.query_all(q)
            results[label] = len(res["records"])
        except Exception as e:
            results[label] = 0
            st.warning(f"Query failed for {label}: {e}")
    
    # Get combined booking opportunities (Call + OLB)
    results["PPC Booking Opps"] = get_booking_opportunities(sf, start_date, end_date)
    
    # Get new clients count
    total_new_clients = 0
    date_range = pd.date_range(start=start_date, end=end_date, freq='D')
    for single_date in date_range:
        new_clients = get_new_clients_count(sf, single_date)
        total_new_clients += new_clients['OLB_New_Clients'] + new_clients['Call_New_Clients']
    
    results["PPC New Clients"] = total_new_clients
    
    # Derived metrics
    results["Total PPC Bookings"] = results["PPC Calls Booked"] + results["PPC OLB"]
    
    return results

# ----------------- MAIN APP -----------------
if date_mode == "Single Day":
    st.markdown(f"**Date:** {selected_date.strftime('%B %d, %Y')}")
else:
    st.markdown(f"**Date Range:** {start_date.strftime('%B %d, %Y')} to {end_date.strftime('%B %d, %Y')}")

# Initialize Salesforce connection
sf, instance = sf_client()

if sf:
    # Create tabs - Updated with removed Campaign Analysis
    tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs(["📊 Overview", "📈 Daily Breakdown", "📉 Visualizations", "🎯 Google Ads Analysis", "📈 Campaign Analysis", "📋 Raw Data"])
    
    with tab1:
        # Fetch summary KPIs and revenue data
        with st.spinner("Fetching data from Salesforce..."):
            kpis = get_summary_kpis(sf, start_date, end_date)
            
            # Fetch PPC revenue data for ROI calculation
            olb_revenue, olb_revenue_count, olb_revenue_df = get_ppc_olb_revenue(sf, start_date, end_date)
            rtc_revenue, rtc_revenue_count, rtc_revenue_df = get_ppc_rtc_revenue(sf, start_date, end_date)
            
            total_ppc_revenue = olb_revenue + rtc_revenue
            total_revenue_records = olb_revenue_count + rtc_revenue_count
            
        # Process Google Ads data if uploaded
        df_ads = pd.DataFrame()
        ads_summary = {}
        roi = 0
        roas = 0
        if uploaded_file:
            df_ads = process_google_ads_data(uploaded_file, start_date, end_date)
            if not df_ads.empty:
                ads_summary = get_google_ads_summary(df_ads)
                # Calculate ROI
                ppc_spend = ads_summary.get('Total_Cost', 0)
                if ppc_spend > 0:
                    roi = calculate_roi(total_ppc_revenue, ppc_spend)
        
        # Calculate ROAS (Revenue per Booking)
        if kpis['Total PPC Bookings'] > 0:
            roas = calculate_roas(total_ppc_revenue, kpis['Total PPC Bookings'])
                
        # Display KPIs
        st.subheader("⚡ Key Performance Indicators")
        
        # First row of KPIs - Salesforce metrics
        col1, col2, col3, col4, col5 = st.columns(5)
        with col1:
            st.metric("All Calls", f"{kpis['All Calls']:,}")
        with col2:
            st.metric("PPC Calls", f"{kpis['PPC Calls']:,}")
        with col3:
            st.metric("PPC Booking Opps", f"{kpis['PPC Booking Opps']:,}")
        with col4:
            st.metric("PPC Calls Booked", f"{kpis['PPC Calls Booked']:,}")
        with col5:
            st.metric("PPC New Clients", f"{kpis['PPC New Clients']:,}")
        
        # Second row - Mixed metrics including revenue and ROI
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("PPC OLB", f"{kpis['PPC OLB']:,}")
        with col2:
            st.metric("Total PPC Bookings", f"{kpis['Total PPC Bookings']:,}")
        with col3:
            st.metric("Total PPC Revenue", f"£{total_ppc_revenue:,.2f}")
        with col4:
            if ads_summary and total_ppc_revenue > 0 and ads_summary.get('Total_Cost', 0) > 0:
                st.metric("ROI", f"{roi:.2f}", help="Return on Investment: Revenue ÷ Spend (e.g., 2.5 = £2.50 generated per £1 spent)")
            else:
                if not ads_summary:
                    st.metric("ROI", "No Google Ads data", help="Upload Google Ads data to calculate ROI")
                elif total_ppc_revenue <= 0:
                    st.metric("ROI", "No revenue data", help="No PPC revenue found for the selected period")
                elif ads_summary.get('Total_Cost', 0) <= 0:
                    st.metric("ROI", "No spend data", help="No Google Ads spend found")
                else:
                    st.metric("ROI", "Unable to calculate", help="Check data availability")
        
        # Third row - Revenue breakdown and conversion metrics
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("OLB Revenue", f"£{olb_revenue:,.2f}", help=f"From {olb_revenue_count} completed work orders")
        with col2:
            st.metric("RTC Revenue", f"£{rtc_revenue:,.2f}", help=f"From {rtc_revenue_count} booked calls")
        with col3:
            conversion_rate = (kpis['PPC Calls Booked'] / kpis['PPC Calls'] * 100) if kpis['PPC Calls'] > 0 else 0
            st.metric("Call Conversion", f"{conversion_rate:.1f}%")
        with col4:
            if total_ppc_revenue > 0 and kpis['Total PPC Bookings'] > 0:
                st.metric("ROAS", f"£{roas:.2f}", help="Revenue per Booking: Total Revenue ÷ Total Bookings")
            else:
                st.metric("ROAS", "No data", help="Need both revenue and booking data to calculate ROAS")
        
        # Fourth row - Google Ads cost metrics
        if ads_summary:
            col1, col2, col3, col4 = st.columns(4)
            with col1:
                st.metric("Cost per Click", f"£{ads_summary['Cost_Per_Click']:.2f}")
            with col2:
                st.metric("Cost per Conversion", f"£{ads_summary['Cost_Per_Conversion']:.2f}")
            with col3:
                cost_per_booking = ads_summary['Total_Cost'] / kpis['Total PPC Bookings'] if kpis['Total PPC Bookings'] > 0 else 0
                st.metric("Cost per Booking", f"£{cost_per_booking:.2f}")
            with col4:
                # Calculate efficiency ratio
                if kpis['Total PPC Bookings'] > 0:
                    efficiency = ads_summary['Total_Conversions'] / kpis['Total PPC Bookings']
                    st.metric("Ads to SF Efficiency", f"{efficiency:.2f}:1")
                else:
                    st.metric("Ads to SF Efficiency", "N/A")
        
        # Google Ads specific metrics (if data available)
        if ads_summary:
            st.markdown("---")
            st.subheader("Google Ads Performance")
            
            col1, col2, col3, col4, col5 = st.columns(5)
            with col1:
                st.metric("Impressions", f"{ads_summary['Total_Impressions']:,}")
            with col2:
                st.metric("Clicks", f"{ads_summary['Total_Clicks']:,}")
            with col3:
                st.metric("Conversions", f"{ads_summary['Total_Conversions']:,}")
            with col4:
                st.metric("CTR", f"{ads_summary['Overall_CTR']:.2f}%")
            with col5:
                st.metric("Total Spend", f"£{ads_summary['Total_Cost']:,.2f}")
        
        # ROI and ROAS Analysis Section
        if total_ppc_revenue > 0:
            st.markdown("---")
            st.subheader("📈 ROI & ROAS Analysis")
            
            col1, col2, col3 = st.columns(3)
            
            with col1:
                st.write("**Revenue Breakdown:**")
                revenue_data = {
                    'Source': ['OLB Revenue', 'RTC Revenue', 'Total'],
                    'Amount': [f"£{olb_revenue:,.2f}", f"£{rtc_revenue:,.2f}", f"£{total_ppc_revenue:,.2f}"],
                    'Records': [olb_revenue_count, rtc_revenue_count, total_revenue_records]
                }
                revenue_df = pd.DataFrame(revenue_data)
                st.dataframe(revenue_df, use_container_width=True, hide_index=True)
            
            with col2:
                if ads_summary:
                    st.write("**ROI Calculation:**")
                    ppc_spend = ads_summary['Total_Cost']
                    st.write(f"Revenue: £{total_ppc_revenue:,.2f}")
                    st.write(f"Spend: £{ppc_spend:,.2f}")
                    st.write(f"ROI: {roi:.2f}")
                    
                    # ROI interpretation
                    if roi >= 3.0:
                        st.success(f"🎉 Excellent ROI! Every £1 spent generates £{roi:.2f}")
                    elif roi >= 2.0:
                        st.success(f"✅ Great ROI! Every £1 spent generates £{roi:.2f}")
                    elif roi >= 1.0:
                        st.success(f"✅ Positive ROI! Breaking even and generating £{roi:.2f} per £1 spent")
                    elif roi >= 0.5:
                        st.warning(f"⚠️ Low ROI - Only generating £{roi:.2f} per £1 spent")
                    else:
                        st.error(f"❌ Negative ROI - Only generating £{roi:.2f} per £1 spent")
                else:
                    st.info("Upload Google Ads data to see ROI calculation")
            
            with col3:
                st.write("**ROAS Calculation:**")
                st.write(f"Revenue: £{total_ppc_revenue:,.2f}")
                st.write(f"Total Bookings: {kpis['Total PPC Bookings']}")
                st.write(f"ROAS: £{roas:.2f}")
                
                # ROAS interpretation
                if roas >= 500:
                    st.success(f"🎉 Excellent! £{roas:.2f} revenue per booking")
                elif roas >= 300:
                    st.success(f"✅ Great! £{roas:.2f} revenue per booking")
                elif roas >= 150:
                    st.success(f"✅ Good! £{roas:.2f} revenue per booking")
                elif roas >= 50:
                    st.warning(f"⚠️ Low revenue per booking: £{roas:.2f}")
                else:
                    st.error(f"❌ Very low revenue per booking: £{roas:.2f}")
        
        # Summary table
        st.markdown("---")
        st.subheader("📋 Summary Table")
        
        # Create comprehensive summary including Google Ads data and revenue
        summary_data = []
        
        # Add Salesforce metrics
        for metric, count in kpis.items():
            summary_data.append({"Metric": metric, "Count": count})
        
        # Add revenue metrics
        summary_data.extend([
            {"Metric": "OLB Revenue", "Count": f"£{olb_revenue:,.2f}"},
            {"Metric": "RTC Revenue", "Count": f"£{rtc_revenue:,.2f}"},
            {"Metric": "Total PPC Revenue", "Count": f"£{total_ppc_revenue:,.2f}"},
            {"Metric": "Revenue Records", "Count": total_revenue_records},
            {"Metric": "ROAS (Revenue per Booking)", "Count": f"£{roas:.2f}"}
        ])
        
        # Add Google Ads metrics if available
        if ads_summary:
            summary_data.extend([
                {"Metric": "GA Impressions", "Count": ads_summary['Total_Impressions']},
                {"Metric": "GA Clicks", "Count": ads_summary['Total_Clicks']},
                {"Metric": "GA Conversions", "Count": ads_summary['Total_Conversions']},
                {"Metric": "GA Total Spend", "Count": f"£{ads_summary['Total_Cost']:.2f}"},
                {"Metric": "GA CTR", "Count": f"{ads_summary['Overall_CTR']:.2f}%"},
                {"Metric": "GA Conversion Rate", "Count": f"{ads_summary['Overall_Conversion_Rate']:.2f}%"},
                {"Metric": "GA Cost per Click", "Count": f"£{ads_summary['Cost_Per_Click']:.2f}"},
                {"Metric": "GA Cost per Conversion", "Count": f"£{ads_summary['Cost_Per_Conversion']:.2f}"},
                {"Metric": "ROI", "Count": f"{roi:.2f}"}
            ])
        
        summary_df = pd.DataFrame(summary_data)
        st.dataframe(summary_df, use_container_width=True)
        
        # Download button
        csv = summary_df.to_csv(index=False)
        st.download_button(
            "⬇️ Download Summary CSV",
            data=csv.encode("utf-8"),
            file_name=f"ppc_summary_with_roi_{start_date}_{end_date}.csv",
            mime="text/csv"
        )
    
    with tab2:
        st.subheader("📅 Daily Performance Breakdown")
        
        if date_mode == "Single Day":
            # For single day, show hourly breakdown or detailed metrics
            st.info(f"Detailed breakdown for {selected_date.strftime('%B %d, %Y')}")
            
            with st.spinner("Fetching detailed data..."):
                # Get the single day's metrics using individual queries for accuracy
                single_day_metrics = {}
                
                # Get All Calls for the day
                try:
                    date_str = selected_date.strftime('%Y-%m-%d')
                    all_calls_query = f"""
                        SELECT COUNT(Id) 
                        FROM RTap__ResponseTap_Call__c 
                        WHERE Call_Date__c = {date_str}
                    """
                    result = sf.query(all_calls_query)
                    single_day_metrics['All Calls'] = result['records'][0].get('expr0', 0) if result['records'] else 0
                except:
                    single_day_metrics['All Calls'] = 0
                
                # Get PPC Calls for the day
                try:
                    ppc_calls_query = f"""
                        SELECT COUNT(Id) 
                        FROM RTap__ResponseTap_Call__c 
                        WHERE Call_Date__c = {date_str}
                        AND RTap__Medium__c = 'Paid Search'
                    """
                    result = sf.query(ppc_calls_query)
                    single_day_metrics['PPC Calls'] = result['records'][0].get('expr0', 0) if result['records'] else 0
                except:
                    single_day_metrics['PPC Calls'] = 0
                
                # Get PPC Booking Opps for the day
                try:
                    booking_opps_query = f"""
                        SELECT COUNT(Id) 
                        FROM RTap__ResponseTap_Call__c 
                        WHERE Call_Date__c = {date_str}
                        AND RTap__Medium__c = 'Paid Search'
                        AND Predicted_Type_of_Call__c LIKE '%Booking Opportunity%'
                    """
                    result = sf.query(booking_opps_query)
                    single_day_metrics['PPC Booking Opps'] = result['records'][0].get('expr0', 0) if result['records'] else 0
                except:
                    single_day_metrics['PPC Booking Opps'] = 0
                
                # Get PPC Calls Booked for the day
                try:
                    calls_booked_query = f"""
                        SELECT COUNT(Id) 
                        FROM RTap__ResponseTap_Call__c 
                        WHERE Call_Date__c = {date_str}
                        AND RTap__Medium__c = 'Paid Search'
                        AND Predicted_Summary__c = 'Booked'
                    """
                    result = sf.query(calls_booked_query)
                    single_day_metrics['PPC Calls Booked'] = result['records'][0].get('expr0', 0) if result['records'] else 0
                except:
                    single_day_metrics['PPC Calls Booked'] = 0
                
                # Get PPC OLB for the day - FIXED
                single_day_metrics['PPC OLB'] = get_single_day_olb_count(sf, selected_date)
                
                # Get PPC New Clients for the day
                new_clients = get_new_clients_count(sf, selected_date)
                single_day_metrics['PPC New Clients'] = new_clients['OLB_New_Clients'] + new_clients['Call_New_Clients']
                
                # Calculate total bookings
                single_day_metrics['Total PPC Bookings'] = single_day_metrics['PPC Calls Booked'] + single_day_metrics['PPC OLB']
                
                # Display metrics for the selected day
                col1, col2, col3 = st.columns(3)
                
                with col1:
                    st.metric("All Calls", f"{single_day_metrics['All Calls']:,}")
                    st.metric("PPC Calls", f"{single_day_metrics['PPC Calls']:,}")
                
                with col2:
                    st.metric("PPC Booking Opps", f"{single_day_metrics['PPC Booking Opps']:,}")
                    st.metric("PPC Calls Booked", f"{single_day_metrics['PPC Calls Booked']:,}")
                
                with col3:
                    st.metric("PPC OLB", f"{single_day_metrics['PPC OLB']:,}")
                    st.metric("PPC New Clients", f"{single_day_metrics['PPC New Clients']:,}")
                
                st.markdown("---")
                
                # Try to get hourly breakdown for calls
                try:
                    hourly_query = f"""
                        SELECT 
                            HOUR_IN_DAY(Call_Time__c) hour,
                            COUNT(Id) call_count
                        FROM RTap__ResponseTap_Call__c
                        WHERE Call_Date__c = {selected_date.strftime('%Y-%m-%d')}
                        AND RTap__Medium__c = 'Paid Search'
                        GROUP BY HOUR_IN_DAY(Call_Time__c)
                        ORDER BY HOUR_IN_DAY(Call_Time__c)
                    """
                    
                    result = sf.query(hourly_query)
                    if result['records']:
                        hourly_df = pd.DataFrame(result['records'])
                        if 'attributes' in hourly_df.columns:
                            hourly_df = hourly_df.drop('attributes', axis=1)
                        
                        # Create hourly chart
                        fig = go.Figure()
                        fig.add_trace(go.Bar(
                            x=hourly_df['hour'],
                            y=hourly_df['call_count'],
                            name='PPC Calls by Hour',
                            marker_color='#4F46E5'
                        ))
                        
                        fig.update_layout(
                            title=f'Hourly PPC Call Distribution - {selected_date.strftime("%B %d, %Y")}',
                            xaxis_title='Hour of Day',
                            yaxis_title='Number of Calls',
                            height=400
                        )
                        
                        st.plotly_chart(fig, use_container_width=True)
                except:
                    # If hourly doesn't work, show the summary
                    st.write("### Summary for Selected Date")
                    summary_data = {
                        'Metric': list(single_day_metrics.keys()),
                        'Count': list(single_day_metrics.values())
                    }
                    summary_df = pd.DataFrame(summary_data)
                    st.dataframe(summary_df, use_container_width=True)
                
                # Download option for single day
                single_day_df = pd.DataFrame([single_day_metrics])
                csv = single_day_df.to_csv(index=False)
                st.download_button(
                    "⬇️ Download Day Summary",
                    data=csv.encode("utf-8"),
                    file_name=f"ppc_summary_{selected_date.strftime('%Y-%m-%d')}.csv",
                    mime="text/csv"
                )
                    
        else:
            # Original date range functionality
            with st.spinner("Fetching daily data..."):
                daily_df = get_daily_breakdown(sf, start_date, end_date)
            
            if not daily_df.empty:
                # Display daily data table
                st.dataframe(daily_df, use_container_width=True)
                
                # Download daily data
                csv = daily_df.to_csv(index=False)
                st.download_button(
                    "⬇️ Download Daily Breakdown CSV",
                    data=csv.encode("utf-8"),
                    file_name=f"ppc_daily_{start_date}_{end_date}.csv",
                    mime="text/csv"
                )
                
                # Daily trends chart
                st.markdown("---")
                fig = go.Figure()
                
                fig.add_trace(go.Scatter(
                    x=daily_df['Date'], 
                    y=daily_df['PPC Calls'],
                    mode='lines+markers',
                    name='PPC Calls',
                    line=dict(color='blue', width=2)
                ))
                
                fig.add_trace(go.Scatter(
                    x=daily_df['Date'], 
                    y=daily_df['PPC Booking Opps'],
                    mode='lines+markers',
                    name='PPC Booking Opps',
                    line=dict(color='orange', width=2)
                ))
                
                fig.add_trace(go.Scatter(
                    x=daily_df['Date'], 
                    y=daily_df['Total PPC Bookings'],
                    mode='lines+markers',
                    name='Total PPC Bookings',
                    line=dict(color='green', width=2)
                ))
                
                fig.add_trace(go.Scatter(
                    x=daily_df['Date'], 
                    y=daily_df['PPC New Clients'],
                    mode='lines+markers',
                    name='PPC New Clients',
                    line=dict(color='purple', width=2)
                ))
                
                fig.update_layout(
                    title='Daily PPC Performance Trends',
                    xaxis_title='Date',
                    yaxis_title='Count',
                    hovermode='x unified',
                    height=400
                )
                
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.info("No daily data available for the selected period")
    
    with tab3:
        st.subheader("📊 Performance Visualizations")
        
        if 'kpis' in locals():
            col1, col2 = st.columns(2)
            
            with col1:
                # Pie chart of call distribution
                call_data = {
                    'Type': ['PPC Calls', 'Non-PPC Calls'],
                    'Count': [kpis['PPC Calls'], kpis['All Calls'] - kpis['PPC Calls']]
                }
                df_pie = pd.DataFrame(call_data)
                fig = px.pie(df_pie, values='Count', names='Type', 
                        title='Call Distribution', hole=0.4)
                st.plotly_chart(fig, use_container_width=True)
            
            with col2:
                with st.spinner("Fetching funnel data..."):
                    not_rejected_count = get_not_rejected_bookings(sf, start_date, end_date)

                # Breakdown values
                ppc_calls = kpis['PPC Calls']
                ppc_olbs = kpis['PPC OLB']
                combined_calls_olbs = ppc_calls + ppc_olbs

                # Real dynamic values
                real_numbers = [
                    ads_summary.get('Total_Impressions', 0) if ads_summary else 0,
                    ads_summary.get('Total_Clicks', 0) if ads_summary else 0,
                    combined_calls_olbs,
                    kpis['PPC Booking Opps'],
                    kpis['Total PPC Bookings'],
                    not_rejected_count
                ]

                # Static widths just for funnel shape (uniform decreasing steps)
                static_widths = [100, 90, 80, 70, 60, 50]

                # Build funnel data
                data = dict(
                    number=static_widths,  # for shape only
                    stage=[
                        "Impressions",
                        "Clicks",
                        f"PPC Calls: {ppc_calls} | PPC OLBs: {ppc_olbs}",
                        "Booking Opps",
                        "Booked",
                        "Not Rejected"
                    ],
                    label=[f"{val:,}" for val in real_numbers]  # display real values
                )

                # Funnel chart
                fig = px.funnel(
                    data,
                    x="number",
                    y="stage",
                    text="label"  # display real dynamic values
                )

                fig.update_traces(textposition="inside", textfont_size=14, texttemplate="%{text}")

                fig.update_layout(
                    title="PPC Conversion Funnel",
                    height=500,
                    font=dict(size=12),
                    showlegend=False
                )

                st.plotly_chart(fig, use_container_width=True)
                
                # Show breakdown text
                st.write(f"**Breakdown:** {kpis['PPC Calls']} calls + {kpis['PPC OLB']} OLBs = {combined_calls_olbs} total")
            
            # KEY METRICS SUMMARY
            st.markdown("---")
            st.subheader("📈 Key Performance Metrics")
            
            # Calculate conversion rate
            conversion_rate = (kpis['Total PPC Bookings'] / kpis['PPC Booking Opps'] * 100) if kpis['PPC Booking Opps'] > 0 else 0
            
            col1, col2, col3, col4, col5 = st.columns(5)
            
            with col1:
                total_spend = ads_summary.get('Total_Cost', 0) if ads_summary else 0
                st.metric("Total Spend", f"£{total_spend:,.2f}")
            
            with col2:
                st.metric("Total PPC New Clients", f"{kpis['PPC New Clients']:,}")
            
            with col3:
                st.metric("Total Booking Count", f"{kpis['Total PPC Bookings']:,}")
            
            with col4:
                st.metric("Conversion Rate", f"{conversion_rate:.1f}%", 
                        help="(Booked / Booking Opps) * 100")
            
            with col5:
                if 'total_ppc_revenue' in locals():
                    st.metric("Total Revenue", f"£{total_ppc_revenue:,.2f}")
                else:
                    st.metric("Total Revenue", "£0.00")
            
            # AFTERMATH ANALYSIS
            st.markdown("---")
            st.subheader("⚡ Aftermath Analysis")

            with st.spinner("Analyzing aftermath data (RTC + OLB)..."):
                # Get RTC subsequent jobs data (existing functionality)
                df_subsequent = get_subsequent_jobs_from_calls(sf, start_date, end_date)
                rtc_analysis = analyze_subsequent_jobs(df_subsequent)
                
                # Get OLB subsequent jobs data (new functionality using Excel)
                olb_analysis = analyze_olb_aftermath(start_date, end_date)
                
                # Combined metrics
                combined_total_jobs = rtc_analysis['total_subsequent_jobs'] + olb_analysis['total_subsequent_jobs']
                combined_total_revenue = rtc_analysis['total_subsequent_revenue'] + olb_analysis['total_subsequent_revenue']

            # Calculate ROI metrics
            original_roi = roi if 'roi' in locals() and roi > 0 else 0
            enhanced_roi = 0
            if 'ads_summary' in locals() and ads_summary and ads_summary.get('Total_Cost', 0) > 0:
                total_cost = ads_summary['Total_Cost']
                original_revenue = total_ppc_revenue if 'total_ppc_revenue' in locals() else 0
                enhanced_revenue = original_revenue + combined_total_revenue
                enhanced_roi = enhanced_revenue / total_cost if total_cost > 0 else 0

            # Display combined key metrics in columns
            col1, col2, col3, col4 = st.columns(4)

            with col1:
                st.metric("Total Subsequent Jobs", f"{combined_total_jobs:,}", 
                        help="RTC + OLB subsequent jobs")

            with col2:
                st.metric("Total Subsequent Revenue", f"£{combined_total_revenue:,.2f}", 
                        help="Combined revenue from all subsequent jobs")

            with col3:
                st.metric("Original ROI", f"{original_roi:.2f}" if original_roi > 0 else "No data", 
                        help="ROI without aftermath revenue")

            with col4:
                st.metric("Enhanced ROI", f"{enhanced_roi:.2f}" if enhanced_roi > 0 else "No data", 
                        help="ROI including aftermath revenue")

            # Channel comparison section
            st.markdown("---")
            st.subheader("📊 Channel Comparison: RTC vs OLB Aftermath")

            col1, col2 = st.columns(2)

            with col1:
                st.write("**📞 RTC (Call) Aftermath:**")
                if rtc_analysis['total_subsequent_jobs'] > 0:
                    st.metric("Jobs", f"{rtc_analysis['total_subsequent_jobs']:,}")
                    st.metric("Revenue", f"£{rtc_analysis['total_subsequent_revenue']:,.2f}")
                    st.metric("Parent Calls", f"{rtc_analysis['unique_parent_jobs']:,}")
                else:
                    st.info("No RTC aftermath data found")

            with col2:
                st.write("**🌐 OLB (Online) Aftermath:**")
                if olb_analysis['total_subsequent_jobs'] > 0:
                    st.metric("Jobs", f"{olb_analysis['total_subsequent_jobs']:,}")
                    st.metric("Revenue", f"£{olb_analysis['total_subsequent_revenue']:,.2f}")
                    st.metric("Parent OLBs", f"{olb_analysis['unique_parent_jobs']:,}")
                else:
                    st.info("No OLB aftermath data found for selected period")
            
            # KPI FORECAST COMPARISONS
            # st.markdown("---")
            # st.subheader("🔮 KPI Forecast Comparisons")

            # # OLB Forecast vs Actual Comparison
            # display_olb_forecast_comparison(sf, start_date, end_date)
        
    with tab4:
        st.subheader("🎯 Campaign Performance Analysis")
        
        # Check if Google Ads data is uploaded
        if not uploaded_file or df_ads.empty:
            st.warning("⚠️ Please upload Google Ads data in the sidebar to use this analysis")
            st.info("This tab requires Google Ads campaign data to analyze performance and costs.")
        else:
            # Helper function to match campaigns to groups with consolidation rules
            def match_campaign_to_group(campaign_name, selected_group):
                """
                Match campaign name to group with consolidation rules:
                - Plumbing includes Plumbers
                - Roofing includes Roof, Roofer, Roof Cleaning
                - Electricians includes Electrical, Electric
                """
                if not campaign_name:
                    return False
                
                campaign_lower = campaign_name.lower()
                
                # Direct match
                if campaign_name.startswith(selected_group):
                    return True
                
                # Consolidation rules
                if selected_group == "Plumbing":
                    if campaign_name.startswith("Plumbers") or campaign_name.startswith("Plumbing"):
                        return True
                
                if selected_group == "Roofing":
                    if any(keyword in campaign_lower for keyword in ["roof", "roofer"]):
                        return True
                
                if selected_group == "Electricians":
                    if any(keyword in campaign_lower for keyword in ["electric"]):
                        return True
                
                return False
            
            # Updated consolidated campaign groups
            campaign_groups = [
                "Air Conditioning",
                "Brand", 
                "Carpenters",
                "Damp and Mould",
                "Display",
                "Drainage",
                "Electricians",  # Consolidates all electric-related
                "Emergency Plumbing OOH",
                "Fencing",
                "Fire Safety",
                "Flood Response",
                "Gardening",
                "Gas",
                "Handyman",
                "Leak Detection",
                "Pest Control",
                "Plumbing",  # Consolidates Plumbers into this
                "Roofing",  # Consolidates all roof-related
                "Windows & Doors"
            ]
            
            # Campaign group selector
            selected_group = st.selectbox("Select Campaign Group for Analysis:", campaign_groups, key="tab4_campaign_group")
            
            if selected_group:
                with st.spinner(f"Analyzing campaigns in {selected_group}..."):
                    
                    # Use end_date as "today" for analysis
                    analysis_date = end_date
                    analysis_date_str = analysis_date.strftime('%Y-%m-%d')
                    
                    # Calculate 4 weeks before the analysis date
                    four_weeks_ago = analysis_date - timedelta(days=28)
                    four_weeks_ago_str = four_weeks_ago.strftime('%Y-%m-%d')
                    
                    st.info(f"📅 Analyzing performance for: **{analysis_date.strftime('%B %d, %Y')}**")
                    st.info(f"📊 Comparing with 4-week period: **{four_weeks_ago.strftime('%B %d, %Y')}** to **{(analysis_date - timedelta(days=1)).strftime('%B %d, %Y')}**")
                    
                    # Get campaigns from Google Ads data that match the selected group
                    campaigns_in_group = [camp for camp in df_ads['Campaign'].unique() 
                                        if match_campaign_to_group(camp, selected_group)]
                    
                    if not campaigns_in_group:
                        st.warning(f"No campaigns found for {selected_group} in Google Ads data")
                    else:
                        st.write(f"**Found {len(campaigns_in_group)} campaigns in {selected_group}**")
                        
                        # Analyze each campaign
                        campaign_analysis = []
                        
                        for campaign in campaigns_in_group:
                            # Get cost from Google Ads data for this campaign on the analysis date
                            campaign_ads_data = df_ads[
                                (df_ads['Campaign'] == campaign) & 
                                (df_ads['Date'] == pd.to_datetime(analysis_date))
                            ]
                            cost_today = campaign_ads_data['Cost'].sum() if not campaign_ads_data.empty else 0
                            
                            # Initialize metrics
                            metrics = {
                                'Campaign': campaign,
                                'Cost': cost_today,
                                'Today_Calls': 0,
                                'Today_Booking_Opps': 0,
                                'Today_Bookings': 0,
                                'Today_OLBs': 0,
                                'Today_New_Clients': 0,
                                'FourWeek_Bookings': 0,
                                'FourWeek_Days_With_Bookings': 0
                            }
                            
                            # --- TODAY'S METRICS ---
                            
                            # RTC Calls today
                            try:
                                rtc_calls_query = f"""
                                    SELECT COUNT(Id)
                                    FROM RTap__ResponseTap_Call__c
                                    WHERE Call_Date__c = {analysis_date_str}
                                    AND RTap__Campaign__c = '{campaign}'
                                    AND RTap__Medium__c = 'Paid Search'
                                """
                                result = sf.query(rtc_calls_query)
                                metrics['Today_Calls'] = result['records'][0].get('expr0', 0) if result['records'] else 0
                            except:
                                pass
                            
                            # RTC Booking Opps today
                            try:
                                rtc_opps_query = f"""
                                    SELECT COUNT(Id)
                                    FROM RTap__ResponseTap_Call__c
                                    WHERE Call_Date__c = {analysis_date_str}
                                    AND RTap__Campaign__c = '{campaign}'
                                    AND RTap__Medium__c = 'Paid Search'
                                    AND Predicted_Type_of_Call__c LIKE '%Booking Opportunity%'
                                """
                                result = sf.query(rtc_opps_query)
                                rtc_opps_today = result['records'][0].get('expr0', 0) if result['records'] else 0
                            except:
                                rtc_opps_today = 0
                            
                            # RTC Bookings today
                            try:
                                rtc_bookings_query = f"""
                                    SELECT COUNT(Id)
                                    FROM RTap__ResponseTap_Call__c
                                    WHERE Call_Date__c = {analysis_date_str}
                                    AND RTap__Campaign__c = '{campaign}'
                                    AND RTap__Medium__c = 'Paid Search'
                                    AND Predicted_Summary__c = 'Booked'
                                """
                                result = sf.query(rtc_bookings_query)
                                rtc_bookings_today = result['records'][0].get('expr0', 0) if result['records'] else 0
                            except:
                                rtc_bookings_today = 0
                            
                            # OLBs today
                            try:
                                olb_query = f"""
                                    SELECT COUNT(Id)
                                    FROM Online_Bookings__c
                                    WHERE DAY_ONLY(CreatedDate) = {analysis_date_str}
                                    AND AFL_UTM_Campaign__c = '{campaign}'
                                    AND AFL_UTM_Medium__c = 'Paid Search'
                                """
                                result = sf.query(olb_query)
                                olb_today = result['records'][0].get('expr0', 0) if result['records'] else 0
                                metrics['Today_OLBs'] = olb_today
                            except:
                                olb_today = 0
                            
                            # Total booking opps and bookings today
                            metrics['Today_Booking_Opps'] = rtc_opps_today + olb_today
                            metrics['Today_Bookings'] = rtc_bookings_today + olb_today
                            
                            # New clients today (OLB)
                            try:
                                olb_new_query = f"""
                                    SELECT COUNT(Id)
                                    FROM Online_Bookings__c
                                    WHERE DAY_ONLY(CreatedDate) = {analysis_date_str}
                                    AND AFL_UTM_Campaign__c = '{campaign}'
                                    AND AFL_UTM_Medium__c = 'Paid Search'
                                    AND Work_Order__r.Account.Info_No_of_Jobs__c = 1
                                """
                                result = sf.query(olb_new_query)
                                olb_new_today = result['records'][0].get('expr0', 0) if result['records'] else 0
                            except:
                                olb_new_today = 0
                            
                            # New clients today (RTC)
                            try:
                                rtc_new_query = f"""
                                    SELECT COUNT(Id)
                                    FROM Task
                                    WHERE Call_Date__c = {analysis_date_str}
                                    AND ResponseTap_Call__r.RTap__Campaign__c = '{campaign}'
                                    AND ResponseTap_Call__r.RTap__Medium__c = 'Paid Search'
                                    AND Work_Order__r.Account.Info_No_of_Jobs__c = 1
                                """
                                result = sf.query(rtc_new_query)
                                rtc_new_today = result['records'][0].get('expr0', 0) if result['records'] else 0
                            except:
                                rtc_new_today = 0
                            
                            metrics['Today_New_Clients'] = olb_new_today + rtc_new_today
                            
                            # --- 4 WEEKS METRICS ---
                            
                            # Get daily bookings for past 4 weeks
                            try:
                                # RTC bookings by day
                                rtc_4week_query = f"""
                                    SELECT Call_Date__c, COUNT(Id) cnt
                                    FROM RTap__ResponseTap_Call__c
                                    WHERE Call_Date__c >= {four_weeks_ago_str}
                                    AND Call_Date__c < {analysis_date_str}
                                    AND RTap__Campaign__c = '{campaign}'
                                    AND RTap__Medium__c = 'Paid Search'
                                    AND Predicted_Summary__c = 'Booked'
                                    GROUP BY Call_Date__c
                                """
                                result = sf.query_all(rtc_4week_query)
                                rtc_daily_bookings = {}
                                for record in result['records']:
                                    date_key = record['Call_Date__c']
                                    rtc_daily_bookings[date_key] = record['cnt']
                            except:
                                rtc_daily_bookings = {}
                            
                            # OLB bookings by day
                            try:
                                olb_4week_query = f"""
                                    SELECT DAY_ONLY(CreatedDate) day, COUNT(Id) cnt
                                    FROM Online_Bookings__c
                                    WHERE CreatedDate >= {four_weeks_ago_str}T00:00:00Z
                                    AND CreatedDate < {analysis_date_str}T00:00:00Z
                                    AND AFL_UTM_Campaign__c = '{campaign}'
                                    AND AFL_UTM_Medium__c = 'Paid Search'
                                    GROUP BY DAY_ONLY(CreatedDate)
                                """
                                result = sf.query_all(olb_4week_query)
                                olb_daily_bookings = {}
                                for record in result['records']:
                                    date_key = record['day']
                                    olb_daily_bookings[date_key] = record['cnt']
                            except:
                                olb_daily_bookings = {}
                            
                            # Combine daily bookings
                            all_dates = set(list(rtc_daily_bookings.keys()) + list(olb_daily_bookings.keys()))
                            daily_totals = {}
                            for date_key in all_dates:
                                rtc_count = rtc_daily_bookings.get(date_key, 0)
                                olb_count = olb_daily_bookings.get(date_key, 0)
                                daily_totals[date_key] = rtc_count + olb_count
                            
                            # Calculate 4-week metrics
                            metrics['FourWeek_Bookings'] = sum(daily_totals.values())
                            metrics['FourWeek_Days_With_Bookings'] = len([v for v in daily_totals.values() if v > 0])
                            metrics['FourWeek_Daily_Avg'] = metrics['FourWeek_Bookings'] / 28 if metrics['FourWeek_Bookings'] > 0 else 0
                            
                            campaign_analysis.append(metrics)
                        
                        # Create DataFrame
                        analysis_df = pd.DataFrame(campaign_analysis)
                        
                        # Categorize campaigns
                        if not analysis_df.empty:
                            max_bookings_today = analysis_df['Today_Bookings'].max()
                            
                            # 1. Best Performing
                            best_campaign = analysis_df[analysis_df['Today_Bookings'] == max_bookings_today]
                            
                            # 2. Needs Attention (1 to max-1 bookings today)
                            needs_attention = analysis_df[
                                (analysis_df['Today_Bookings'] > 0) & 
                                (analysis_df['Today_Bookings'] < max_bookings_today)
                            ]
                            
                            # 3. Needs to be Paused (0 bookings today, but had bookings in past 4 weeks)
                            needs_pause = analysis_df[
                                (analysis_df['Today_Bookings'] == 0) & 
                                (analysis_df['FourWeek_Bookings'] > 0)
                            ]
                            
                            # 4. Zero Conversions (no activity today at all)
                            zero_conversions = analysis_df[
                                (analysis_df['Today_Calls'] == 0) & 
                                (analysis_df['Today_Bookings'] == 0) & 
                                (analysis_df['Today_Booking_Opps'] == 0) & 
                                (analysis_df['Today_OLBs'] == 0) & 
                                (analysis_df['Today_New_Clients'] == 0)
                            ]
                            
                            # Display sections
                            st.markdown("---")
                            st.subheader("🏆 Best Performing Campaign")
                            if not best_campaign.empty:
                                display_best = best_campaign[['Campaign', 'Today_Bookings', 'Cost']].copy()
                                display_best.columns = ['Campaign', 'Bookings Today', 'Cost (£)']
                                display_best['Cost (£)'] = display_best['Cost (£)'].apply(lambda x: f"£{x:,.2f}")
                                st.dataframe(display_best, use_container_width=True, hide_index=True)
                            else:
                                st.info("No bookings recorded today")
                            
                            st.markdown("---")
                            st.subheader("⚠️ Needs Attention")
                            st.caption("Campaigns with bookings today but below the best performer")
                            if not needs_attention.empty:
                                display_attention = needs_attention[['Campaign', 'Today_Bookings', 'FourWeek_Daily_Avg', 'Cost']].copy()
                                display_attention.columns = ['Campaign', 'Bookings Today', '4-Week Daily Avg', 'Cost (£)']
                                display_attention['4-Week Daily Avg'] = display_attention['4-Week Daily Avg'].apply(lambda x: f"{x:.1f}")
                                display_attention['Cost (£)'] = display_attention['Cost (£)'].apply(lambda x: f"£{x:,.2f}")
                                st.dataframe(display_attention, use_container_width=True, hide_index=True)
                            else:
                                st.success("✅ No campaigns need attention")
                            
                            st.markdown("---")
                            st.subheader("⏸️ Needs to be Paused")
                            st.caption("Campaigns with zero bookings today but had bookings in past 4 weeks")
                            if not needs_pause.empty:
                                display_pause = needs_pause[['Campaign', 'FourWeek_Bookings', 'FourWeek_Days_With_Bookings', 'Cost']].copy()
                                display_pause.columns = ['Campaign', '4-Week Total Bookings', 'Days with Bookings', 'Cost (£)']
                                display_pause['Cost (£)'] = display_pause['Cost (£)'].apply(lambda x: f"£{x:,.2f}")
                                st.dataframe(display_pause, use_container_width=True, hide_index=True)
                            else:
                                st.success("✅ No campaigns need pausing")
                            
                            st.markdown("---")
                            st.subheader("🛑 Zero Conversions")
                            st.caption("Campaigns with no activity today (no calls, bookings, opps, OLBs, or new clients)")
                            if not zero_conversions.empty:
                                display_zero = zero_conversions[['Campaign', 'FourWeek_Bookings', 'Cost']].copy()
                                display_zero.columns = ['Campaign', '4-Week Total Bookings', 'Cost (£)']
                                display_zero['Cost (£)'] = display_zero['Cost (£)'].apply(lambda x: f"£{x:,.2f}")
                                st.dataframe(display_zero, use_container_width=True, hide_index=True)
                            else:
                                st.success("✅ All campaigns have activity")
                            
                            # Summary statistics
                            st.markdown("---")
                            st.subheader("📊 Summary Statistics")
                            col1, col2, col3, col4 = st.columns(4)
                            with col1:
                                st.metric("Total Campaigns", len(analysis_df))
                            with col2:
                                st.metric("Active Today", len(analysis_df[analysis_df['Today_Bookings'] > 0]))
                            with col3:
                                total_cost = analysis_df['Cost'].sum()
                                st.metric("Total Cost", f"£{total_cost:,.2f}")
                            with col4:
                                total_bookings = analysis_df['Today_Bookings'].sum()
                                st.metric("Total Bookings", total_bookings)
    
        # Replace your entire "with tab5:" section with this code
        
    with tab5:
        st.subheader("Campaign Group Analysis")
        
        # Helper function to match campaigns to groups with consolidation rules
        def match_campaign_to_group(campaign_name, selected_group):
            """
            Match campaign name to group with consolidation rules:
            - Plumbing includes Plumbers
            - Roofing includes Roof, Roofer, Roof Cleaning
            - Electricians includes Electrical, Electric
            """
            if not campaign_name:
                return False
            
            campaign_lower = campaign_name.lower()
            
            # Direct match
            if campaign_name.startswith(selected_group):
                return True
            
            # Consolidation rules
            if selected_group == "Plumbing":
                if campaign_name.startswith("Plumbers") or campaign_name.startswith("Plumbing"):
                    return True
            
            if selected_group == "Roofing":
                if any(keyword in campaign_lower for keyword in ["roof", "roofer"]):
                    return True
            
            if selected_group == "Electricians":
                if any(keyword in campaign_lower for keyword in ["electric"]):
                    return True
            
            return False
        
        # Check if Google Ads data is available
        if uploaded_file and not df_ads.empty:
            
            # Updated consolidated campaign groups
            campaign_groups = [
                "Air Conditioning",
                "Brand", 
                "Carpenters",
                "Damp and Mould",
                "Display",
                "Drainage",
                "Electricians",  # Consolidates all electric-related
                "Emergency Plumbing OOH",
                "Fencing",
                "Fire Safety",
                "Flood Response",
                "Gardening",
                "Gas",
                "Handyman",
                "Leak Detection",
                "Pest Control",
                "Plumbing",  # Consolidates Plumbers into this
                "Roofing",  # Consolidates all roof-related
                "Windows & Doors"
            ]
            
            # Campaign group selector
            selected_group = st.selectbox("Select Campaign Group:", campaign_groups)
            
            if selected_group:
                with st.spinner(f"Analyzing {selected_group}..."):
                    
                    # Get campaigns in this group from Google Ads data
                    campaigns_in_group = [camp for camp in df_ads['Campaign'].unique() 
                                        if match_campaign_to_group(camp, selected_group)]
                    
                    if not campaigns_in_group:
                        st.warning(f"No campaigns found for {selected_group} in your Google Ads data")
                    else:
                        # Google Ads metrics for the group
                        group_ads_data = df_ads[df_ads['Campaign'].isin(campaigns_in_group)]
                        total_spend = group_ads_data['Cost'].sum()
                        
                        st.write(f"**Campaign Group:** {selected_group}")
                        st.write(f"**Campaigns Found:** {len(campaigns_in_group)}")
                        
                        # Get Salesforce data
                        start_str = start_date.strftime('%Y-%m-%d')
                        end_str = end_date.strftime('%Y-%m-%d')
                        
                        # Function to extract postcode prefix
                        def get_postcode_prefix(postcode):
                            """Extract postcode prefix (e.g., E14 from E149YT)"""
                            if not postcode or pd.isna(postcode):
                                return None
                            
                            import re
                            postcode_clean = str(postcode).upper().strip().replace(' ', '')
                            
                            # Extract prefix: letters followed by 1-2 digits
                            match = re.match(r'^([A-Z]+\d{1,2})', postcode_clean)
                            if match:
                                return match.group(1)
                            return postcode_clean[:3] if len(postcode_clean) >= 3 else postcode_clean
                        
                        # Comprehensive postcode mapping function
                        def get_area_from_postcode_only(postcode):
                            if not postcode or pd.isna(postcode):
                                return "Unknown"
                            
                            import re
                            postcode_clean = str(postcode).upper().strip().replace(' ', '')
                            postcode_prefix = re.sub(r'\d.*', '', postcode_clean)
                            
                            possible_prefixes = []
                            for i in range(1, len(postcode_clean) + 1):
                                prefix = postcode_clean[:i]
                                if not prefix[-1].isdigit() or len([c for c in prefix if c.isdigit()]) <= 2:
                                    possible_prefixes.append(prefix)
                            
                            central_london = ["E1", "E1W", "E2", "EC1A", "EC1M", "EC1N", "EC1R", "EC1V", "EC1Y", 
                                            "EC2A", "EC2M", "EC2N", "EC2P", "EC2R", "EC2V", "EC2Y", "EC3A", "EC3M", 
                                            "EC3N", "EC3P", "EC3R", "EC3V", "EC4A", "EC4M", "EC4N", "EC4R", "EC4V", 
                                            "EC4Y", "N1", "N1C", "NW1", "SE1", "SE11", "SW1A", "SW1E", "SW1H", "SW1P", 
                                            "SW1V", "SW1W", "SW1X", "SW1Y", "W1B", "W1C", "W1D", "W1F", "W1G", "W1H", 
                                            "W1J", "W1K", "W1S", "W1T", "W1U", "W1W", "WC1A", "WC1B", "WC1E", "WC1H", 
                                            "WC1N", "WC1R", "WC1V", "WC1X", "WC2A", "WC2B", "WC2E", "WC2H", "WC2N", "WC2R"]
                            
                            east_region = ["BR1", "BR2", "BR3", "BR4", "BR5", "BR6", "BR7", "BR8", "CB1", "CB2", 
                                        "CB3", "CB4", "CB5", "CB6", "CB7", "CB8", "CB9", "CB10", "CB11", "CB21", 
                                        "CB22", "CB23", "CB24", "CB25", "CM0", "CM1", "CM2", "CM3", "CM4", "CM5", 
                                        "CM6", "CM7", "CM8", "CM9", "CM11", "CM12", "CM13", "CM14", "CM15", "CM16", 
                                        "CM17", "CM18", "CM19", "CM20", "CM21", "CM22", "CM23", "CM24", "CM77", 
                                        "CO1", "CO2", "CO3", "CO4", "CO5", "CO6", "CO7", "CO8", "CO9", "CO10", 
                                        "CO11", "CO12", "CO13", "CO14", "CO15", "CO16", "CT1", "CT2", "CT3", 
                                        "CT4", "CT5", "CT6", "CT7", "CT8", "CT9", "CT10", "CT11", "CT12", "CT13", 
                                        "CT14", "CT15", "CT16", "CT17", "CT18", "CT19", "CT20", "CT21", "DA1", 
                                        "DA2", "DA3", "DA4", "DA5", "DA6", "DA7", "DA8", "DA9", "DA10", "DA11", 
                                        "DA12", "DA13", "DA14", "DA15", "DA16", "DA17", "DA18", "E4", "E6", "E7", 
                                        "E11", "E12", "E13", "E16", "E17", "E18", "EN9", "IG1", "IG2", "IG3", 
                                        "IG4", "IG5", "IG6", "IG7", "IG8", "IG9", "IG10", "IG11", "IP1", "IP2", 
                                        "IP3", "IP4", "IP5", "IP6", "IP7", "IP8", "IP9", "IP10", "IP11", "IP12", 
                                        "IP13", "IP14", "IP15", "IP16", "IP17", "IP18", "IP19", "IP21", "IP22", 
                                        "IP23", "IP27", "IP28", "IP29", "IP30", "IP31", "IP32", "ME1", 
                                        "ME2", "ME3", "ME4", "ME5", "ME6", "ME7", "ME8", "ME9", "ME10", "ME11", 
                                        "ME12", "ME13", "ME14", "ME15", "ME16", "ME17", "ME18", "ME19", "ME20", 
                                        "NR32", "NR33", "NR34", "NR35", "PE1", "PE2", "PE3", "PE4", "PE5", "PE7", 
                                        "PE13", "PE15", "PE16", "PE19", "PE26", "PE27", "PE28", "PE29", "RM1", 
                                        "RM2", "RM3", "RM4", "RM5", "RM6", "RM7", "RM8", "RM9", "RM10", "RM11", 
                                        "RM12", "RM13", "RM14", "RM15", "RM16", "RM17", "RM18", "RM19", "RM20", 
                                        "SE2", "SE3", "SE6", "SE7", "SE9", "SE10", "SE12", "SE13", "SE18", "SE19", 
                                        "SE20", "SE21", "SE22", "SE23", "SE24", "SE25", "SE26", "SE27", "SE28", 
                                        "SG8", "SS0", "SS1", "SS2", "SS3", "SS4", "SS5", "SS6", "SS7", "SS8", 
                                        "SS9", "SS11", "SS12", "SS13", "SS14", "SS15", "SS16", "SS17", "TN1", 
                                        "TN2", "TN3", "TN4", "TN8", "TN9", "TN10", "TN11", "TN12", "TN13", "TN14", 
                                        "TN15", "TN16", "TN17", "TN18", "TN23", "TN24", "TN25", "TN26", "TN27", "TN28", "TN29", "TN30"]
                            
                            inner_london = ["E3", "E5", "E8", "E9", "E10", "E14", "E15", "E20", "N4", "N5", "N6", 
                                        "N7", "N8", "N15", "N16", "N19", "NW3", "NW5", "NW6", "NW8", "SE4", "SE5", 
                                        "SE8", "SE14", "SE15", "SE16", "SE17", "SW2", "SW3", "SW4", "SW5", "SW6", 
                                        "SW7", "SW8", "SW9", "SW10", "SW11", "SW12", "SW18", "W2", "W8", "W9", 
                                        "W10", "W11", "W14", "SW13", "SW14", "SW15", "SW16", "SW17", "SW19", "SW20"]
                            
                            north_west_region = ["AL1", "AL2", "AL3", "AL4", "AL5", "AL6", "AL7", "AL8", "AL9", "AL10", 
                                            "EN1", "EN2", "EN3", "EN4", "EN5", "EN6", "EN7", "EN8", "EN10", "EN11", 
                                            "HA0", "HA1", "HA2", "HA3", "HA4", "HA5", "HA6", "HA7", "HA8", "HA9", 
                                            "HP1", "HP2", "HP3", "HP4", "HP5", "HP6", "HP7", "HP8", "HP9", "HP10", 
                                            "HP11", "HP12", "HP13", "HP14", "HP15", "HP16", "HP17", "HP18", "HP19", 
                                            "HP20", "HP21", "HP22", "HP23", "HP27", "LE16", "LU1", "LU2", "LU3", 
                                            "LU4", "LU5", "LU6", "LU7", "MK1", "MK2", "MK3", "MK4", "MK5", "MK6", 
                                            "MK7", "MK8", "MK9", "MK10", "MK11", "MK12", "MK13", "MK14", "MK15", 
                                            "MK16", "MK17", "MK18", "MK19", "MK40", "MK41", "MK42", "MK43", "MK44", 
                                            "MK45", "MK46", "MK47", "MK48", "MK49", "MK50", "N2", "N3", "N9", "N10", 
                                            "N11", "N12", "N13", "N14", "N17", "N18", "N20", "N21", "N22", "NN1", 
                                            "NN2", "NN3", "NN4", "NN5", "NN6", "NN7", "NN8", "NN9", "NN10", "NN11", 
                                            "NN12", "NN13", "NN14", "NN15", "NN16", "NN17", "NN18", "NN29", "NW2", 
                                            "NW4", "NW7", "NW9", "NW10", "NW11", "OX1", "OX2", "OX3", "OX4", "OX5", 
                                            "OX6", "OX7", "OX8", "OX9", "OX10", "OX11", "OX12", "OX13", "OX14", 
                                            "OX15", "OX16", "OX17", "OX18", "OX20", "OX25", "OX26", "OX27", "OX28", 
                                            "OX29", "OX33", "OX39", "OX44", "OX49", "PE8", "RG8", "RG9", "SG1", 
                                            "SG2", "SG3", "SG4", "SG5", "SG6", "SG7", "SG9", "SG10", 
                                            "SG11", "SG12", "SG13", "SG14", "SG15", "SG16", "SG17", "SG18", 
                                            "SG19", "SL0", "SL1", "SL2", "SL3", "SL4", "SL5", "SL6", "SL7", 
                                            "SL8", "SL9", "SN7", "UB1", "UB2", "UB3", "UB4", "UB5", "UB6", 
                                            "UB7", "UB8", "UB9", "UB10", "UB11", "W3", "W4", "W5", "W6", 
                                            "W7", "W12", "W13", "WD1", "WD2", "WD3", "WD4", "WD5", "WD6", 
                                            "WD7", "WD17", "WD18", "WD19", "WD23", "WD24", "WD25"]
                            
                            south_west_region = ["BH24", "BH25", "BN1", "BN2", "BN3", "BN5", "BN6", "BN7", "BN8", "BN9", 
                                            "BN10", "BN11", "BN12", "BN13", "BN14", "BN15", "BN16", "BN17", "BN18", 
                                            "BN20", "BN21", "BN22", "BN23", "BN24", "BN25", "BN26", "BN27", "BN41", 
                                            "BN42", "BN43", "BN44", "BN45", "CR0", "CR2", "CR3", "CR4", "CR5", "CR6", 
                                            "CR7", "CR8", "CR9", "GU1", "GU2", "GU3", "GU4", "GU5", "GU6", "GU7", 
                                            "GU8", "GU9", "GU10", "GU11", "GU12", "GU13", "GU14", "GU15", "GU16", 
                                            "GU17", "GU18", "GU19", "GU20", "GU21", "GU22", "GU23", "GU24", "GU25", 
                                            "GU26", "GU27", "GU28", "GU29", "GU30", "GU31", "GU32", "GU33", "GU34", 
                                            "GU35", "GU46", "GU47", "GU51", "GU52", "KT1", "KT2", "KT3", "KT4", "KT5", 
                                            "KT6", "KT7", "KT8", "KT9", "KT10", "KT11", "KT12", "KT13", "KT14", 
                                            "KT15", "KT16", "KT17", "KT18", "KT19", "KT20", "KT21", "KT22", "KT23", 
                                            "KT24", "PO1", "PO2", "PO3", "PO4", "PO5", "PO6", "PO7", "PO8", "PO9", 
                                            "PO10", "PO11", "PO12", "PO13", "PO14", "PO15", "PO16", "PO17", "PO18", 
                                            "PO19", "PO20", "PO21", "PO22", "RG1", "RG2", "RG4", "RG5", "RG6", "RG7", 
                                            "RG10", "RG12", "RG14", "RG17", "RG18", "RG19", "RG20", "RG21", "RG22", 
                                            "RG23", "RG24", "RG25", "RG26", "RG27", "RG28", "RG29", "RG30", "RG31", 
                                            "RG40", "RG41", "RG42", "RG45", "RH1", "RH2", "RH3", "RH4", "RH5", "RH6", 
                                            "RH7", "RH8", "RH9", "RH10", "RH11", "RH12", "RH13", "RH14", "RH15", 
                                            "RH16", "RH17", "RH18", "RH19", "RH20", "SM1", "SM2", "SM3", "SM4", "SM5", 
                                            "SM6", "SM7", "SO14", "SO15", "SO16", "SO17", "SO18", "SO19", "SO20", 
                                            "SO21", "SO22", "SO23", "SO24", "SO30", "SO31", "SO32", "SO40", "SO41", 
                                            "SO42", "SO43", "SO45", "SO50", "SO51", "SO52", "SO53", "SP6", "SP9", "SP10", "SP11",
                                            "TN5", "TN6", "TN7", "TN19", "TN20", "TN21", "TN22", "TN31", "TN32", 
                                            "TN33", "TN34", "TN35", "TN36", "TN37", "TN38", "TN39", "TN40", "TW1", 
                                            "TW2", "TW3", "TW4", "TW5", "TW6", "TW7", "TW8", "TW9", "TW10", "TW11", 
                                            "TW12", "TW13", "TW14", "TW15", "TW16", "TW17", "TW18", "TW19", "TW20"]
                            
                            for prefix in sorted(possible_prefixes, key=len, reverse=True):
                                if prefix in central_london:
                                    return "Central London"
                                elif prefix in east_region:
                                    return "East"
                                elif prefix in inner_london:
                                    return "Inner London"
                                elif prefix in north_west_region:
                                    return "North West"
                                elif prefix in south_west_region:
                                    return "South West"
                            
                            return "North West"
                        
                        # OLB Query - UPDATED with Keyword
                        try:
                            if date_mode == "Single Day":
                                date_filter = f"DAY_ONLY(CreatedDate) = {start_date.strftime('%Y-%m-%d')}"
                            else:
                                date_filter = f"CreatedDate >= {start_str}T00:00:00Z AND CreatedDate <= {end_str}T23:59:59Z"
                            
                            olb_query = f"""
                                SELECT 
                                    Id,
                                    Name,
                                    AFL_UTM_Campaign__c,
                                    AFL_UTM_Keyword__c,
                                    Work_Type__r.Name,
                                    Work_Order__r.CCT_Charge_NET__c,
                                    Work_Order__r.Account.Info_No_of_Jobs__c,
                                    Work_Order__r.Account.BillingPostalCode,
                                    CreatedDate 
                                FROM Online_Bookings__c  
                                WHERE {date_filter}
                                AND AFL_UTM_Campaign__c LIKE '%{selected_group}%'
                                AND AFL_UTM_Medium__c LIKE '%Paid%'
                            """
                            
                            olb_result = sf.query_all(olb_query)
                            
                            if olb_result['records']:
                                olb_df = pd.DataFrame(olb_result['records'])
                                
                                # Process OLB data
                                if 'Work_Type__r' in olb_df.columns:
                                    olb_df['WorkType'] = olb_df['Work_Type__r'].apply(
                                        lambda x: x.get('Name') if isinstance(x, dict) and x else 'Unknown'
                                    )
                                
                                if 'Work_Order__r' in olb_df.columns:
                                    olb_df['Revenue'] = olb_df['Work_Order__r'].apply(
                                        lambda x: float(x.get('CCT_Charge_NET__c', 0)) if isinstance(x, dict) and x else 0
                                    )
                                    olb_df['PostalCode'] = olb_df['Work_Order__r'].apply(
                                        lambda x: x.get('Account', {}).get('BillingPostalCode') if isinstance(x, dict) and x else None
                                    )
                                    olb_df['NumJobs'] = olb_df['Work_Order__r'].apply(
                                        lambda x: x.get('Account', {}).get('Info_No_of_Jobs__c') if isinstance(x, dict) and x else None
                                    )
                                
                                # Extract Keyword
                                olb_df['Keyword'] = olb_df['AFL_UTM_Keyword__c'].apply(
                                    lambda x: x if x and pd.notna(x) else 'Unknown'
                                )
                                
                                # NEW CLIENT TYPE LOGIC: Based on Info_No_of_Jobs__c
                                def map_client_type(num_jobs):
                                    if pd.isna(num_jobs) or num_jobs is None:
                                        return 'Unknown'
                                    num_jobs = float(num_jobs)
                                    if num_jobs == 1:
                                        return 'New Client'
                                    elif num_jobs > 1:
                                        return 'Existing Client'
                                    else:
                                        return 'Unknown'
                                
                                olb_df['ClientType'] = olb_df['NumJobs'].apply(map_client_type)
                                
                                # Apply postcode mapping
                                olb_df['Area'] = olb_df['PostalCode'].apply(get_area_from_postcode_only)
                                olb_df['PostcodePrefix'] = olb_df['PostalCode'].apply(get_postcode_prefix)
                                
                                # Clean up
                                olb_df = olb_df.drop(columns=['Work_Type__r', 'Work_Order__r', 'attributes'], errors='ignore')
                            else:
                                olb_df = pd.DataFrame()
                        except Exception as e:
                            st.warning(f"Could not fetch OLB data: {str(e)}")
                            olb_df = pd.DataFrame()
                        
                        # RTC Query - UPDATED with Keyword
                        try:
                            if date_mode == "Single Day":
                                date_filter = f"DAY_ONLY(CreatedDate) = {start_date.strftime('%Y-%m-%d')}"
                            else:
                                date_filter = f"CreatedDate >= {start_str}T00:00:00Z AND CreatedDate <= {end_str}T23:59:59Z"
                            
                            rtc_query = f"""
                                SELECT 
                                    Id,
                                    ResponseTap_Call__r.RTap__Campaign__c,
                                    ResponseTap_Call__r.RTap__Keyword__c,
                                    Work_Type__r.Name,
                                    Work_Order__r.CCT_Charge_NET__c,
                                    Work_Order__r.Account.Info_No_of_Jobs__c,
                                    Work_Order__r.Account.BillingPostalCode, 
                                    CreatedDate 
                                FROM Task 
                                WHERE {date_filter}
                                AND ResponseTap_Call__r.RTap__Campaign__c LIKE '%{selected_group}%'
                                AND Work_Type__r.Name != null
                            """
                            
                            rtc_result = sf.query_all(rtc_query)
                            
                            if rtc_result['records']:
                                rtc_df = pd.DataFrame(rtc_result['records'])
                                
                                # Process RTC data
                                if 'Work_Type__r' in rtc_df.columns:
                                    rtc_df['WorkType'] = rtc_df['Work_Type__r'].apply(
                                        lambda x: x.get('Name') if isinstance(x, dict) and x else 'Unknown'
                                    )
                                
                                if 'Work_Order__r' in rtc_df.columns:
                                    rtc_df['Revenue'] = rtc_df['Work_Order__r'].apply(
                                        lambda x: float(x.get('CCT_Charge_NET__c', 0)) if isinstance(x, dict) and x else 0
                                    )
                                    rtc_df['PostalCode'] = rtc_df['Work_Order__r'].apply(
                                        lambda x: x.get('Account', {}).get('BillingPostalCode') if isinstance(x, dict) and x else None
                                    )
                                    rtc_df['NumJobs'] = rtc_df['Work_Order__r'].apply(
                                        lambda x: x.get('Account', {}).get('Info_No_of_Jobs__c') if isinstance(x, dict) and x else None
                                    )
                                
                                # Extract Keyword
                                if 'ResponseTap_Call__r' in rtc_df.columns:
                                    rtc_df['Keyword'] = rtc_df['ResponseTap_Call__r'].apply(
                                        lambda x: x.get('RTap__Keyword__c') if isinstance(x, dict) and x else 'Unknown'
                                    )
                                else:
                                    rtc_df['Keyword'] = 'Unknown'
                                
                                # NEW CLIENT TYPE LOGIC: Based on Info_No_of_Jobs__c
                                rtc_df['ClientType'] = rtc_df['NumJobs'].apply(map_client_type)
                                
                                # Apply postcode mapping
                                rtc_df['Area'] = rtc_df['PostalCode'].apply(get_area_from_postcode_only)
                                rtc_df['PostcodePrefix'] = rtc_df['PostalCode'].apply(get_postcode_prefix)
                                
                                # Clean up
                                rtc_df = rtc_df.drop(columns=['Work_Type__r', 'ResponseTap_Call__r', 'Work_Order__r', 'attributes'], errors='ignore')
                            else:
                                rtc_df = pd.DataFrame()
                        except Exception as e:
                            st.warning(f"Could not fetch RTC data: {str(e)}")
                            rtc_df = pd.DataFrame()
                        
                        # 1. CLIENTS SECTION
                        st.markdown("---")
                        st.subheader("1. Clients")
                        
                        olb_count = len(olb_df) if not olb_df.empty else 0
                        rtc_count = len(rtc_df) if not rtc_df.empty else 0
                        total_clients = olb_count + rtc_count
                        
                        col1, col2, col3 = st.columns(3)
                        with col1:
                            st.metric("Total Clients", total_clients)
                        with col2:
                            st.metric("OLB Clients", olb_count)
                        with col3:
                            st.metric("RTC Clients", rtc_count)
                        
                        # Client type breakdown - ONLY NEW AND EXISTING
                        if total_clients > 0:
                            st.write("**Client Type Breakdown:**")
                            
                            # OLB client types
                            olb_new = len(olb_df[olb_df['ClientType'] == 'New Client']) if not olb_df.empty else 0
                            olb_existing = len(olb_df[olb_df['ClientType'] == 'Existing Client']) if not olb_df.empty else 0
                            # olb_existing = len(olb_df[olb_df['ClientType'] == 'Existing Client']) if not olb_df.empty else 0
                        
                            # RTC client types
                            rtc_new = len(rtc_df[rtc_df['ClientType'] == 'New Client']) if not rtc_df.empty else 0
                            rtc_existing = len(rtc_df[rtc_df['ClientType'] == 'Existing Client']) if not rtc_df.empty else 0
                            
                            # Create breakdown table - ONLY New and Existing
                            client_breakdown_data = [
                                {
                                    'Client Type': 'New Client',
                                    'OLB': olb_new,
                                    'RTC': rtc_new,
                                    'Total': olb_new + rtc_new
                                },
                                {
                                    'Client Type': 'Existing Client',
                                    'OLB': olb_existing,
                                    'RTC': rtc_existing,
                                    'Total': olb_existing + rtc_existing
                                }
                            ]
                            
                            client_breakdown = pd.DataFrame(client_breakdown_data)
                            st.dataframe(client_breakdown, use_container_width=True)
                            
                            # Clients Geographic Analysis - WITH POSTCODE PREFIX
                            st.write("**Clients by Area:**")
                            
                            # Get all clients from both sources
                            all_client_areas = {}
                            
                            # OLB clients by area, type, and postcode prefix
                            if not olb_df.empty and 'Area' in olb_df.columns:
                                for idx, row in olb_df.iterrows():
                                    area = row['Area']
                                    client_type = row['ClientType']
                                    postcode_prefix = row.get('PostcodePrefix', 'Unknown')
                                    
                                    # Only include New Client and Existing Client
                                    if client_type in ['New Client', 'Existing Client']:
                                        if area not in all_client_areas:
                                            all_client_areas[area] = {
                                                'New Client': 0, 
                                                'Existing Client': 0,
                                                'postcodes': set()
                                            }
                                        all_client_areas[area][client_type] += 1
                                        if postcode_prefix:
                                            all_client_areas[area]['postcodes'].add(postcode_prefix)
                            
                            # RTC clients by area, type, and postcode prefix
                            if not rtc_df.empty and 'Area' in rtc_df.columns:
                                for idx, row in rtc_df.iterrows():
                                    area = row['Area']
                                    client_type = row['ClientType']
                                    postcode_prefix = row.get('PostcodePrefix', 'Unknown')
                                    
                                    # Only include New Client and Existing Client
                                    if client_type in ['New Client', 'Existing Client']:
                                        if area not in all_client_areas:
                                            all_client_areas[area] = {
                                                'New Client': 0, 
                                                'Existing Client': 0,
                                                'postcodes': set()
                                            }
                                        all_client_areas[area][client_type] += 1
                                        if postcode_prefix:
                                            all_client_areas[area]['postcodes'].add(postcode_prefix)
                            
                            if all_client_areas:
                                # Create area breakdown table with postcode prefixes
                                area_summary = []
                                for area, counts in all_client_areas.items():
                                    new_count = counts.get('New Client', 0)
                                    existing_count = counts.get('Existing Client', 0)
                                    area_total = new_count + existing_count
                                    
                                    # Format postcodes as comma-separated string
                                    postcodes = counts.get('postcodes', set())
                                    postcode_str = ', '.join(sorted(postcodes)) if postcodes else 'Unknown'
                                    
                                    area_summary.append({
                                        'Area': area if area else 'Unknown',
                                        'Postcode Prefixes': postcode_str,
                                        'New Clients': new_count,
                                        'Existing Clients': existing_count,
                                        'Total': area_total
                                    })
                                
                                # Sort by total clients descending
                                area_summary = sorted(area_summary, key=lambda x: x['Total'], reverse=True)
                                area_df = pd.DataFrame(area_summary)
                                st.dataframe(area_df, use_container_width=True)
                            else:
                                st.info("No client area data available")
                        
                        # 2. JOBS SECTION
                        st.markdown("---")
                        st.subheader("2. Jobs")
                        
                        # Work type analysis
                        olb_work_types = {}
                        if not olb_df.empty and 'WorkType' in olb_df.columns:
                            olb_work_types = olb_df['WorkType'].value_counts().to_dict()
                        
                        rtc_work_types = {}
                        if not rtc_df.empty and 'WorkType' in rtc_df.columns:
                            rtc_work_types = rtc_df['WorkType'].value_counts().to_dict()
                        
                        # Combine work types
                        all_work_types = set(list(olb_work_types.keys()) + list(rtc_work_types.keys()))
                        
                        if all_work_types:
                            work_type_summary = []
                            for work_type in all_work_types:
                                if work_type and pd.notna(work_type) and work_type != 'Unknown':
                                    olb_count = olb_work_types.get(work_type, 0)
                                    rtc_count = rtc_work_types.get(work_type, 0)
                                    work_type_summary.append({
                                        'Work Type': work_type,
                                        'OLB Jobs': olb_count,
                                        'RTC Jobs': rtc_count,
                                        'Total Jobs': olb_count + rtc_count
                                    })
                            
                            # Sort by total jobs descending
                            work_type_summary = sorted(work_type_summary, key=lambda x: x['Total Jobs'], reverse=True)
                            
                            # Total jobs summary first
                            total_olb_jobs = sum(item['OLB Jobs'] for item in work_type_summary)
                            total_rtc_jobs = sum(item['RTC Jobs'] for item in work_type_summary)
                            total_jobs = total_olb_jobs + total_rtc_jobs
                            
                            col1, col2, col3 = st.columns(3)
                            with col1:
                                st.metric("Total Jobs", total_jobs)
                            with col2:
                                st.metric("OLB Jobs", total_olb_jobs)
                            with col3:
                                st.metric("RTC Jobs", total_rtc_jobs)
                            
                            # Jobs breakdown table
                            st.write("**Jobs Generated:**")
                            work_type_df = pd.DataFrame(work_type_summary)
                            st.dataframe(work_type_df, use_container_width=True)
                            
                        else:
                            st.info("No job data found for this campaign group")
                        
                        st.markdown("---")
                        st.subheader("3. Keyword Analysis")

                        # Combine keywords from both OLB and RTC with detailed information
                        keyword_data = []

                        # Process OLB keywords with client type and postcode
                        if not olb_df.empty and 'Keyword' in olb_df.columns and 'WorkType' in olb_df.columns:
                            for idx, row in olb_df.iterrows():
                                keyword = row.get('Keyword', 'Unknown')
                                work_type = row.get('WorkType', 'Unknown')
                                client_type = row.get('ClientType', 'Unknown')
                                postcode_prefix = row.get('PostcodePrefix', 'Unknown')
                                
                                # Only include New Client and Existing Client
                                if client_type in ['New Client', 'Existing Client']:
                                    keyword_data.append({
                                        'Keyword': keyword,
                                        'Work Type': work_type,
                                        'Client Type': client_type,
                                        'Postcode': postcode_prefix,
                                        'Source': 'OLB'
                                    })

                        # Process RTC keywords with client type and postcode
                        if not rtc_df.empty and 'Keyword' in rtc_df.columns and 'WorkType' in rtc_df.columns:
                            for idx, row in rtc_df.iterrows():
                                keyword = row.get('Keyword', 'Unknown')
                                work_type = row.get('WorkType', 'Unknown')
                                client_type = row.get('ClientType', 'Unknown')
                                postcode_prefix = row.get('PostcodePrefix', 'Unknown')
                                
                                # Only include New Client and Existing Client
                                if client_type in ['New Client', 'Existing Client']:
                                    keyword_data.append({
                                        'Keyword': keyword,
                                        'Work Type': work_type,
                                        'Client Type': client_type,
                                        'Postcode Prefix': postcode_prefix,
                                        'Source': 'RTC'
                                    })

                        if keyword_data:
                            # Create keyword DataFrame
                            keyword_df = pd.DataFrame(keyword_data)
                            
                            # Create aggregated view
                            keyword_summary = keyword_df.groupby(['Keyword', 'Work Type', 'Client Type', 'Postcode Prefix']).agg({
                                'Source': lambda x: f"OLB: {sum(x=='OLB')}, RTC: {sum(x=='RTC')}"
                            }).reset_index()
                            keyword_summary.columns = ['Keyword', 'Work Type', 'Client Type', 'Postcode Prefix', 'Jobs (OLB/RTC)']
                            
                            # Calculate total jobs
                            keyword_summary['Total Jobs'] = keyword_summary['Jobs (OLB/RTC)'].apply(
                                lambda x: sum(int(part.split(': ')[1]) for part in x.split(', '))
                            )
                            
                            # Sort by total jobs descending
                            keyword_summary = keyword_summary.sort_values('Total Jobs', ascending=False)
                            
                            # Display summary metrics
                            total_keywords = keyword_df['Keyword'].nunique()
                            total_jobs_from_keywords = len(keyword_df)
                            
                            col1, col2, col3 = st.columns(3)
                            with col1:
                                st.metric("Total Unique Keywords", total_keywords)
                            with col2:
                                st.metric("Total Jobs from Keywords", total_jobs_from_keywords)
                            with col3:
                                new_client_jobs = len(keyword_df[keyword_df['Client Type'] == 'New Client'])
                                st.metric("New Client Jobs", new_client_jobs)
                            
                            # Display keyword breakdown table
                            st.write("**Keyword Performance:**")
                            
                            # Reorder columns for better display
                            display_columns = ['Keyword', 'Work Type', 'Client Type', 'Postcode Prefix', 'Jobs (OLB/RTC)', 'Total Jobs']
                            keyword_summary = keyword_summary[display_columns]
                            
                            st.dataframe(keyword_summary, use_container_width=True, hide_index=True)
                            
                            # Additional breakdown: Keywords by Client Type
                            with st.expander("📊 Keyword Breakdown by Client Type"):
                                client_type_breakdown = keyword_df.groupby(['Keyword', 'Client Type']).size().reset_index(name='Job Count')
                                client_type_pivot = client_type_breakdown.pivot(index='Keyword', columns='Client Type', values='Job Count').fillna(0)
                                client_type_pivot['Total'] = client_type_pivot.sum(axis=1)
                                client_type_pivot = client_type_pivot.sort_values('Total', ascending=False)
                                st.dataframe(client_type_pivot, use_container_width=True)
                            
                            # Download option for keywords
                            csv_keywords = keyword_summary.to_csv(index=False)
                            st.download_button(
                                "⬇️ Download Keyword Analysis",
                                data=csv_keywords.encode("utf-8"),
                                file_name=f"{selected_group}_keywords_{start_date}_{end_date}.csv",
                                mime="text/csv"
                            )
                        else:
                            st.info("No keyword data available for this campaign group")
                        
                        # 4. SUMMARY SECTION
                        st.markdown("---")
                        st.subheader("4. Summary")
                        
                        # Calculate total revenue
                        olb_revenue = olb_df['Revenue'].sum() if not olb_df.empty and 'Revenue' in olb_df.columns else 0
                        rtc_revenue = rtc_df['Revenue'].sum() if not rtc_df.empty and 'Revenue' in rtc_df.columns else 0
                        total_revenue = olb_revenue + rtc_revenue
                        
                        col1, col2 = st.columns(2)
                        with col1:
                            st.metric("Total Money Spent", f"£{total_spend:,.2f}", help="Google Ads spend for this campaign group")
                        with col2:
                            st.metric("Total Revenue Generated", f"£{total_revenue:,.2f}", help="Combined OLB + RTC revenue")
                        
                        # Revenue breakdown
                        if total_revenue > 0:
                            st.write("**Revenue Breakdown:**")
                            revenue_breakdown = pd.DataFrame({
                                'Source': ['OLB Revenue', 'RTC Revenue'],
                                'Amount': [f"£{olb_revenue:,.2f}", f"£{rtc_revenue:,.2f}"]
                            })
                            st.dataframe(revenue_breakdown, use_container_width=True)
                        
                        # Download option
                        st.markdown("---")
                        if all_work_types:
                            csv_data = work_type_df.to_csv(index=False)
                            st.download_button(
                                "⬇️ Download Jobs Analysis",
                                data=csv_data.encode("utf-8"),
                                file_name=f"{selected_group}_analysis_{start_date}_{end_date}.csv",
                                mime="text/csv"
                            )
                        # 5. AFTERMATH SECTION (NEW - ADD AFTER SUMMARY)
                        st.markdown("---")
                        st.subheader("5. RTC Aftermath Analysis")
                        
                        with st.spinner("Analyzing RTC aftermath data..."):
                            # Get RTC Aftermath using the provided query
                            try:
                                if date_mode == "Single Day":
                                    date_filter = f"DAY_ONLY(CreatedDate) = {start_date.strftime('%Y-%m-%d')}"
                                else:
                                    date_filter = f"CreatedDate >= {start_str}T00:00:00Z AND CreatedDate <= {end_str}T23:59:59Z"
                                
                                rtc_aftermath_query = f"""
                                    SELECT 
                                        Id, 
                                        TYPEOF What WHEN WorkOrder THEN 
                                            Job__r.Raised_from_Root_Job__r.Name,
                                            Job__r.Name,
                                            Job__r.Charge_Net__c
                                        END 
                                    FROM Task
                                    WHERE ResponseTap_Call__r.RTap__Medium__c LIKE '%Paid Search%'
                                    AND ResponseTap_Call__r.RTap__Campaign__c LIKE '%{selected_group}%' 
                                    AND {date_filter}
                                    AND WhatId IN (SELECT Id FROM WorkOrder WHERE Job__r.Raised_from_Job__c != null)
                                    ORDER BY Job__r.Raised_from_Root_Job__r.Name DESC
                                """
                                
                                aftermath_result = sf.query_all(rtc_aftermath_query)
                                
                                if aftermath_result['records']:
                                    aftermath_df = pd.DataFrame(aftermath_result['records'])
                                    
                                    # Extract revenue from TYPEOF What structure
                                    if 'What' in aftermath_df.columns:
                                        aftermath_df['Root_Job_Name'] = aftermath_df['What'].apply(
                                            lambda x: x.get('Job__r', {}).get('Raised_from_Root_Job__r', {}).get('Name') 
                                            if isinstance(x, dict) and x else None
                                        )
                                        aftermath_df['Job_Name'] = aftermath_df['What'].apply(
                                            lambda x: x.get('Job__r', {}).get('Name') 
                                            if isinstance(x, dict) and x else None
                                        )
                                        aftermath_df['Job_Charge_Net'] = aftermath_df['What'].apply(
                                            lambda x: x.get('Job__r', {}).get('Charge_Net__c') 
                                            if isinstance(x, dict) and x else None
                                        )
                                    
                                    # Drop nested columns
                                    aftermath_df = aftermath_df.drop(columns=['What', 'attributes'], errors='ignore')
                                    
                                    # Convert charge to numeric
                                    aftermath_df['Job_Charge_Net'] = pd.to_numeric(aftermath_df['Job_Charge_Net'], errors='coerce').fillna(0)
                                    
                                    # Calculate aftermath metrics
                                    total_subsequent_jobs = len(aftermath_df)
                                    total_subsequent_revenue = aftermath_df['Job_Charge_Net'].sum()
                                    
                                else:
                                    total_subsequent_jobs = 0
                                    total_subsequent_revenue = 0
                                    aftermath_df = pd.DataFrame()
                                    
                            except Exception as e:
                                st.warning(f"Could not fetch RTC aftermath data: {str(e)}")
                                total_subsequent_jobs = 0
                                total_subsequent_revenue = 0
                                aftermath_df = pd.DataFrame()

                        # Display aftermath metrics
                        col1, col2, col3 = st.columns(3)

                        with col1:
                            st.metric("Total Subsequent Jobs", f"{total_subsequent_jobs:,}", 
                                    help="Jobs generated from original RTC bookings")

                        with col2:
                            st.metric("Total Subsequent Revenue", f"£{total_subsequent_revenue:,.2f}", 
                                    help="Revenue from subsequent jobs")

                        with col3:
                            # Calculate adjusted total revenue
                            adjusted_total_revenue = total_revenue + total_subsequent_revenue
                            st.metric("Total Revenue (Adjusted)", f"£{adjusted_total_revenue:,.2f}", 
                                    help="Direct revenue + aftermath revenue")

                        # Show breakdown if aftermath data exists
                        if not aftermath_df.empty:
                            with st.expander("📋 View Aftermath Jobs Details"):
                                display_aftermath = aftermath_df[['Root_Job_Name', 'Job_Name', 'Job_Charge_Net']].copy()
                                display_aftermath.columns = ['Parent Job', 'Subsequent Job', 'Revenue']
                                display_aftermath['Revenue'] = display_aftermath['Revenue'].apply(lambda x: f"£{x:,.2f}")
                                st.dataframe(display_aftermath, use_container_width=True, hide_index=True)
                                
                                # Download option
                                csv_aftermath = aftermath_df.to_csv(index=False)
                                st.download_button(
                                    "⬇️ Download Aftermath Data",
                                    data=csv_aftermath.encode("utf-8"),
                                    file_name=f"{selected_group}_aftermath_{start_date}_{end_date}.csv",
                                    mime="text/csv"
                                )
                        else:
                            st.info("No subsequent jobs found for this campaign group in the selected period")
        else:
            st.info("Upload Google Ads data to access campaign group analysis")
            st.markdown("""
            **This analysis shows 4 key sections:**
            1. **Clients** - How many OLB and RTC clients, breakdown by new vs existing, areas of new clients
            2. **Jobs** - How many jobs the campaign group generated and what types of jobs
            3. **Keywords** - Which keywords generated which work types and job counts
            4. **Summary** - Total spend vs total revenue for the campaign group
            """)
                                
        
    with tab6:
        st.subheader("🔍 Query Diagnostics")
        
        # Show the actual queries being used
        with st.expander("View SOQL Queries"):
            st.json({
                "Instance": instance,
                "Date Range": {
                    "Start": start_date.strftime('%Y-%m-%d'),
                    "End": end_date.strftime('%Y-%m-%d')
                },
                "Objects Used": {
                    "Calls": "RTap__ResponseTap_Call__c",
                    "Online Bookings": "Online_Bookings__c",
                    "Work Orders": "WorkOrder"
                },
                "Fields": {
                    "Call Date": "Call_Date__c",
                    "Medium": "RTap__Medium__c",
                    "Call Type": "Predicted_Type_of_Call__c",
                    "Summary": "Predicted_Summary__c",
                    "OLB Medium": "AFL_UTM_Medium__c"
                }
            })
        
        # Test queries section
        st.markdown("---")
        if st.checkbox("Run Custom Test Query"):
            custom_query = st.text_area(
                "Enter SOQL Query",
                height=100
            )
            
            if st.button("Execute Query"):
                try:
                    result = sf.query(custom_query)
                    df_result = pd.DataFrame(result['records'])
                    if 'attributes' in df_result.columns:
                        df_result = df_result.drop('attributes', axis=1)
                    st.success(f"Found {len(df_result)} records")
                    st.dataframe(df_result)
                except Exception as e:
                    st.error(f"Query failed: {str(e)}")

else:
    st.error("❌ Failed to connect to Salesforce. Please check your credentials in `.streamlit/secrets.toml`")
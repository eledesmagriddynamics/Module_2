"""Main Streamlit application."""
import streamlit as st
import pandas as pd
import os
from typing import Dict, List
import tempfile
import zipfile
from io import BytesIO

from ddl_parser import DDLParser
from data_generator import DataGenerator
from data_storage import DataStorage
from config import Config


# Page configuration
st.set_page_config(
    page_title="Synthetic Data Generator",
    page_icon="🔮",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialize session state
if 'generated_data' not in st.session_state:
    st.session_state.generated_data = None
if 'tables' not in st.session_state:
    st.session_state.tables = None
if 'current_session_id' not in st.session_state:
    st.session_state.current_session_id = None
if 'data_generator' not in st.session_state:
    try:
        st.session_state.data_generator = DataGenerator()
    except Exception as e:
        st.session_state.data_generator = None
        st.error(f"Failed to initialize data generator: {str(e)}")
if 'data_storage' not in st.session_state:
    st.session_state.data_storage = DataStorage()


def main():
    """Main application entry point."""
    st.title("🔮 Synthetic Data Generator")
    st.markdown("Generate realistic synthetic data from SQL schemas using AI")
    
    # Sidebar navigation
    st.sidebar.title("Navigation")
    page = st.sidebar.radio(
        "Select Page",
        ["Data Generation", "Talk to your data"]
    )
    
    if page == "Data Generation":
        render_data_generation_page()
    elif page == "Talk to your data":
        render_talk_to_data_page()


def render_data_generation_page():
    """Render the data generation page."""
    st.header("📊 Data Generation")
    
    # File upload section
    st.subheader("1. Upload DDL Schema")
    uploaded_file = st.file_uploader(
        "Upload DDL file (.sql, .txt, .ddl)",
        type=['sql', 'txt', 'ddl'],
        help="Upload a SQL DDL file containing CREATE TABLE statements"
    )
    
    # Manual DDL input
    st.subheader("Or enter DDL manually")
    ddl_text = st.text_area(
        "DDL Schema",
        height=200,
        placeholder="CREATE TABLE users (\n  id INTEGER PRIMARY KEY,\n  name VARCHAR(100) NOT NULL,\n  email VARCHAR(255) UNIQUE\n);"
    )
    
    # Get DDL content
    ddl_content = None
    if uploaded_file is not None:
        ddl_content = uploaded_file.read().decode('utf-8')
        st.success(f"✅ File uploaded: {uploaded_file.name}")
    elif ddl_text:
        ddl_content = ddl_text
    
    # Generation parameters
    st.subheader("2. Generation Parameters")
    col1, col2 = st.columns(2)
    
    with col1:
        rows_per_table = st.number_input(
            "Rows per table",
            min_value=1,
            max_value=10000,
            value=1000,
            step=100,
            help="Number of rows to generate for each table"
        )
    
    with col2:
        temperature = st.slider(
            "Temperature",
            min_value=0.0,
            max_value=1.0,
            value=0.7,
            step=0.1,
            help="Controls randomness in generation. Higher = more creative"
        )
    
    # Instructions
    st.subheader("3. Additional Instructions (Optional)")
    instructions = st.text_area(
        "Data generation instructions",
        height=100,
        placeholder="e.g., 'Generate realistic customer data with diverse demographics', 'Use US addresses only', etc."
    )
    
    # Generate button
    st.subheader("4. Generate Data")
    generate_button = st.button("🚀 Generate Data", type="primary", use_container_width=True)
    
    # Parse DDL if provided
    if ddl_content and not st.session_state.tables:
        try:
            parser = DDLParser()
            tables = parser.parse(ddl_content)
            if tables:
                st.session_state.tables = tables
                st.success(f"✅ Parsed {len(tables)} table(s)")
                # Display parsed schema
                with st.expander("📋 Parsed Schema"):
                    for table_name, table in tables.items():
                        st.write(f"**{table_name}**")
                        df_cols = pd.DataFrame([
                            {
                                "Column": col.name,
                                "Type": col.data_type,
                                "Nullable": "No" if not col.nullable else "Yes",
                                "Primary Key": "Yes" if col.is_primary_key else "No",
                                "Foreign Key": f"{col.references_table}.{col.references_column}" if col.is_foreign_key else "-"
                            }
                            for col in table.columns
                        ])
                        st.dataframe(df_cols, use_container_width=True)
            else:
                st.warning("⚠️ No tables found in DDL. Please check your schema.")
        except Exception as e:
            st.error(f"❌ Error parsing DDL: {str(e)}")
            st.session_state.tables = None
    
    # Generate data
    if generate_button:
        if not ddl_content:
            st.error("❌ Please provide a DDL schema first")
        elif not st.session_state.tables:
            st.error("❌ Please provide a valid DDL schema")
        elif not st.session_state.data_generator:
            st.error("❌ Data generator not initialized. Check your configuration.")
        else:
            with st.spinner("🔄 Generating synthetic data... This may take a while."):
                try:
                    generated_data = st.session_state.data_generator.generate_data(
                        tables=st.session_state.tables,
                        rows_per_table=rows_per_table,
                        instructions=instructions if instructions else None,
                        temperature=temperature
                    )
                    
                    if generated_data:
                        st.session_state.generated_data = generated_data
                        # Save data
                        session_id = st.session_state.data_storage.save_data(generated_data)
                        st.session_state.current_session_id = session_id
                        st.success(f"✅ Generated data for {len(generated_data)} table(s)")
                    else:
                        st.error("❌ Failed to generate data")
                except Exception as e:
                    st.error(f"❌ Error generating data: {str(e)}")
                    st.exception(e)
    
    # Display generated data
    if st.session_state.generated_data:
        st.subheader("5. Preview Generated Data")
        
        # Table selector
        table_names = list(st.session_state.generated_data.keys())
        selected_table = st.selectbox("Select table to preview", table_names)
        
        if selected_table:
            table_data = st.session_state.generated_data[selected_table]
            if table_data:
                df = pd.DataFrame(table_data)
                st.dataframe(df, use_container_width=True, height=400)
                
                # Modification section
                st.subheader(f"6. Modify Data for {selected_table}")
                modification_prompt = st.text_area(
                    "Enter modification instructions",
                    height=100,
                    placeholder="e.g., 'Change all email domains to @example.com', 'Increase all prices by 10%', etc."
                )
                
                modify_button = st.button(f"✏️ Apply Modifications to {selected_table}", use_container_width=True)
                
                if modify_button and modification_prompt:
                    with st.spinner("🔄 Applying modifications..."):
                        try:
                            modified_data = st.session_state.data_generator.modify_data(
                                table_name=selected_table,
                                current_data=table_data,
                                modification_prompt=modification_prompt,
                                temperature=temperature
                            )
                            
                            if modified_data:
                                st.session_state.generated_data[selected_table] = modified_data
                                # Update saved data
                                st.session_state.data_storage.save_data(
                                    st.session_state.generated_data,
                                    st.session_state.current_session_id
                                )
                                st.success("✅ Data modified successfully!")
                                st.rerun()
                            else:
                                st.error("❌ Failed to modify data")
                        except Exception as e:
                            st.error(f"❌ Error modifying data: {str(e)}")
                            st.exception(e)
        
        # Download section
        st.subheader("7. Download Data")
        col1, col2 = st.columns(2)
        
        with col1:
            if st.button("📥 Download as ZIP", use_container_width=True):
                try:
                    zip_path = st.session_state.data_storage.export_to_zip(
                        st.session_state.generated_data
                    )
                    with open(zip_path, 'rb') as f:
                        st.download_button(
                            label="⬇️ Download ZIP file",
                            data=f.read(),
                            file_name=os.path.basename(zip_path),
                            mime="application/zip"
                        )
                except Exception as e:
                    st.error(f"❌ Error creating ZIP: {str(e)}")
        
        with col2:
            if st.button("📥 Download as CSV files", use_container_width=True):
                try:
                    csv_dir = st.session_state.data_storage.export_to_csv(
                        st.session_state.generated_data
                    )
                    # Create a ZIP of CSV files
                    zip_buffer = BytesIO()
                    with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zipf:
                        for filename in os.listdir(csv_dir):
                            if filename.endswith('.csv'):
                                file_path = os.path.join(csv_dir, filename)
                                zipf.write(file_path, filename)
                    
                    zip_buffer.seek(0)
                    st.download_button(
                        label="⬇️ Download CSV ZIP",
                        data=zip_buffer.read(),
                        file_name=f"data_export_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}.zip",
                        mime="application/zip"
                    )
                except Exception as e:
                    st.error(f"❌ Error creating CSV files: {str(e)}")


def render_talk_to_data_page():
    """Render the talk to your data page."""
    st.header("💬 Talk to your Data")
    st.info("🚧 This feature will be implemented in Phase 2 & 3")
    
    # List available sessions
    sessions = st.session_state.data_storage.list_sessions()
    
    if sessions:
        st.subheader("Available Data Sessions")
        session_options = [f"{s['session_id']} ({s.get('created_at', 'Unknown date')})" for s in sessions]
        selected_session = st.selectbox("Select a data session", session_options)
        
        if selected_session:
            session_id = sessions[session_options.index(selected_session)]['session_id']
            try:
                loaded_data = st.session_state.data_storage.load_data(session_id)
                st.success(f"✅ Loaded {len(loaded_data)} table(s)")
                # Display tables
                for table_name, rows in loaded_data.items():
                    with st.expander(f"📊 {table_name} ({len(rows)} rows)"):
                        if rows:
                            df = pd.DataFrame(rows)
                            st.dataframe(df.head(100), use_container_width=True)
            except Exception as e:
                st.error(f"❌ Error loading session: {str(e)}")
    else:
        st.warning("No data sessions available. Generate some data first!")


if __name__ == "__main__":
    main()


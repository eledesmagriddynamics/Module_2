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
from chat_interface import ChatInterface
import time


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
if 'chat_history' not in st.session_state:
    st.session_state.chat_history = []
if 'chat_interface' not in st.session_state:
    try:
        if st.session_state.data_generator and hasattr(st.session_state.data_generator, 'client'):
            st.session_state.chat_interface = ChatInterface(
                st.session_state.data_generator.client,
                st.session_state.data_generator.model_name
            )
        else:
            st.session_state.chat_interface = None
    except Exception as e:
        st.session_state.chat_interface = None
        st.error(f"Failed to initialize chat interface: {str(e)}")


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
    st.markdown("Upload your generated data file to start querying it with natural language.")
    
    # Check if chat interface is available
    if st.session_state.chat_interface is None:
        st.error("❌ Chat interface not available. Please ensure data generator is initialized.")
        return
    
    # Database connection status
    try:
        if not st.session_state.chat_interface.db_manager.test_connection():
            st.error("❌ Database connection issue. Please check your PostgreSQL configuration.")
            st.info("💡 Tip: Make sure PostgreSQL is running: `docker compose up -d postgres`")
            return
    except Exception as e:
        st.error(f"❌ Database connection error: {str(e)}")
        st.info("💡 Tip: Make sure PostgreSQL is running: `docker compose up -d postgres`")
        return
    
    # Initialize data loaded flag in session state
    if 'data_loaded' not in st.session_state:
        st.session_state.data_loaded = False
    
    # Check if data is already loaded
    schemas = st.session_state.chat_interface.get_schema_info()
    if schemas and len(schemas) > 0:
        st.session_state.data_loaded = True
    
    # Step 1: Upload data file
    if not st.session_state.data_loaded:
        st.subheader("📤 Step 1: Upload Generated Data")
        st.info("📋 Please upload a ZIP file containing your generated data (downloaded from the 'Data Generation' tab).")
        
        uploaded_file = st.file_uploader(
            "Upload ZIP file with generated data",
            type=['zip'],
            help="Upload a ZIP file that was downloaded from the Data Generation tab"
        )
        
        if uploaded_file is not None:
            try:
                with st.spinner("📥 Loading data from ZIP file..."):
                    # Load data from ZIP
                    loaded_data = st.session_state.data_storage.load_from_zip(uploaded_file)
                    
                    if loaded_data:
                        st.success(f"✅ Loaded {len(loaded_data)} table(s) from ZIP file!")
                        
                        # Show preview of loaded tables
                        with st.expander("📋 Preview loaded tables"):
                            for table_name, rows in loaded_data.items():
                                st.write(f"**{table_name}**: {len(rows)} rows")
                        
                        # Load data into database
                        st.subheader("💾 Step 2: Load Data to Database")
                        if st.button("📥 Load Data to Database", type="primary"):
                            try:
                                with st.spinner("Loading data to database..."):
                                    st.session_state.chat_interface.db_manager.load_data_to_database(loaded_data)
                                    st.session_state.chat_interface.refresh_schemas()
                                    st.session_state.data_loaded = True
                                    st.success("✅ Data loaded to database successfully!")
                                    st.rerun()
                            except Exception as e:
                                st.error(f"❌ Error loading data to database: {str(e)}")
                                with st.expander("🔍 Error Details"):
                                    st.exception(e)
                    else:
                        st.warning("⚠️ No data found in ZIP file. Please check the file format.")
            except Exception as e:
                st.error(f"❌ Error reading ZIP file: {str(e)}")
                with st.expander("🔍 Error Details"):
                    st.exception(e)
        
        # Show instructions
        st.info("""
        💡 **Instructions:**
        1. Go to the **"Data Generation"** tab
        2. Generate your data
        3. Download the data as a ZIP file
        4. Come back to this tab and upload the ZIP file
        5. Click "Load Data to Database" to start querying
        """)
        
        return  # Don't show chat interface until data is loaded
    
    # Step 2: Show chat interface (data is loaded)
    col1, col2 = st.columns([3, 1])
    with col1:
        st.success("✅ Data is loaded and ready for querying!")
    with col2:
        if st.button("🔄 Upload New Data", help="Clear current data and upload a new file"):
            # Clear database tables
            try:
                schemas = st.session_state.chat_interface.get_schema_info()
                if schemas:
                    db_manager = st.session_state.chat_interface.db_manager
                    if not db_manager.connection:
                        db_manager.connect()
                    cursor = db_manager.connection.cursor()
                    for table_name in schemas.keys():
                        cursor.execute(f'DROP TABLE IF EXISTS "{table_name}" CASCADE;')
                    db_manager.connection.commit()
                    cursor.close()
            except Exception as e:
                st.warning(f"Could not clear tables: {str(e)}")
            
            # Reset state
            st.session_state.data_loaded = False
            st.session_state.chat_history = []
            st.session_state.chat_interface.refresh_schemas()
            st.rerun()
    
    # Display database schema info
    with st.expander("📋 Database Schema", expanded=False):
        schemas = st.session_state.chat_interface.get_schema_info()
        if schemas:
            for table_name, schema_df in schemas.items():
                st.write(f"**{table_name}**")
                st.dataframe(schema_df, use_container_width=True, hide_index=True)
        else:
            st.info("No tables found in database.")
    
    # Chat interface
    st.subheader("💭 Conversation")
    
    # Display chat history
    chat_container = st.container()
    with chat_container:
        for i, message in enumerate(st.session_state.chat_history):
            with st.chat_message(message["role"]):
                st.write(message["content"])
                
                # Show SQL query if available
                if "sql" in message and message["sql"]:
                    with st.expander("🔍 Generated SQL Query"):
                        st.code(message["sql"], language="sql")
                
                # Show data table if available
                if "data" in message and message["data"] is not None:
                    st.write("**Query Results:**")
                    st.dataframe(message["data"], use_container_width=True)
                
                # Show visualization if available
                if "visualization" in message and message["visualization"]:
                    st.write("**Visualization:**")
                    st.image(message["visualization"], use_container_width=True)
                
                # Show errors if any
                if "error" in message and message["error"]:
                    st.error(f"❌ Error: {message['error']}")
                
                # Show warnings if any
                if "warning" in message and message["warning"]:
                    st.warning(message["warning"])
    
    # User input
    user_query = st.chat_input("Ask a question about your data...")
    
    if user_query:
        # Add user message to history
        st.session_state.chat_history.append({
            "role": "user",
            "content": user_query
        })
        
        # Display user message
        with st.chat_message("user"):
            st.write(user_query)
        
        # Process query with streaming effect
        with st.chat_message("assistant"):
            message_placeholder = st.empty()
            
            # Show thinking indicator
            thinking_text = "🤔 Analyzing your query..."
            message_placeholder.write(thinking_text)
            
            # Process query
            try:
                response = st.session_state.chat_interface.process_query(user_query)
                
                # Build response content
                response_parts = []
                
                if response.get('warning'):
                    st.warning(response['warning'])
                    response_parts.append(response['warning'])
                
                if response.get('error'):
                    st.error(f"❌ {response['error']}")
                    response_parts.append(f"Error: {response['error']}")
                else:
                    # Show SQL query
                    if response.get('sql'):
                        with st.expander("🔍 Generated SQL Query"):
                            st.code(response['sql'], language="sql")
                        response_parts.append("Generated SQL query and executed successfully.")
                    
                    # Show data results
                    if response.get('data') is not None:
                        df = response['data']
                        if df.empty:
                            response_parts.append("Query executed but returned no results.")
                        else:
                            st.write("**Query Results:**")
                            st.dataframe(df, use_container_width=True)
                            response_parts.append(f"Found {len(df)} row(s).")
                    
                    # Show visualization
                    if response.get('visualization'):
                        st.write("**Visualization:**")
                        st.image(response['visualization'], use_container_width=True)
                        response_parts.append("Generated visualization.")
                
                # Update message placeholder with final response
                final_response = " ".join(response_parts) if response_parts else "Query processed."
                message_placeholder.write(final_response)
                
                # Add assistant response to history
                assistant_message = {
                    "role": "assistant",
                    "content": final_response,
                    "sql": response.get('sql'),
                    "data": response.get('data'),
                    "visualization": response.get('visualization'),
                    "error": response.get('error'),
                    "warning": response.get('warning')
                }
                st.session_state.chat_history.append(assistant_message)
                
            except Exception as e:
                error_msg = f"❌ Error processing query: {str(e)}"
                message_placeholder.error(error_msg)
                st.session_state.chat_history.append({
                    "role": "assistant",
                    "content": error_msg,
                    "error": str(e)
                })
        
        # Rerun to update the chat display
        st.rerun()
    
    # Clear chat button
    if st.session_state.chat_history:
        if st.button("🗑️ Clear Chat History"):
            st.session_state.chat_history = []
            st.rerun()


if __name__ == "__main__":
    main()


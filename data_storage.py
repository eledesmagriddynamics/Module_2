"""Data storage and export utilities."""
import os
import json
import zipfile
import pandas as pd
from typing import Dict, List
from datetime import datetime
from config import Config


class DataStorage:
    """Handles storage and export of generated data."""
    
    def __init__(self):
        self.config = Config()
        self._ensure_storage_directory()
    
    def _ensure_storage_directory(self):
        """Ensure the storage directory exists."""
        os.makedirs(self.config.DATA_STORAGE_PATH, exist_ok=True)
    
    def save_data(self, data: Dict[str, List[Dict]], session_id: str = None) -> str:
        """
        Save generated data to disk.
        
        Args:
            data: Dictionary mapping table names to row lists
            session_id: Optional session identifier
            
        Returns:
            Path to saved data directory
        """
        if session_id is None:
            session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        session_dir = os.path.join(self.config.DATA_STORAGE_PATH, session_id)
        os.makedirs(session_dir, exist_ok=True)
        
        # Save each table as CSV
        for table_name, rows in data.items():
            if rows:
                df = pd.DataFrame(rows)
                csv_path = os.path.join(session_dir, f"{table_name}.csv")
                df.to_csv(csv_path, index=False)
        
        # Save metadata
        metadata = {
            "session_id": session_id,
            "tables": list(data.keys()),
            "row_counts": {table: len(rows) for table, rows in data.items()},
            "created_at": datetime.now().isoformat()
        }
        
        metadata_path = os.path.join(session_dir, "metadata.json")
        with open(metadata_path, 'w') as f:
            json.dump(metadata, f, indent=2)
        
        return session_dir
    
    def load_data(self, session_id: str) -> Dict[str, List[Dict]]:
        """
        Load data from disk.
        
        Args:
            session_id: Session identifier
            
        Returns:
            Dictionary mapping table names to row lists
        """
        session_dir = os.path.join(self.config.DATA_STORAGE_PATH, session_id)
        
        if not os.path.exists(session_dir):
            raise FileNotFoundError(f"Session {session_id} not found")
        
        data = {}
        
        # Load metadata
        metadata_path = os.path.join(session_dir, "metadata.json")
        if os.path.exists(metadata_path):
            with open(metadata_path, 'r') as f:
                metadata = json.load(f)
        
        # Load each CSV file
        for filename in os.listdir(session_dir):
            if filename.endswith('.csv'):
                table_name = filename[:-4]  # Remove .csv extension
                csv_path = os.path.join(session_dir, filename)
                df = pd.read_csv(csv_path)
                data[table_name] = df.to_dict('records')
        
        return data
    
    def list_sessions(self) -> List[Dict]:
        """List all available data sessions."""
        sessions = []
        
        if not os.path.exists(self.config.DATA_STORAGE_PATH):
            return sessions
        
        for session_id in os.listdir(self.config.DATA_STORAGE_PATH):
            session_dir = os.path.join(self.config.DATA_STORAGE_PATH, session_id)
            if os.path.isdir(session_dir):
                metadata_path = os.path.join(session_dir, "metadata.json")
                if os.path.exists(metadata_path):
                    with open(metadata_path, 'r') as f:
                        metadata = json.load(f)
                    sessions.append(metadata)
                else:
                    # Create basic metadata if missing
                    sessions.append({
                        "session_id": session_id,
                        "created_at": datetime.fromtimestamp(
                            os.path.getctime(session_dir)
                        ).isoformat()
                    })
        
        return sorted(sessions, key=lambda x: x.get('created_at', ''), reverse=True)
    
    def export_to_zip(self, data: Dict[str, List[Dict]], filename: str = None) -> str:
        """
        Export data to a ZIP archive.
        
        Args:
            data: Dictionary mapping table names to row lists
            filename: Optional filename for the ZIP file
            
        Returns:
            Path to created ZIP file
        """
        if filename is None:
            filename = f"export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip"
        
        zip_path = os.path.join(self.config.DATA_STORAGE_PATH, filename)
        
        with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for table_name, rows in data.items():
                if rows:
                    df = pd.DataFrame(rows)
                    csv_content = df.to_csv(index=False)
                    zipf.writestr(f"{table_name}.csv", csv_content)
        
        return zip_path
    
    def export_to_csv(self, data: Dict[str, List[Dict]], output_dir: str = None) -> str:
        """
        Export data to CSV files in a directory.
        
        Args:
            data: Dictionary mapping table names to row lists
            output_dir: Optional output directory
            
        Returns:
            Path to output directory
        """
        if output_dir is None:
            output_dir = os.path.join(
                self.config.DATA_STORAGE_PATH,
                f"export_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            )
        
        os.makedirs(output_dir, exist_ok=True)
        
        for table_name, rows in data.items():
            if rows:
                df = pd.DataFrame(rows)
                csv_path = os.path.join(output_dir, f"{table_name}.csv")
                df.to_csv(csv_path, index=False)
        
        return output_dir
    
    def load_from_zip(self, zip_file) -> Dict[str, List[Dict]]:
        """
        Load data from an uploaded ZIP file.
        
        Args:
            zip_file: File-like object (from Streamlit file_uploader)
            
        Returns:
            Dictionary mapping table names to row lists
        """
        import io
        
        data = {}
        
        # Read ZIP file from bytes
        if isinstance(zip_file, bytes):
            zip_buffer = io.BytesIO(zip_file)
        else:
            zip_buffer = io.BytesIO(zip_file.read())
        
        with zipfile.ZipFile(zip_buffer, 'r') as zipf:
            # Get list of CSV files in the ZIP
            csv_files = [f for f in zipf.namelist() if f.endswith('.csv')]
            
            for csv_file in csv_files:
                # Extract table name from filename (remove .csv extension)
                table_name = csv_file.replace('.csv', '').split('/')[-1]  # Handle subdirectories
                
                # Read CSV content
                csv_content = zipf.read(csv_file).decode('utf-8')
                df = pd.read_csv(io.StringIO(csv_content))
                
                # Convert to list of dictionaries
                data[table_name] = df.to_dict('records')
        
        return data


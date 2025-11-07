"""Chat interface for talking to your data."""
import pandas as pd
from typing import List, Dict, Optional
from database_manager import DatabaseManager
from sql_generator import SQLQueryGenerator
from visualization_generator import VisualizationGenerator
from guardrails import Guardrails
from config import Config


class ChatInterface:
    """Manages the conversational interface for data queries."""
    
    def __init__(self, client, model_name: str):
        self.client = client
        self.model_name = model_name
        self.db_manager = DatabaseManager()
        self.sql_generator = SQLQueryGenerator(client, model_name)
        self.viz_generator = VisualizationGenerator()
        self.guardrails = Guardrails()
        
        # Initialize database connection
        try:
            self.db_manager.connect()
            self.schemas = self.db_manager.get_all_schemas()
        except Exception as e:
            # Don't raise error here, just log it
            # The UI will handle showing the error
            self.schemas = {}
    
    def process_query(self, user_query: str) -> Dict:
        """
        Process user query and return response with SQL, results, and visualization.
        
        Args:
            user_query: User's natural language query
            
        Returns:
            Dictionary with 'sql', 'data', 'visualization', 'error', 'warning'
        """
        response = {
            'sql': None,
            'data': None,
            'visualization': None,
            'error': None,
            'warning': None,
            'chart_type': None
        }
        
        # Check guardrails
        is_safe, warning = self.guardrails.check_prompt(user_query)
        if not is_safe:
            response['warning'] = warning
            return response
        
        # Sanitize input
        sanitized_query = self.guardrails.sanitize_input(user_query)
        
        # Detect if visualization is requested
        viz_keywords = ['chart', 'graph', 'plot', 'visualize', 'visualization', 'show me', 'display']
        needs_visualization = any(keyword in sanitized_query.lower() for keyword in viz_keywords)
        
        # Detect chart type from query
        chart_type = self._detect_chart_type_from_query(sanitized_query)
        
        try:
            # Generate SQL query
            sql_query = self.sql_generator.generate_sql(sanitized_query, self.schemas)
            response['sql'] = sql_query
            
            # Execute SQL query
            df = self.db_manager.execute_query(sql_query)
            response['data'] = df
            
            # Generate visualization if data is available and visualization is requested or data suggests it
            if not df.empty and (needs_visualization or self._should_visualize(df)):
                viz_bytes = self.viz_generator.generate_visualization(
                    df, 
                    chart_type=chart_type if chart_type else "auto"
                )
                response['visualization'] = viz_bytes
                response['chart_type'] = chart_type
            
        except Exception as e:
            response['error'] = str(e)
        
        return response
    
    def _detect_chart_type_from_query(self, query: str) -> Optional[str]:
        """Detect chart type from user query."""
        query_lower = query.lower()
        
        if 'bar' in query_lower or 'column' in query_lower:
            return 'bar'
        elif 'line' in query_lower or 'trend' in query_lower or 'over time' in query_lower:
            return 'line'
        elif 'scatter' in query_lower:
            return 'scatter'
        elif 'histogram' in query_lower or 'distribution' in query_lower:
            return 'hist'
        elif 'box' in query_lower or 'boxplot' in query_lower:
            return 'box'
        elif 'heatmap' in query_lower or 'correlation' in query_lower:
            return 'heatmap'
        
        return None
    
    def _should_visualize(self, df: pd.DataFrame) -> bool:
        """Determine if data should be visualized based on its structure."""
        # Visualize if there are numeric columns suitable for plotting
        numeric_cols = df.select_dtypes(include=['number']).columns
        return len(numeric_cols) > 0 and len(df) > 0
    
    def get_schema_info(self) -> Dict:
        """Get database schema information."""
        return self.schemas
    
    def refresh_schemas(self):
        """Refresh schema information from database."""
        try:
            if self.db_manager.connection is None:
                self.db_manager.connect()
            self.schemas = self.db_manager.get_all_schemas()
        except Exception as e:
            # Log error but don't raise
            print(f"Warning: Failed to refresh schemas: {str(e)}")
            self.schemas = {}


"""SQL query generator using Gemini."""
import re
import pandas as pd
from typing import Dict, Optional
from google import genai
from google.genai import types
from config import Config
from database_manager import DatabaseManager


class SQLQueryGenerator:
    """Generates SQL queries from natural language using Gemini."""
    
    def __init__(self, client, model_name: str):
        self.client = client
        self.model_name = model_name
        self.db_manager = DatabaseManager()
    
    def generate_sql(self, user_query: str, table_schemas: Dict) -> str:
        """
        Generate SQL query from natural language.
        
        Args:
            user_query: Natural language query
            table_schemas: Dictionary mapping table names to their schemas
            
        Returns:
            SQL query string
        """
        # Build schema context
        schema_context = self._build_schema_context(table_schemas)
        
        # Build prompt
        prompt = self._build_sql_generation_prompt(user_query, schema_context)
        
        # Generate SQL using Gemini
        try:
            config = types.GenerateContentConfig(
                temperature=0.1,  # Lower temperature for more deterministic SQL
                response_mime_type='text/plain'
            )
            
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=prompt,
                config=config
            )
            
            sql_query = response.text.strip()
            
            # Extract SQL from markdown code blocks if present
            sql_query = self._extract_sql_from_response(sql_query)
            
            return sql_query
        except Exception as e:
            raise Exception(f"Failed to generate SQL: {str(e)}")
    
    def _build_schema_context(self, table_schemas: Dict) -> str:
        """Build schema context string from table schemas."""
        context_parts = ["Database Schema:"]
        
        for table_name, schema_df in table_schemas.items():
            context_parts.append(f"\nTable: {table_name}")
            context_parts.append("Columns:")
            for _, row in schema_df.iterrows():
                col_info = f"  - {row['column_name']}: {row['data_type']}"
                if row['is_nullable'] == 'NO':
                    col_info += " (NOT NULL)"
                if pd.notna(row['column_default']):
                    col_info += f" (DEFAULT: {row['column_default']})"
                context_parts.append(col_info)
        
        return "\n".join(context_parts)
    
    def _build_sql_generation_prompt(self, user_query: str, schema_context: str) -> str:
        """Build prompt for SQL generation."""
        prompt = f"""You are a SQL query expert. Generate a valid PostgreSQL SQL query based on the user's natural language request.

{schema_context}

User Query: {user_query}

Instructions:
1. Generate ONLY a valid PostgreSQL SQL query
2. Use proper JOIN syntax when querying multiple tables
3. Support aggregation functions (COUNT, SUM, AVG, MAX, MIN, etc.)
4. Use proper WHERE clauses for filtering
5. Use GROUP BY when aggregating data
6. Use ORDER BY for sorting when appropriate
7. Do NOT include any explanations or markdown formatting - just the SQL query
8. If the query requires data that doesn't exist in the schema, return a comment explaining why

SQL Query:"""
        
        return prompt
    
    def _extract_sql_from_response(self, response: str) -> str:
        """Extract SQL query from response, handling markdown code blocks."""
        # Remove markdown code blocks
        sql_query = response
        
        # Remove ```sql or ``` markers
        sql_query = re.sub(r'```sql\s*', '', sql_query)
        sql_query = re.sub(r'```\s*', '', sql_query)
        
        # Remove leading/trailing whitespace
        sql_query = sql_query.strip()
        
        # Remove SQL comments that might be explanations
        lines = sql_query.split('\n')
        cleaned_lines = []
        for line in lines:
            # Keep SQL comments that are part of the query
            if line.strip().startswith('--') and 'explain' not in line.lower():
                continue
            cleaned_lines.append(line)
        
        return '\n'.join(cleaned_lines).strip()


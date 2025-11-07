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
            
            # Normalize SQL to ensure table names are properly quoted
            sql_query = self._normalize_table_names(sql_query, table_schemas)
            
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
2. IMPORTANT: Use double quotes around table names and column names (e.g., "Reviews", "customer_id") to handle case sensitivity
3. Use proper JOIN syntax when querying multiple tables
4. Support aggregation functions (COUNT, SUM, AVG, MAX, MIN, etc.)
5. Use proper WHERE clauses for filtering
6. Use GROUP BY when aggregating data
7. Use ORDER BY for sorting when appropriate
8. Do NOT include any explanations or markdown formatting - just the SQL query
9. If the query requires data that doesn't exist in the schema, return a comment explaining why

Example: SELECT * FROM "Reviews" WHERE "rating" > 4;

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
    
    def _normalize_table_names(self, sql_query: str, table_schemas: Dict) -> str:
        """
        Normalize SQL query to ensure table names are properly quoted.
        PostgreSQL requires quoted identifiers for case-sensitive names.
        """
        # Get list of actual table names from schemas
        actual_table_names = list(table_schemas.keys())
        
        # Sort by length (longest first) to avoid partial matches
        actual_table_names.sort(key=len, reverse=True)
        
        # For each actual table name, replace unquoted occurrences with quoted version
        for table_name in actual_table_names:
            # Skip if already quoted in the query
            if f'"{table_name}"' in sql_query:
                continue
            
            # Pattern to match unquoted table name after SQL keywords
            # Match: FROM table_name, JOIN table_name, UPDATE table_name, INSERT INTO table_name
            # Also match: table_name.column (for qualified column names)
            patterns = [
                (r'\bFROM\s+' + re.escape(table_name) + r'\b', f'FROM "{table_name}"'),
                (r'\bJOIN\s+' + re.escape(table_name) + r'\b', f'JOIN "{table_name}"'),
                (r'\bUPDATE\s+' + re.escape(table_name) + r'\b', f'UPDATE "{table_name}"'),
                (r'\bINTO\s+' + re.escape(table_name) + r'\b', f'INTO "{table_name}"'),
                (r'\b' + re.escape(table_name) + r'\.', f'"{table_name}".'),
            ]
            
            # Also handle case-insensitive matching
            table_lower = table_name.lower()
            patterns.extend([
                (r'\bFROM\s+' + re.escape(table_lower) + r'\b', f'FROM "{table_name}"'),
                (r'\bJOIN\s+' + re.escape(table_lower) + r'\b', f'JOIN "{table_name}"'),
                (r'\bUPDATE\s+' + re.escape(table_lower) + r'\b', f'UPDATE "{table_name}"'),
                (r'\bINTO\s+' + re.escape(table_lower) + r'\b', f'INTO "{table_name}"'),
                (r'\b' + re.escape(table_lower) + r'\.', f'"{table_name}".'),
            ])
            
            for pattern, replacement in patterns:
                sql_query = re.sub(pattern, replacement, sql_query, flags=re.IGNORECASE)
        
        return sql_query


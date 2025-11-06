"""Synthetic Data Generation Engine using Gemini 2.0 Flash."""
import json
import os
import re
from typing import Dict, List, Optional
import google.generativeai as genai
from langfuse import Langfuse, observe
try:
    from langfuse.decorators import langfuse_context
except ImportError:
    # Fallback for newer langfuse versions
    try:
        from langfuse import langfuse_context
    except ImportError:
        # If langfuse_context is not available, create a dummy
        class langfuse_context:
            @staticmethod
            def update_current_trace(**kwargs):
                pass
            @staticmethod
            def update_current_observation(**kwargs):
                pass
from config import Config
from ddl_parser import Table, Column, DDLParser


class DataGenerator:
    """Generates synthetic data based on DDL schemas using Gemini."""
    
    def __init__(self):
        self.config = Config()
        self.langfuse = None
        
        # Initialize Langfuse if credentials are provided
        if self.config.LANGFUSE_PUBLIC_KEY and self.config.LANGFUSE_SECRET_KEY:
            self.langfuse = Langfuse(
                public_key=self.config.LANGFUSE_PUBLIC_KEY,
                secret_key=self.config.LANGFUSE_SECRET_KEY,
                host=self.config.LANGFUSE_HOST
            )
        
        # Initialize Gemini
        self._initialize_gemini()
    
    def _initialize_gemini(self):
        """Initialize Gemini client with API key or Vertex AI."""
        try:
            from google import genai
            
            # Priority 1: Use Vertex AI with project/location (matching your working pattern)
            # Note: API key and project/location are mutually exclusive
            if self.config.GCP_PROJECT_ID and not self.config.GOOGLE_API_KEY:
                # Configure for Vertex AI with service account credentials
                if self.config.GOOGLE_APPLICATION_CREDENTIALS:
                    os.environ['GOOGLE_APPLICATION_CREDENTIALS'] = self.config.GOOGLE_APPLICATION_CREDENTIALS
                
                self.client = genai.Client(
                    vertexai=True,
                    project=self.config.GCP_PROJECT_ID,
                    location=self.config.GCP_REGION
                )
                self.model_name = 'gemini-2.0-flash-001'
                self.use_google_genai_client = True
                return
            
            # Priority 2: Use API key without Vertex AI (standard API)
            if self.config.GOOGLE_API_KEY:
                self.client = genai.Client(api_key=self.config.GOOGLE_API_KEY)
                self.model_name = 'gemini-2.0-flash-001'
                self.use_google_genai_client = True
                return
            
            # Fallback: Try using environment variable GOOGLE_API_KEY
            api_key = os.getenv('GOOGLE_API_KEY')
            if api_key:
                self.client = genai.Client(api_key=api_key)
                self.model_name = 'gemini-2.0-flash-001'
                self.use_google_genai_client = True
                return
            
            # Final fallback to google-generativeai SDK
            import google.generativeai as genai_old
            genai_old.configure()
            try:
                self.model = genai_old.GenerativeModel(
                    model_name='gemini-2.0-flash-exp',
                    generation_config={
                        'temperature': self.config.DEFAULT_TEMPERATURE,
                    }
                )
            except Exception:
                self.model = genai_old.GenerativeModel(
                    model_name='gemini-1.5-flash',
                    generation_config={
                        'temperature': self.config.DEFAULT_TEMPERATURE,
                    }
                )
            self.use_google_genai_client = False
            
        except ImportError:
            raise Exception("google.genai package not found. Install it with: pip install google-genai")
        except Exception as e:
            raise Exception(f"Failed to initialize Gemini: {str(e)}")
    
    @observe()
    def generate_data(
        self,
        tables: Dict[str, Table],
        rows_per_table: int = 1000,
        instructions: Optional[str] = None,
        temperature: float = 0.7
    ) -> Dict[str, List[Dict]]:
        """
        Generate synthetic data for all tables.
        
        Args:
            tables: Dictionary of table name to Table objects
            rows_per_table: Number of rows to generate per table
            instructions: Additional instructions for data generation
            temperature: Temperature for generation
            
        Returns:
            Dictionary mapping table names to lists of row dictionaries
        """
        langfuse_context.update_current_trace(
            name="generate_synthetic_data",
            metadata={
                "num_tables": len(tables),
                "rows_per_table": rows_per_table,
                "temperature": temperature
            }
        )
        
        # Determine generation order based on foreign key dependencies
        generation_order = self._get_generation_order(tables)
        
        generated_data = {}
        
        # Generate data for each table in dependency order
        for table_name in generation_order:
            table = tables[table_name]
            
            # Get referenced data for foreign keys
            referenced_data = {}
            for col in table.columns:
                if col.is_foreign_key and col.references_table:
                    ref_table = col.references_table
                    if ref_table in generated_data:
                        referenced_data[col.name] = {
                            'table': ref_table,
                            'column': col.references_column,
                            'values': [row[col.references_column] for row in generated_data[ref_table]]
                        }
            
            # Generate data for this table
            table_data = self._generate_table_data(
                table=table,
                rows=rows_per_table,
                instructions=instructions,
                referenced_data=referenced_data,
                temperature=temperature
            )
            
            generated_data[table_name] = table_data
        
        return generated_data
    
    def _get_generation_order(self, tables: Dict[str, Table]) -> List[str]:
        """Determine the order to generate tables based on foreign key dependencies."""
        # Build dependency graph
        dependencies = {}
        for table_name in tables:
            dependencies[table_name] = set()
            for col in tables[table_name].columns:
                if col.is_foreign_key and col.references_table:
                    if col.references_table in tables:
                        dependencies[table_name].add(col.references_table)
        
        # Topological sort
        order = []
        visited = set()
        temp_visited = set()
        
        def visit(table_name):
            if table_name in temp_visited:
                return  # Circular dependency, but continue anyway
            if table_name in visited:
                return
            
            temp_visited.add(table_name)
            for dep in dependencies[table_name]:
                visit(dep)
            temp_visited.remove(table_name)
            visited.add(table_name)
            order.append(table_name)
        
        for table_name in tables:
            if table_name not in visited:
                visit(table_name)
        
        return order
    
    @observe()
    def _generate_table_data(
        self,
        table: Table,
        rows: int,
        instructions: Optional[str],
        referenced_data: Dict,
        temperature: float
    ) -> List[Dict]:
        """Generate data for a single table."""
        langfuse_context.update_current_observation(
            name=f"generate_table_{table.name}",
            metadata={"table": table.name, "rows": rows}
        )
        
        # Build prompt for data generation
        prompt = self._build_generation_prompt(
            table=table,
            rows=rows,
            instructions=instructions,
            referenced_data=referenced_data
        )
        
        # Generate data using google.genai.Client or fallback
        if hasattr(self, 'use_google_genai_client') and self.use_google_genai_client:
            # Use google.genai.Client (matching your working code pattern)
            try:
                from google.genai import types
                
                # Try with config first (for temperature and JSON response)
                try:
                    config = types.GenerateContentConfig(
                        temperature=temperature,
                        response_mime_type='application/json'
                    )
                    response = self.client.models.generate_content(
                        model=self.model_name,
                        contents=prompt,
                        config=config
                    )
                except Exception:
                    # Fallback: call without config (like your working example)
                    response = self.client.models.generate_content(
                        model=self.model_name,
                        contents=prompt
                    )
                
                # Collect response (matching your working code: response.text)
                if hasattr(response, 'text'):
                    full_response = response.text
                else:
                    # Try alternative response formats
                    full_response = str(response)
            except Exception as e:
                raise Exception(f"Error generating content with google.genai.Client: {str(e)}")
        else:
            # Fallback to google-generativeai SDK
            response = self.model.generate_content(
                prompt,
                generation_config={
                    'temperature': temperature,
                    'response_mime_type': 'application/json'
                },
                stream=True
            )
            
            # Collect streaming response
            full_response = ""
            for chunk in response:
                if hasattr(chunk, 'text') and chunk.text:
                    full_response += chunk.text
                elif hasattr(chunk, 'candidates') and chunk.candidates:
                    for candidate in chunk.candidates:
                        if hasattr(candidate, 'content') and hasattr(candidate.content, 'parts'):
                            for part in candidate.content.parts:
                                if hasattr(part, 'text'):
                                    full_response += part.text
        
        # Parse JSON response
        try:
            data = json.loads(full_response)
            if isinstance(data, dict) and table.name in data:
                return data[table.name]
            elif isinstance(data, list):
                return data
            else:
                # Try to extract data from response
                return self._extract_data_from_response(full_response, table)
        except json.JSONDecodeError:
            # Fallback: try to extract data from text
            return self._extract_data_from_response(full_response, table)
    
    def _build_generation_prompt(
        self,
        table: Table,
        rows: int,
        instructions: Optional[str],
        referenced_data: Dict
    ) -> str:
        """Build the prompt for data generation."""
        prompt_parts = [
            "You are a synthetic data generation expert. Generate realistic, consistent data for the following database table.",
            "",
            f"Table Name: {table.name}",
            "",
            "Columns:"
        ]
        
        for col in table.columns:
            col_desc = f"  - {col.name}: {col.data_type}"
            if not col.nullable:
                col_desc += " (NOT NULL)"
            if col.is_primary_key:
                col_desc += " (PRIMARY KEY)"
            if col.is_foreign_key:
                col_desc += f" (FOREIGN KEY -> {col.references_table}.{col.references_column})"
            if col.unique:
                col_desc += " (UNIQUE)"
            if col.default_value:
                col_desc += f" (DEFAULT: {col.default_value})"
            prompt_parts.append(col_desc)
        
        if referenced_data:
            prompt_parts.append("")
            prompt_parts.append("Foreign Key Reference Values:")
            for fk_col, ref_info in referenced_data.items():
                values = ref_info['values'][:10]  # Show first 10 values
                prompt_parts.append(f"  - {fk_col}: Must be one of {values} (and {len(ref_info['values']) - 10} more)")
        
        prompt_parts.append("")
        prompt_parts.append(f"Generate exactly {rows} rows of realistic data.")
        prompt_parts.append("Ensure data consistency, appropriate data types, and respect all constraints.")
        
        if instructions:
            prompt_parts.append("")
            prompt_parts.append("Additional Instructions:")
            prompt_parts.append(instructions)
        
        prompt_parts.append("")
        prompt_parts.append("Return the data as a JSON object with the following structure:")
        prompt_parts.append(f'{{"{table.name}": [{{"column1": "value1", "column2": "value2", ...}}, ...]}}')
        prompt_parts.append("")
        prompt_parts.append("Ensure all values match their data types and constraints.")
        
        return "\n".join(prompt_parts)
    
    def _extract_data_from_response(self, response: str, table: Table) -> List[Dict]:
        """Extract data from LLM response, handling various formats."""
        # Try to find JSON in the response
        json_match = re.search(r'\{.*\}', response, re.DOTALL)
        if json_match:
            try:
                data = json.loads(json_match.group(0))
                if isinstance(data, dict) and table.name in data:
                    return data[table.name]
                elif isinstance(data, list):
                    return data
            except:
                pass
        
        # Fallback: return empty list
        return []
    
    @observe()
    def modify_data(
        self,
        table_name: str,
        current_data: List[Dict],
        modification_prompt: str,
        temperature: float = 0.7
    ) -> List[Dict]:
        """
        Modify existing data based on user prompt.
        
        Args:
            table_name: Name of the table
            current_data: Current data rows
            modification_prompt: User's modification instructions
            temperature: Temperature for generation
            
        Returns:
            Modified data rows
        """
        langfuse_context.update_current_trace(
            name="modify_data",
            metadata={
                "table": table_name,
                "current_rows": len(current_data),
                "modification_prompt": modification_prompt
            }
        )
        
        # Build modification prompt
        prompt = self._build_modification_prompt(
            table_name=table_name,
            current_data=current_data[:100],  # Include sample of current data
            modification_prompt=modification_prompt
        )
        
        # Generate modified data using google.genai.Client or fallback
        if hasattr(self, 'use_google_genai_client') and self.use_google_genai_client:
            # Use google.genai.Client (matching your working code pattern)
            try:
                from google.genai import types
                
                # Try with config first (for temperature and JSON response)
                try:
                    config = types.GenerateContentConfig(
                        temperature=temperature,
                        response_mime_type='application/json'
                    )
                    response = self.client.models.generate_content(
                        model=self.model_name,
                        contents=prompt,
                        config=config
                    )
                except Exception:
                    # Fallback: call without config (like your working example)
                    response = self.client.models.generate_content(
                        model=self.model_name,
                        contents=prompt
                    )
                
                # Collect response (matching your working code: response.text)
                if hasattr(response, 'text'):
                    full_response = response.text
                else:
                    # Try alternative response formats
                    full_response = str(response)
            except Exception as e:
                raise Exception(f"Error generating content with google.genai.Client: {str(e)}")
        else:
            # Fallback to google-generativeai SDK
            response = self.model.generate_content(
                prompt,
                generation_config={
                    'temperature': temperature,
                    'response_mime_type': 'application/json'
                },
                stream=True
            )
            
            # Collect streaming response
            full_response = ""
            for chunk in response:
                if hasattr(chunk, 'text') and chunk.text:
                    full_response += chunk.text
                elif hasattr(chunk, 'candidates') and chunk.candidates:
                    for candidate in chunk.candidates:
                        if hasattr(candidate, 'content') and hasattr(candidate.content, 'parts'):
                            for part in candidate.content.parts:
                                if hasattr(part, 'text'):
                                    full_response += part.text
        
        # Parse JSON response
        try:
            data = json.loads(full_response)
            if isinstance(data, dict) and table_name in data:
                return data[table_name]
            elif isinstance(data, list):
                return data
            else:
                # Create a dummy table object for extraction
                from ddl_parser import Table
                dummy_table = Table(name=table_name)
                return self._extract_data_from_response(full_response, dummy_table)
        except json.JSONDecodeError:
            # Create a dummy table object for extraction
            from ddl_parser import Table
            dummy_table = Table(name=table_name)
            return self._extract_data_from_response(full_response, dummy_table)
    
    def _build_modification_prompt(
        self,
        table_name: str,
        current_data: List[Dict],
        modification_prompt: str
    ) -> str:
        """Build prompt for data modification."""
        prompt_parts = [
            "You are modifying existing database data based on user instructions.",
            "",
            f"Table Name: {table_name}",
            "",
            "Current Data Sample (showing first few rows):",
            json.dumps(current_data, indent=2),
            "",
            "User Modification Instructions:",
            modification_prompt,
            "",
            "Apply these modifications to ALL rows in the dataset, not just the sample shown.",
            "Return the complete modified dataset as a JSON array of objects.",
            f'Format: [{{"column1": "value1", ...}}, ...]'
        ]
        
        return "\n".join(prompt_parts)


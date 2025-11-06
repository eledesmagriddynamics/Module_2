"""Database connection manager for PostgreSQL."""
import psycopg2
import pandas as pd
from typing import List, Dict, Optional
from config import Config


class DatabaseManager:
    """Manages database connections and query execution."""
    
    def __init__(self):
        self.config = Config()
        self.connection = None
    
    def connect(self):
        """Establish database connection."""
        try:
            self.connection = psycopg2.connect(
                host=self.config.POSTGRES_HOST,
                port=self.config.POSTGRES_PORT,
                database=self.config.POSTGRES_DB,
                user=self.config.POSTGRES_USER,
                password=self.config.POSTGRES_PASSWORD
            )
            return True
        except Exception as e:
            raise Exception(f"Failed to connect to database: {str(e)}")
    
    def disconnect(self):
        """Close database connection."""
        if self.connection:
            self.connection.close()
            self.connection = None
    
    def execute_query(self, query: str) -> pd.DataFrame:
        """
        Execute SQL query and return results as DataFrame.
        
        Args:
            query: SQL query string
            
        Returns:
            DataFrame with query results
        """
        if not self.connection:
            self.connect()
        
        try:
            df = pd.read_sql_query(query, self.connection)
            return df
        except Exception as e:
            raise Exception(f"Query execution failed: {str(e)}")
    
    def get_table_names(self) -> List[str]:
        """Get list of all table names in the database."""
        if not self.connection:
            self.connect()
        
        query = """
        SELECT table_name 
        FROM information_schema.tables 
        WHERE table_schema = 'public' 
        AND table_type = 'BASE TABLE'
        ORDER BY table_name;
        """
        
        try:
            df = pd.read_sql_query(query, self.connection)
            return df['table_name'].tolist()
        except Exception as e:
            raise Exception(f"Failed to get table names: {str(e)}")
    
    def get_table_schema(self, table_name: str) -> pd.DataFrame:
        """Get schema information for a specific table."""
        if not self.connection:
            self.connect()
        
        query = """
        SELECT 
            column_name,
            data_type,
            is_nullable,
            column_default
        FROM information_schema.columns
        WHERE table_schema = 'public' 
        AND table_name = %s
        ORDER BY ordinal_position;
        """
        
        try:
            df = pd.read_sql_query(query, self.connection, params=(table_name,))
            return df
        except Exception as e:
            raise Exception(f"Failed to get table schema: {str(e)}")
    
    def get_all_schemas(self) -> Dict[str, pd.DataFrame]:
        """Get schema information for all tables."""
        tables = self.get_table_names()
        schemas = {}
        
        for table in tables:
            schemas[table] = self.get_table_schema(table)
        
        return schemas
    
    def load_data_to_database(self, data: Dict[str, List[Dict]], table_schemas: Dict[str, any] = None):
        """
        Load generated data into PostgreSQL database.
        
        Args:
            data: Dictionary mapping table names to lists of row dictionaries
            table_schemas: Optional dictionary of table schemas from DDLParser
        """
        if not self.connection:
            self.connect()
        
        cursor = self.connection.cursor()
        
        try:
            for table_name, rows in data.items():
                if not rows:
                    continue
                
                # Validate data format
                if not isinstance(rows, list):
                    raise ValueError(f"Data for table {table_name} must be a list of dictionaries, got {type(rows)}")
                
                # Create table if it doesn't exist
                try:
                    df = pd.DataFrame(rows)
                except Exception as e:
                    raise ValueError(f"Failed to create DataFrame for table {table_name}: {str(e)}")
                
                if df.empty:
                    continue
                
                self._create_table_from_dataframe(cursor, table_name, df, table_schemas.get(table_name) if table_schemas else None)
                
                # Clear existing data (optional - you might want to append instead)
                # Check if table exists before truncating
                cursor.execute("""
                    SELECT EXISTS (
                        SELECT FROM information_schema.tables 
                        WHERE table_schema = 'public' 
                        AND table_name = %s
                    );
                """, (table_name,))
                if cursor.fetchone()[0]:
                    cursor.execute(f'TRUNCATE TABLE "{table_name}" CASCADE;')
                
                # Insert data
                if not df.empty:
                    # Replace NaN with None for NULL values
                    df = df.replace({pd.NA: None, pd.NaT: None})
                    df = df.where(pd.notna(df), None)
                    
                    # Convert DataFrame to list of tuples, handling data types properly
                    values = []
                    for _, row in df.iterrows():
                        row_values = []
                        for val in row:
                            # Convert pandas types to Python native types
                            if pd.isna(val) or val is None:
                                row_values.append(None)
                            elif isinstance(val, pd.Timestamp):
                                row_values.append(val.to_pydatetime())
                            elif isinstance(val, (int, float, str, bool)):
                                row_values.append(val)
                            elif hasattr(val, 'item'):  # numpy scalar types
                                row_values.append(val.item())
                            else:
                                # Convert to string as fallback
                                row_values.append(str(val) if val is not None else None)
                        values.append(tuple(row_values))
                    
                    columns = ', '.join([f'"{col}"' for col in df.columns])
                    placeholders = ', '.join(['%s'] * len(df.columns))
                    
                    insert_query = f'INSERT INTO "{table_name}" ({columns}) VALUES ({placeholders})'
                    cursor.executemany(insert_query, values)
            
            self.connection.commit()
            cursor.close()
        except Exception as e:
            self.connection.rollback()
            cursor.close()
            # Provide more detailed error message
            error_msg = f"Failed to load data to database: {str(e)}"
            if "table" in str(e).lower() and "does not exist" in str(e).lower():
                error_msg += "\nHint: Table creation may have failed. Check table names and column types."
            elif "syntax" in str(e).lower():
                error_msg += "\nHint: SQL syntax error. Check column names for special characters."
            raise Exception(error_msg)
    
    def _create_table_from_dataframe(self, cursor, table_name: str, df: pd.DataFrame, table_schema=None):
        """Create table from DataFrame if it doesn't exist."""
        # Check if table exists (use quoted identifier for case-sensitive names)
        cursor.execute("""
            SELECT EXISTS (
                SELECT FROM information_schema.tables 
                WHERE table_schema = 'public' 
                AND table_name = %s
            );
        """, (table_name,))
        
        table_exists = cursor.fetchone()[0]
        
        if not table_exists:
            # Create table based on DataFrame
            columns = []
            for col in df.columns:
                dtype = df[col].dtype
                
                # Handle object dtype (strings) - check if it's actually numeric or date
                if pd.api.types.is_object_dtype(dtype):
                    # Check sample values to determine type
                    sample = df[col].dropna().head(10)
                    if len(sample) > 0:
                        # Try to infer type from sample
                        try:
                            pd.to_datetime(sample)
                            sql_type = 'TIMESTAMP'
                        except:
                            # Check if it's numeric
                            try:
                                pd.to_numeric(sample)
                                sql_type = 'DECIMAL(10, 2)'
                            except:
                                sql_type = 'TEXT'
                    else:
                        sql_type = 'TEXT'
                elif pd.api.types.is_integer_dtype(dtype):
                    sql_type = 'INTEGER'
                elif pd.api.types.is_float_dtype(dtype):
                    sql_type = 'DECIMAL(10, 2)'  # Specify precision for DECIMAL
                elif pd.api.types.is_datetime64_any_dtype(dtype):
                    sql_type = 'TIMESTAMP'
                elif pd.api.types.is_bool_dtype(dtype):
                    sql_type = 'BOOLEAN'
                else:
                    sql_type = 'TEXT'
                
                columns.append(f'"{col}" {sql_type}')
            
            if columns:
                create_query = f'CREATE TABLE IF NOT EXISTS "{table_name}" ({", ".join(columns)});'
                cursor.execute(create_query)
            else:
                raise ValueError(f"Cannot create table {table_name}: no columns found")
    
    def test_connection(self) -> bool:
        """Test database connection."""
        try:
            if not self.connection:
                self.connect()
            cursor = self.connection.cursor()
            cursor.execute("SELECT 1")
            cursor.close()
            return True
        except Exception as e:
            return False


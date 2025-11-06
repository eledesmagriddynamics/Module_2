"""DDL Schema Parser to extract table structures, columns, and constraints."""
import re
import sqlparse
from typing import List, Dict, Optional, Set
from dataclasses import dataclass, field
from enum import Enum


class DataType(Enum):
    """Common SQL data types."""
    INTEGER = "INTEGER"
    BIGINT = "BIGINT"
    SMALLINT = "SMALLINT"
    DECIMAL = "DECIMAL"
    NUMERIC = "NUMERIC"
    REAL = "REAL"
    DOUBLE = "DOUBLE"
    FLOAT = "FLOAT"
    VARCHAR = "VARCHAR"
    CHAR = "CHAR"
    TEXT = "TEXT"
    DATE = "DATE"
    TIME = "TIME"
    TIMESTAMP = "TIMESTAMP"
    BOOLEAN = "BOOLEAN"
    UUID = "UUID"
    JSON = "JSON"
    JSONB = "JSONB"


@dataclass
class Column:
    """Represents a database column."""
    name: str
    data_type: str
    nullable: bool = True
    default_value: Optional[str] = None
    is_primary_key: bool = False
    is_foreign_key: bool = False
    references_table: Optional[str] = None
    references_column: Optional[str] = None
    unique: bool = False
    check_constraint: Optional[str] = None


@dataclass
class Table:
    """Represents a database table."""
    name: str
    columns: List[Column] = field(default_factory=list)
    primary_keys: List[str] = field(default_factory=list)
    foreign_keys: Dict[str, Dict[str, str]] = field(default_factory=dict)  # {column: {table: ref_table, column: ref_column}}


class DDLParser:
    """Parser for SQL DDL statements."""
    
    def __init__(self):
        self.tables: Dict[str, Table] = {}
    
    def parse(self, ddl_content: str) -> Dict[str, Table]:
        """
        Parse DDL content and extract table structures.
        
        Args:
            ddl_content: SQL DDL string
            
        Returns:
            Dictionary mapping table names to Table objects
        """
        # Reset tables
        self.tables = {}
        
        # Remove comments first
        ddl_content = self._remove_comments(ddl_content)
        
        # Find all CREATE TABLE statements - handle nested parentheses properly
        create_table_pattern = r'CREATE\s+TABLE\s+([^\s(]+)\s*\('
        
        pos = 0
        while True:
            match = re.search(create_table_pattern, ddl_content[pos:], re.IGNORECASE)
            if not match:
                break
            
            # Find the matching closing parenthesis
            table_name = match.group(1).strip().strip('`"[]')
            start_pos = pos + match.end()  # Position after the opening (
            
            # Find matching closing parenthesis
            paren_depth = 1
            end_pos = start_pos
            while end_pos < len(ddl_content) and paren_depth > 0:
                if ddl_content[end_pos] == '(':
                    paren_depth += 1
                elif ddl_content[end_pos] == ')':
                    paren_depth -= 1
                end_pos += 1
            
            if paren_depth == 0:
                # Extract table body
                table_body = ddl_content[start_pos:end_pos-1].strip()
                
                if table_name:
                    table = Table(name=table_name)
                    self._extract_columns_and_constraints_from_body(table_body, table)
                    self.tables[table_name] = table
            
            # Move position forward
            pos = end_pos
        
        return self.tables
    
    def _remove_comments(self, ddl_content: str) -> str:
        """Remove comments from DDL content."""
        # Remove single-line comments
        ddl_content = re.sub(r'--.*?$', '', ddl_content, flags=re.MULTILINE)
        # Remove multi-line comments
        ddl_content = re.sub(r'/\*.*?\*/', '', ddl_content, flags=re.DOTALL)
        return ddl_content
    
    def _extract_columns_and_constraints_from_body(self, table_body: str, table: Table):
        """Extract columns and constraints from table body."""
        # Split by commas, respecting parentheses
        definitions = self._split_definitions(table_body)
        
        for definition in definitions:
            definition = definition.strip()
            if not definition:
                continue
            
            # Check if it's a constraint
            if self._is_constraint(definition):
                self._parse_constraint(definition, table)
            else:
                # It's a column definition
                column = self._parse_column(definition)
                if column:
                    table.columns.append(column)
                    if column.is_primary_key:
                        table.primary_keys.append(column.name)
    
    
    def _split_definitions(self, content: str) -> List[str]:
        """Split column/constraint definitions by comma, respecting parentheses."""
        definitions = []
        current = []
        paren_depth = 0
        
        for char in content:
            if char == '(':
                paren_depth += 1
                current.append(char)
            elif char == ')':
                paren_depth -= 1
                current.append(char)
            elif char == ',' and paren_depth == 0:
                definitions.append(''.join(current).strip())
                current = []
            else:
                current.append(char)
        
        if current:
            definitions.append(''.join(current).strip())
        
        return definitions
    
    def _is_constraint(self, definition: str) -> bool:
        """Check if a definition is a constraint (standalone constraint, not inline column constraint)."""
        definition_upper = definition.upper().strip()
        
        # Standalone constraints start with CONSTRAINT, PRIMARY KEY, FOREIGN KEY, UNIQUE, or CHECK
        # But not if it's part of a column definition (which starts with a column name)
        # Column definitions: "column_name TYPE ..."
        # Constraint definitions: "PRIMARY KEY (...)" or "FOREIGN KEY (...) REFERENCES ..." or "CONSTRAINT name ..."
        
        # If it starts with CONSTRAINT, PRIMARY KEY, FOREIGN KEY, UNIQUE, or CHECK (as first words), it's a constraint
        constraint_patterns = [
            r'^\s*CONSTRAINT\s+',
            r'^\s*PRIMARY\s+KEY\s*\(',
            r'^\s*FOREIGN\s+KEY\s*\(',
            r'^\s*UNIQUE\s*\(',
            r'^\s*CHECK\s*\(',
        ]
        
        for pattern in constraint_patterns:
            if re.match(pattern, definition_upper):
                return True
        
        return False
    
    def _parse_column(self, definition: str) -> Optional[Column]:
        """Parse a column definition."""
        definition = definition.strip()
        if not definition:
            return None
        
        # Extract column name (first word, before any parentheses or keywords)
        name_match = re.match(r'^([^\s(]+)', definition)
        if not name_match:
            return None
        
        column_name = name_match.group(1).strip('`"[]')
        
        # Find data type with regex
        data_type = None
        nullable = True
        default_value = None
        is_primary_key = False
        unique = False
        
        definition_upper = definition.upper()
        
        # Check for PRIMARY KEY
        if re.search(r'\bPRIMARY\s+KEY\b', definition_upper):
            is_primary_key = True
        
        # Check for UNIQUE
        if re.search(r'\bUNIQUE\b', definition_upper) and 'UNIQUE NOT NULL' not in definition_upper:
            unique = True
        
        # Check for NOT NULL
        if re.search(r'\bNOT\s+NULL\b', definition_upper):
            nullable = False
        
        # Extract data type
        type_patterns = [
            (r'\bVARCHAR\s*\((\d+)\)', lambda m: f'VARCHAR({m.group(1)})'),  # VARCHAR(n)
            (r'\bCHAR\s*\((\d+)\)', lambda m: f'CHAR({m.group(1)})'),  # CHAR(n)
            (r'\bDECIMAL\s*\((\d+)\s*,\s*(\d+)\)', lambda m: f'DECIMAL({m.group(1)},{m.group(2)})'),  # DECIMAL(10,2)
            (r'\bNUMERIC\s*\((\d+)\s*,\s*(\d+)\)', lambda m: f'DECIMAL({m.group(1)},{m.group(2)})'),  # NUMERIC(10,2)
            (r'\b(INT|INTEGER|BIGINT|SMALLINT|SERIAL|BIGSERIAL)\b', lambda m: 'INTEGER'),
            (r'\bTEXT\b', lambda m: 'TEXT'),
            (r'\bDATE\b', lambda m: 'DATE'),
            (r'\bTIMESTAMP\b', lambda m: 'TIMESTAMP'),
            (r'\bDATETIME\b', lambda m: 'TIMESTAMP'),
            (r'\bBOOLEAN\b', lambda m: 'BOOLEAN'),
            (r'\bBOOL\b', lambda m: 'BOOLEAN'),
        ]
        
        for pattern, dtype_func in type_patterns:
            match = re.search(pattern, definition_upper)
            if match:
                data_type = dtype_func(match)
                break
        
        # Extract DEFAULT value
        default_match = re.search(r'\bDEFAULT\s+([^\s,)]+)', definition, re.IGNORECASE)
        if default_match:
            default_value = default_match.group(1).strip("'\"")
        
        # Handle inline REFERENCES (foreign key in column definition)
        ref_match = re.search(r'\bREFERENCES\s+(\w+)\s*\((\w+)\)', definition, re.IGNORECASE)
        if ref_match:
            is_foreign_key = True
            references_table = ref_match.group(1).strip('`"[]')
            references_column = ref_match.group(2).strip('`"[]')
        else:
            is_foreign_key = False
            references_table = None
            references_column = None
        
        if not data_type:
            # Default to VARCHAR if not specified
            data_type = 'VARCHAR(255)'
        
        return Column(
            name=column_name,
            data_type=data_type,
            nullable=nullable,
            default_value=default_value,
            is_primary_key=is_primary_key,
            is_foreign_key=is_foreign_key,
            references_table=references_table,
            references_column=references_column,
            unique=unique
        )
    
    def _parse_constraint(self, definition: str, table: Table):
        """Parse a constraint definition."""
        definition_upper = definition.upper()
        
        # Primary Key constraint
        if 'PRIMARY KEY' in definition_upper:
            match = re.search(r'PRIMARY\s+KEY\s*\(([^)]+)\)', definition_upper)
            if match:
                keys = [k.strip().strip('`"[]') for k in match.group(1).split(',')]
                table.primary_keys.extend(keys)
                # Update column flags
                for col in table.columns:
                    if col.name in keys:
                        col.is_primary_key = True
        
        # Foreign Key constraint
        elif 'FOREIGN KEY' in definition_upper:
            match = re.search(r'FOREIGN\s+KEY\s*\(([^)]+)\)\s+REFERENCES\s+([^\s(]+)\s*\(([^)]+)\)', definition_upper, re.IGNORECASE)
            if match:
                fk_column = match.group(1).strip().strip('`"[]')
                ref_table = match.group(2).strip().strip('`"[]')
                ref_column = match.group(3).strip().strip('`"[]')
                
                table.foreign_keys[fk_column] = {
                    'table': ref_table,
                    'column': ref_column
                }
                
                # Update column flag
                for col in table.columns:
                    if col.name == fk_column:
                        col.is_foreign_key = True
                        col.references_table = ref_table
                        col.references_column = ref_column


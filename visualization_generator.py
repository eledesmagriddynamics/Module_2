"""Data visualization generator using Seaborn."""
import pandas as pd
import seaborn as sns
import matplotlib.pyplot as plt
from typing import Optional, Dict
import io
import base64


class VisualizationGenerator:
    """Generates data visualizations using Seaborn."""
    
    def __init__(self):
        # Set Seaborn style
        sns.set_style("whitegrid")
        sns.set_palette("husl")
    
    def generate_visualization(self, df: pd.DataFrame, chart_type: str = "auto", 
                              x_column: Optional[str] = None, y_column: Optional[str] = None,
                              group_by: Optional[str] = None) -> Optional[bytes]:
        """
        Generate visualization from DataFrame.
        
        Args:
            df: DataFrame to visualize
            chart_type: Type of chart ('bar', 'line', 'scatter', 'hist', 'box', 'auto')
            x_column: Column name for x-axis
            y_column: Column name for y-axis
            group_by: Column name for grouping
            
        Returns:
            Image bytes or None if visualization cannot be generated
        """
        if df.empty:
            return None
        
        # Auto-detect chart type if not specified
        if chart_type == "auto":
            chart_type = self._detect_chart_type(df, x_column, y_column)
        
        try:
            fig, ax = plt.subplots(figsize=(10, 6))
            
            if chart_type == "bar":
                self._create_bar_chart(df, ax, x_column, y_column, group_by)
            elif chart_type == "line":
                self._create_line_chart(df, ax, x_column, y_column, group_by)
            elif chart_type == "scatter":
                self._create_scatter_chart(df, ax, x_column, y_column, group_by)
            elif chart_type == "hist":
                self._create_histogram(df, ax, x_column)
            elif chart_type == "box":
                self._create_box_plot(df, ax, x_column, y_column)
            elif chart_type == "heatmap":
                self._create_heatmap(df, ax)
            else:
                # Default: bar chart
                self._create_bar_chart(df, ax, x_column, y_column, group_by)
            
            plt.tight_layout()
            
            # Convert to bytes
            buf = io.BytesIO()
            plt.savefig(buf, format='png', dpi=100, bbox_inches='tight')
            buf.seek(0)
            image_bytes = buf.read()
            plt.close(fig)
            
            return image_bytes
        except Exception as e:
            print(f"Visualization error: {str(e)}")
            return None
    
    def _detect_chart_type(self, df: pd.DataFrame, x_column: Optional[str], 
                          y_column: Optional[str]) -> str:
        """Auto-detect appropriate chart type based on data."""
        numeric_cols = df.select_dtypes(include=['number']).columns.tolist()
        categorical_cols = df.select_dtypes(include=['object', 'category']).columns.tolist()
        
        if x_column and y_column:
            if df[x_column].dtype in ['object', 'category'] and df[y_column].dtype in ['int64', 'float64']:
                return "bar"
            elif df[x_column].dtype in ['int64', 'float64'] and df[y_column].dtype in ['int64', 'float64']:
                return "scatter"
            else:
                return "line"
        elif len(numeric_cols) > 0:
            return "hist"
        elif len(categorical_cols) > 0:
            return "bar"
        else:
            return "bar"
    
    def _create_bar_chart(self, df: pd.DataFrame, ax, x_column: Optional[str], 
                         y_column: Optional[str], group_by: Optional[str]):
        """Create bar chart."""
        if x_column and y_column:
            if group_by:
                df.groupby([x_column, group_by])[y_column].sum().unstack().plot(kind='bar', ax=ax)
            else:
                sns.barplot(data=df, x=x_column, y=y_column, ax=ax)
        elif x_column:
            df[x_column].value_counts().head(10).plot(kind='bar', ax=ax)
        else:
            # Use first categorical and first numeric column
            cat_col = df.select_dtypes(include=['object', 'category']).columns[0]
            num_col = df.select_dtypes(include=['number']).columns[0]
            sns.barplot(data=df, x=cat_col, y=num_col, ax=ax)
    
    def _create_line_chart(self, df: pd.DataFrame, ax, x_column: Optional[str], 
                           y_column: Optional[str], group_by: Optional[str]):
        """Create line chart."""
        if x_column and y_column:
            if group_by:
                for group in df[group_by].unique():
                    group_df = df[df[group_by] == group]
                    ax.plot(group_df[x_column], group_df[y_column], label=group, marker='o')
                ax.legend()
            else:
                sns.lineplot(data=df, x=x_column, y=y_column, ax=ax, marker='o')
        else:
            # Use first two numeric columns
            num_cols = df.select_dtypes(include=['number']).columns[:2]
            if len(num_cols) >= 2:
                sns.lineplot(data=df, x=num_cols[0], y=num_cols[1], ax=ax, marker='o')
    
    def _create_scatter_chart(self, df: pd.DataFrame, ax, x_column: Optional[str], 
                              y_column: Optional[str], group_by: Optional[str]):
        """Create scatter chart."""
        if x_column and y_column:
            if group_by:
                sns.scatterplot(data=df, x=x_column, y=y_column, hue=group_by, ax=ax)
            else:
                sns.scatterplot(data=df, x=x_column, y=y_column, ax=ax)
        else:
            # Use first two numeric columns
            num_cols = df.select_dtypes(include=['number']).columns[:2]
            if len(num_cols) >= 2:
                sns.scatterplot(data=df, x=num_cols[0], y=num_cols[1], ax=ax)
    
    def _create_histogram(self, df: pd.DataFrame, ax, x_column: Optional[str]):
        """Create histogram."""
        if x_column:
            sns.histplot(data=df, x=x_column, ax=ax, kde=True)
        else:
            # Use first numeric column
            num_col = df.select_dtypes(include=['number']).columns[0]
            sns.histplot(data=df, x=num_col, ax=ax, kde=True)
    
    def _create_box_plot(self, df: pd.DataFrame, ax, x_column: Optional[str], 
                        y_column: Optional[str]):
        """Create box plot."""
        if x_column and y_column:
            sns.boxplot(data=df, x=x_column, y=y_column, ax=ax)
        elif y_column:
            sns.boxplot(data=df, y=y_column, ax=ax)
        else:
            # Use first numeric column
            num_col = df.select_dtypes(include=['number']).columns[0]
            sns.boxplot(data=df, y=num_col, ax=ax)
    
    def _create_heatmap(self, df: pd.DataFrame, ax):
        """Create heatmap."""
        # Select numeric columns only
        numeric_df = df.select_dtypes(include=['number'])
        if numeric_df.empty:
            return
        
        # Compute correlation matrix
        corr = numeric_df.corr()
        sns.heatmap(corr, annot=True, fmt='.2f', cmap='coolwarm', center=0, ax=ax)


# Synthetic Data Generator

A conversational AI application for generating synthetic data from SQL schemas and querying data using natural language.

## Features

### Phase 1: Synthetic Data Generation ✅
- Parse SQL DDL schemas (CREATE TABLE statements)
- Generate realistic synthetic data respecting all constraints
- Support for foreign keys, primary keys, unique constraints, and data types
- Modify generated data through natural language prompts
- Export data as CSV files or ZIP archives
- Store generated data for later use

### Phase 2 & 3: Talk to your Data (Coming Soon)
- Natural language querying of SQL data
- Results presentation in text, tables, and plots

## Tech Stack

- **LLM**: Gemini 2.0 Flash (via Google GenAI SDK with Vertex AI)
- **UI**: Streamlit
- **Database**: PostgreSQL
- **Observability**: Langfuse
- **Containerization**: Docker

## Prerequisites

1. **Google Cloud Platform (GCP) Account**
   - A GCP project with Vertex AI API enabled
   - Service account key with Vertex AI permissions
   - Application Default Credentials configured

2. **Langfuse Account** (Optional but recommended)
   - Sign up at https://langfuse.com
   - Get your public and secret keys

3. **Docker and Docker Compose**
   - Docker Desktop or Docker Engine installed

## Setup

### 1. Clone the Repository

```bash
cd /Users/eledesma/Documents/Module_2
```

### 2. Configure Environment Variables

Copy the example environment file and fill in your credentials:

```bash
cp .env.example .env
```

Edit `.env` with your actual values:

```env
# Option 1: Use API Key (Recommended - Simpler Setup)
GOOGLE_API_KEY=your-api-key-here

# Option 2: Use Vertex AI (Alternative)
# GCP_PROJECT_ID=your-project-id
# GCP_REGION=us-central1
# GOOGLE_APPLICATION_CREDENTIALS=path/to/service-account-key.json

# Langfuse Configuration (Optional)
LANGFUSE_PUBLIC_KEY=your-langfuse-public-key
LANGFUSE_SECRET_KEY=your-langfuse-secret-key
LANGFUSE_HOST=https://cloud.langfuse.com

# PostgreSQL Configuration
POSTGRES_DB=synthetic_data_db
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres
```

**Note:** The application will prioritize API key authentication if `GOOGLE_API_KEY` is provided. Otherwise, it will use Vertex AI if `GCP_PROJECT_ID` is set.

### 3. Set Up Authentication

**Option A: API Key (Recommended - Simpler)**
1. Get your API key from [Google AI Studio](https://makersuite.google.com/app/apikey) or [Google Cloud Console](https://console.cloud.google.com/apis/credentials)
2. Add it to your `.env` file:
   ```env
   GOOGLE_API_KEY=your-api-key-here
   ```

**Option B: Vertex AI with Service Account**
1. Create a service account in GCP Console
2. Grant it Vertex AI User role
3. Download the JSON key file
4. Set `GOOGLE_APPLICATION_CREDENTIALS` to the path of this file in `.env`

**Option C: Application Default Credentials**
```bash
gcloud auth application-default login
```

### 4. Start PostgreSQL with Docker

```bash
docker-compose up -d postgres
```

This will start a PostgreSQL container on port 5432.

### 5. Install Python Dependencies

```bash
pip install -r requirements.txt
```

### 6. Run the Application

**Option A: Direct Python**
```bash
streamlit run app.py
```

**Option B: Docker**
```bash
docker build -t synthetic-data-generator .
docker run -p 8501:8501 --env-file .env synthetic-data-generator
```

The application will be available at `http://localhost:8501`

## Usage

### Generating Synthetic Data

1. **Upload DDL Schema**
   - Click "Upload DDL file" or paste your DDL in the text area
   - Supported formats: `.sql`, `.txt`, `.ddl`
   - Example DDL:
     ```sql
     CREATE TABLE users (
         id INTEGER PRIMARY KEY,
         name VARCHAR(100) NOT NULL,
         email VARCHAR(255) UNIQUE,
         created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
     );
     
     CREATE TABLE orders (
         id INTEGER PRIMARY KEY,
         user_id INTEGER REFERENCES users(id),
         total DECIMAL(10, 2) NOT NULL,
         status VARCHAR(50)
     );
     ```

2. **Set Generation Parameters**
   - Rows per table: Number of rows to generate (default: 1000)
   - Temperature: Controls randomness (0.0-1.0, default: 0.7)

3. **Add Instructions (Optional)**
   - Provide additional context for data generation
   - Example: "Generate realistic customer data with diverse demographics"

4. **Generate Data**
   - Click "Generate Data" button
   - Wait for generation to complete (may take a few minutes)

5. **Preview and Modify**
   - Select a table from the dropdown to preview
   - Enter modification instructions and click "Apply Modifications"
   - Example: "Change all email domains to @example.com"

6. **Download Data**
   - Download as ZIP archive or individual CSV files

### Example DDL Schema

```sql
CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY,
    first_name VARCHAR(50) NOT NULL,
    last_name VARCHAR(50) NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    phone VARCHAR(20),
    address VARCHAR(255),
    city VARCHAR(100),
    state VARCHAR(50),
    zip_code VARCHAR(10),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE products (
    product_id INTEGER PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    description TEXT,
    price DECIMAL(10, 2) NOT NULL,
    category VARCHAR(100),
    stock_quantity INTEGER DEFAULT 0
);

CREATE TABLE orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER REFERENCES customers(customer_id),
    order_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    total_amount DECIMAL(10, 2) NOT NULL,
    status VARCHAR(50) DEFAULT 'pending'
);

CREATE TABLE order_items (
    order_item_id INTEGER PRIMARY KEY,
    order_id INTEGER REFERENCES orders(order_id),
    product_id INTEGER REFERENCES products(product_id),
    quantity INTEGER NOT NULL,
    unit_price DECIMAL(10, 2) NOT NULL,
    subtotal DECIMAL(10, 2) NOT NULL
);
```

## Project Structure

```
Module_2/
├── app.py                 # Main Streamlit application
├── config.py              # Configuration management
├── ddl_parser.py          # DDL schema parser
├── data_generator.py      # Synthetic data generation engine
├── data_storage.py        # Data storage and export utilities
├── requirements.txt       # Python dependencies
├── Dockerfile             # Docker configuration
├── docker-compose.yml     # Docker Compose configuration
├── .env.example          # Environment variables template
├── .gitignore            # Git ignore rules
└── README.md             # This file
```

## Configuration

### Environment Variables

- `GCP_PROJECT_ID`: Your GCP project ID
- `GCP_REGION`: GCP region (default: us-central1)
- `GOOGLE_APPLICATION_CREDENTIALS`: Path to service account key file
- `LANGFUSE_PUBLIC_KEY`: Langfuse public key (optional)
- `LANGFUSE_SECRET_KEY`: Langfuse secret key (optional)
- `LANGFUSE_HOST`: Langfuse host URL (default: https://cloud.langfuse.com)
- `POSTGRES_*`: PostgreSQL connection settings

## Troubleshooting

### Gemini API Errors
- Ensure Vertex AI API is enabled in your GCP project
- Verify service account has correct permissions
- Check that `GOOGLE_APPLICATION_CREDENTIALS` points to a valid key file

### DDL Parsing Issues
- Ensure DDL follows standard SQL syntax
- Check that table names and column names are properly quoted if needed
- Verify foreign key references point to existing tables

### Data Generation Failures
- Reduce the number of rows per table if generation fails
- Check Langfuse logs for detailed error messages
- Ensure foreign key relationships are valid

## Development

### Running Tests

```bash
# Add tests as needed
pytest tests/
```

### Code Style

This project follows PEP 8 style guidelines. Consider using:
- `black` for code formatting
- `flake8` for linting
- `mypy` for type checking

## License

This project is provided as-is for educational and development purposes.

## Contributing

Contributions are welcome! Please ensure:
1. Code follows PEP 8 style guidelines
2. All tests pass
3. Documentation is updated

## Support

For issues and questions:
1. Check the troubleshooting section
2. Review Langfuse logs for detailed error messages
3. Verify your GCP and Langfuse configurations


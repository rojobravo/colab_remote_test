# Google Colab Remote Connection Testing

This project provides tools and examples for testing remote connections with Google Colab, including authentication, data transfer, and collaborative workflows.

## Features

- Remote connection utilities for Google Colab
- Authentication mechanisms and security best practices
- Data transfer examples between local environment and Colab
- Error handling and connection stability testing
- Example notebooks for various connection scenarios

## Project Structure

```
colab_remote_test/
├── .github/
│   └── copilot-instructions.md
├── src/
│   ├── auth/
│   │   ├── __init__.py
│   │   └── google_auth.py
│   ├── connection/
│   │   ├── __init__.py
│   │   ├── colab_client.py
│   │   └── remote_utils.py
│   └── examples/
│       ├── __init__.py
│       └── basic_connection.py
├── notebooks/
│   ├── 01_authentication_test.ipynb
│   ├── 02_data_transfer_test.ipynb
│   └── 03_collaborative_workflow.ipynb
├── tests/
│   ├── __init__.py
│   ├── test_auth.py
│   └── test_connection.py
├── requirements.txt
├── setup.py
├── .gitignore
└── README.md
```

## Installation and Setup

### Prerequisites

1. **Python 3.8 or higher**
2. **Google Cloud Project** with the following APIs enabled:
   - Google Drive API
   - Google Colab API (if available)
   - Google Cloud Platform APIs
3. **OAuth 2.0 Credentials** from Google Cloud Console

### Step 1: Clone and Setup Environment

```bash
# Clone this repository
git clone <repository-url>
cd colab_remote_test

# The project uses a virtual environment (.venv) 
# If you're using VS Code, it should be automatically configured
# Otherwise, create and activate manually:
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### Step 2: Google Cloud Setup

1. Go to the [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project or select an existing one
3. Enable the required APIs:
   - Google Drive API
   - Google Cloud Platform APIs
4. Create OAuth 2.0 credentials:
   - Go to "Credentials" → "Create Credentials" → "OAuth 2.0 Client ID"
   - Choose "Desktop application"
   - Download the credentials file as `credentials.json`
   - Place it in the project root directory

### Step 3: Authentication Setup

Run the authentication setup:

```bash
# Using VS Code task (Ctrl/Cmd + Shift + P → "Tasks: Run Task" → "Setup Authentication")
# Or manually:
python -c "from src.auth.google_auth import setup_authentication; setup_authentication()"
```

This will:
- Verify your credentials file
- Open a browser for OAuth authorization
- Save your authentication token for future use

### Step 4: Verify Installation

Run the test suite to verify everything is working:

```bash
# Using VS Code task or manually:
python -m pytest tests/ -v
```

All tests should pass (49 tests expected).

## Usage

### Basic Connection Test

```python
from src.connection.colab_client import ColabClient

client = ColabClient()
client.connect()
```

### Running Notebooks

Open the notebooks in the `notebooks/` directory to see examples of:
- Authentication with Google Colab
- Data transfer between environments
- Collaborative workflow testing

## Development

### Running Tests

```bash
python -m pytest tests/
```

### Code Standards

- Use type hints for all functions
- Include comprehensive error handling
- Add logging for debugging connections
- Follow Google Colab API conventions
- Include docstrings for all functions and classes

## Contributing

1. Follow the development guidelines in `.github/copilot-instructions.md`
2. Ensure all tests pass
3. Add tests for new functionality
4. Update documentation as needed

## License

MIT License
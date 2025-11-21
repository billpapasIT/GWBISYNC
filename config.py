#!/usr/bin/env python3

# Google Workspace Configuration
GWS_SUPER_ADMIN_EMAIL = "your.admin@yourdomain.com"  # Replace with your GWS super admin email
GWS_DOMAIN_NAME = "yourdomain.com"  # Replace with your GWS domain name
SERVICE_ACCOUNT_KEY_PATH = "beyond-identity-sync.json"  # Replace with your actual service account JSON file and path

# List of Google Workspace groups to sync
GWS_GROUPS = [
    "test@yourdomain.com"
    # Add more groups here as needed
]

# Beyond Identity Configuration
BI_GROUP_PREFIX = "GoogleSCIM_"  # Prefix for Beyond Identity groups
BI_TENANT_API_TOKEN = "your_bi_tenant_api_token_here"  # Replace with your Beyond Identity API token

# Logging Configuration
LOGGING_ENABLED = True  # Enable file logging (case sensitive true/false)
LOGGING_LEVEL = "INFO"  # Log level for console output
LOGGING_DIR = "logs"  # Directory for log files (if enabled)
LOGGING_FILE_FORMAT = "sync_%Y%m%d_%H%M%S.log"  # Log file name format

# Test Mode Configuration
# When enabled, the script will only show what actions it would take without actually performing them
TEST_MODE = True  # Set to True for testing, False for production (case sensitive true/false)
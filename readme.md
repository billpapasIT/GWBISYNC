# Google Workspace to Beyond Identity SCIM Sync Tool (Python)

A production-ready Python application that synchronizes Google Workspace users and groups with Beyond Identity, ensuring proper user lifecycle management and group membership synchronization.

## 📑 Table of Contents

1. [🚀 Features](#1--features)
2. [📋 Prerequisites](#2--prerequisites)
3. [🔧 Setup Instructions](#3--setup-instructions)
   3.1. [Configure Google Cloud Service Account](#31-configure-google-cloud-service-account)
   3.2. [Configure Beyond Identity](#32-configure-beyond-identity)
   3.3. [Configure and Run the Sync](#33-configure-and-run-the-sync)
4. [📁 Project Structure](#4--project-structure)
5. [🔑 Configuration Options](#5--configuration-options)
6. [🚀 Usage Examples](#6--usage-examples)
7. [📊 What the Sync Does](#7--what-the-sync-does)
8. [🔍 Troubleshooting](#8--troubleshooting)
9. [🆘 Support and Best Practices](#9--support-and-best-practices)
10. [📄 License](#10--license)
11. [🔒 Security Notes](#11--security-notes)

## 1. 🚀 Features

This tool provides comprehensive user lifecycle management between Google Workspace and Beyond Identity:

- **User Sync**: Creates, updates, and suspends targeted users and groups in Beyond Identity.
- **Registration Sync**: Adds and removes users from a service Google group for authentication routing based on Beyond Identity registration status. 
- **Comprehensive Logging**: Provides detailed audit logs for monitoring sync operations and troubleshooting any issues
- **Test Mode**: Includes a safe testing environment that previews all changes without modifying your production systems

## 2. 📋 Prerequisites

Before setting up this sync tool, ensure you have the following access and permissions:

- **Google Workspace Super Admin Access**: You must have super administrator privileges in your Google Workspace organization to enable API access and domain-wide delegation
- **Beyond Identity Organization Account**: An active Beyond Identity account with administrative access to generate API tokens and manage SCIM settings
- **Google Cloud Project**: Access to create or manage a Google Cloud project (this can be a new project specifically for this integration)
- **Service Account Permissions**: Ability to create and configure service accounts in Google Cloud with the necessary API scopes
- **Local Script Dependencies**: Basic scripting / pythong knowledge for configuration (the tool is pre-configured and ready to run)


## 3. 🔧 Setup Instructions

The setup process involves three main steps: configuring Google Cloud, setting up Beyond Identity, and running the sync. Follow each step in order.

### 3.1. Configure Google Cloud Service Account

This step creates the necessary credentials for the tool to access your Google Workspace data.

#### 3.1.1. Create a Google Cloud Project
1. Navigate to [Google Cloud Console](https://console.cloud.google.com/)
2. Click "Select a project" at the top of the page
3. Click "New Project"
4. Enter a descriptive name (e.g., "Beyond Identity Sync")
5. Click "Create"

#### 3.1.2. Enable the Admin SDK API
1. In your new project, navigate to "APIs & Services" > "Library"
2. Search for "Admin SDK"
3. Click on "Admin SDK API"
4. Click "Enable"

#### 3.1.3. Create a Service Account
1. Navigate to the Google Cloud menu to the top left of your screen
2. Click "IAM & Admin" > "Service Accounts"
3. Click "Create Service Account"
4. Enter "beyond-identity-sync" as the service account name
5. Click "Create and Continue"
6. Skip the optional steps in "Permissions" and "Principals with access" and click "Done"

#### 3.1.4. Generate and Download the Service Account Key
1. Click on your newly created service account
2. Navigate to the "Keys" tab
3. Click "Add Key" > "Create new key"
4. Select "JSON" format
5. Click "Create" - this will automatically download the key file
6. **Rename the downloaded file** to `beyond-identity-sync.json`
7. **Move this file** to the same directory as your sync tool

#### 3.1.5. Configure Domain-Wide Delegation
1. Navigate to [Google Workspace Admin Console](https://admin.google.com/)
2. On the left menu, go to "Security" > "Access and data control" > "API Controls" 
3. Scroll down and click "MANAGE DOMAIN WIDE DELEGATION"
4. Next to API clients, click "Add new"
5. In the "Client ID" field, paste the `client_id` value from your service account JSON file
6. In the "OAuth Scopes" field, paste these scopes exactly as shown:
```https://www.googleapis.com/auth/admin.directory.group```
```https://www.googleapis.com/auth/admin.directory.user```
```https://www.googleapis.com/auth/admin.directory.group.member```
7. Click "Authorize"

### 3.2. Configure Beyond Identity

This step sets up the API connection to your Beyond Identity organization.

#### 3.2.1. Generate API Token
1. Log into your [Beyond Identity console](https://admin.byndid.com)
2. Navigate to "Settings" > "API Keys"
3. Click "Generate New API Key"
4. Provide a descriptive name (e.g., "Google Workspace Sync Tool")
5. Ensure "SCIM" permissions are enabled
6. Copy the generated token - you'll need this for the next step

#### 3.2.2. Update Configuration File
1. Open `config.py` in a text editor
2. Replace the placeholder values with your actual information:

```python
# Google Workspace Configuration
GWS_SUPER_ADMIN_EMAIL = "your.admin@yourdomain.com"  # Replace with your actual admin email
GWS_DOMAIN_NAME = "yourdomain.com"  # Replace with your actual domain
SERVICE_ACCOUNT_KEY_PATH = "beyond-identity-sync.json"  # This should match your JSON file name

# List of Google Workspace groups to sync
GWS_GROUPS = [
    "employees@yourdomain.com",  # Replace with your actual groups
    "managers@yourdomain.com",
    # Add more groups as needed
]

# Beyond Identity Configuration
BI_TENANT_API_TOKEN = "your_actual_api_token_here"  # Replace with your Beyond Identity token
```

### 3.3. Configure and Run the Sync

#### 3.3.1. Test Mode (Recommended First Step)
1. Ensure `TEST_MODE = True` in your `config.py`
2. Open terminal/command prompt in the project directory
3. Activate the virtual environment:
   ```bash
   # On Mac/Linux:
   python3 -m venv venv && source venv/bin/activate && pip install -r requirements.txt
   
   # On Windows:
   python -m venv venv && venv\Scripts\activate && pip install -r requirements.txt
   ```
4. Run the sync in test mode:
   ```bash
   python3 gwbisync.py
   ```
5. Review the output - it should show what the sync would do without making changes

#### 3.3.2. Production Run
1. Change `TEST_MODE = False` in your `config.py`
2. Run the sync again:
   ```bash
   python3 gwbisync.py
   ```
3. Monitor the output for any errors or warnings

**Important**: Always test first with `TEST_MODE = True` before running in production mode.

## 4. 📁 Project Structure

This section shows all the files in your sync tool folder. 
```
├── README.md                       # Technical documentation
├── gwbisync.py                      # Main Python script (the only file you'll run)
├── config.py                        # Configuration file (you'll edit this)
├── requirements.txt                 # Python dependencies (pre-installed)
└── beyond-identity-sync.json   # Template for your credentials

```

**Key Files You'll Work With:**
- **`gwbisync.py`** - This is the main program (the only file you'll actually run)
- **`config.py`** - Configuration file (you'll edit this with your credentials)
- **`beyond-identity-sync.json`** - Your Google Cloud credentials file (you're creating this)


## 5. 🔑 Configuration Options

Configuration settings are defined in the `config.py` file. You'll edit this file to set your specific credentials and preferences.

| Setting | Description | Default | Required |
|---------|-------------|---------|----------|
| `GWS_SUPER_ADMIN_EMAIL` | Google Workspace super admin email | `your.admin@yourdomain.com` | ✅ |
| `GWS_DOMAIN_NAME` | Google Workspace domain name | `yourdomain.com` | ✅ |
| `SERVICE_ACCOUNT_KEY_PATH` | Path to service account JSON key | `beyond-identity-sync.json` | ✅ |
| `GWS_GROUPS` | List of groups to sync | `['group1@yourdomain.com']` | ✅ |
| `BI_TENANT_API_TOKEN` | Beyond Identity API token | `your_actual_api_token_here` | ✅ |
| `BI_GROUP_PREFIX` | Prefix for Beyond Identity groups | `GoogleSCIM_` | ❌ |
| `LOGGING_LEVEL` | Log level (DEBUG, INFO, WARNING, ERROR) | `INFO` | ❌ |
| `LOGGING_ENABLED` | Enable/disable logging | `True` | ❌ |
| `TEST_MODE` | Enable test mode (no actual changes) | `False` | ❌ |

**What This Means for You**: You only need to worry about the 5 required settings (marked with ✅). The others have sensible defaults that you can leave as-is. When you edit `config.py`, you'll replace the placeholder values with your actual Google Workspace admin email, domain, groups, and Beyond Identity API token.

## 6. 🚀 Usage Examples

These are different ways to run the sync tool depending on what you want to accomplish. You'll use these commands in your terminal/command prompt after activating the virtual environment.

### Basic Sync
```bash
# Activate virtual environment first
source venv/bin/activate  # On Mac/Linux
# or
venv\Scripts\activate     # On Windows

# Then run the sync
python3 gwbisync.py
```

### Test Mode (Safe Testing)
```bash
# Edit config.py to set TEST_MODE = True
# Then run normally
python3 gwbisync.py
```

### Check Logs
```bash
# View the latest sync log
tail -f logs/sync_*.log
```

**What This Means for You**: The most important commands are "Basic Sync" and "Test Mode". You'll start with test mode to safely see what the sync would do, then switch to basic sync for actual operations.

## 7. 📊 What the Sync Does

This section explains the step-by-step process that happens when you run the sync tool. Understanding this helps you know what to expect and troubleshoot any issues that might arise.

1. **Fetches Google Workspace Groups**: Gets members of configured groups
2. **Creates Beyond Identity Groups**: Ensures BI groups exist for each GWS group
3. **Syncs Users**: Creates/updates users in Beyond Identity based on GWS membership
4. **Manages Group Membership**: Adds/removes users from BI groups based on GWS membership
5. **User Lifecycle**: Suspends users who are no longer in any synced groups
6. **Enrollment Tracking**: Manages BYID_Enrolled group for user enrollment status

**What This Means for You**: The sync tool automatically handles all the complex work of keeping your Beyond Identity system in sync with Google Workspace. It creates accounts for new users, updates existing ones, removes access for departed users, and ensures everyone has the right group memberships. You just need to run it and monitor the results.

## 8. 🔍 Troubleshooting

This section helps you resolve common issues that might occur during setup or operation. Most problems are related to permissions, API access, or configuration settings. Start here if something isn't working as expected.

### Common Issues

1. **Service Account Permissions**:
   - Ensure domain-wide delegation is enabled
   - Verify API scopes are correct
   - Check that the service account has proper permissions

2. **Beyond Identity API**:
   - Verify API token is valid and has SCIM permissions
   - Check that SCIM is enabled for your organization

3. **Google Workspace**:
   - Ensure the super admin email has proper permissions
   - Verify that the groups you're trying to sync exist

4. **Python Environment**:
   - Make sure you're in the virtual environment (you should see `(venv)` in your prompt)
   - Verify all dependencies are installed

### Logs and Monitoring

The application creates detailed logs in the `logs/` directory:
- `sync_YYYYMMDD_HHMMSS.log` - Main sync operation logs
- Log level can be adjusted via `LOGGING_LEVEL` in config.py
- Use DEBUG level for troubleshooting, INFO for normal operations

**What This Means for You**: If you encounter problems, start by checking the most common issues listed above. The logs will give you detailed information about what went wrong. Most issues can be resolved by verifying your permissions and API settings.

## 9. 🆘 Support and Best Practices

This section provides essential guidelines for running the sync tool safely and effectively in production. Following these practices ensures your identity synchronization runs smoothly and maintains security standards.

### Before Running in Production
1. **Always test first** with `TEST_MODE = True`
2. **Verify all configuration settings** in config.py
3. **Ensure all prerequisites** are met
4. **Review logs** for any error messages

### Security Considerations
- **Never commit** the actual service account JSON file to version control
- **Rotate API tokens** regularly
- **Use least privilege** principle for service account permissions
- **Monitor logs** for any suspicious activity
- **Test thoroughly** in a safe environment before production use

**What This Means for You**: These guidelines help you avoid common mistakes and maintain security. The most important rule is to always test first with TEST_MODE = True before running in production. This ensures you can see what changes would be made without actually affecting your systems.

## 10. 📄 License

This tool is provided as-is for internal use. Ensure compliance with your organization's security policies when handling service account credentials and API tokens.

## 11. 🔒 Security Notes

This section outlines critical security practices that protect your organization's data and systems. Following these guidelines is essential for maintaining the security of your identity management infrastructure.

- **Never commit** the actual service account JSON file to version control
- **Rotate API tokens** regularly
- **Use least privilege** principle for service account permissions
- **Monitor logs** for any suspicious activity
- **Test thoroughly** in a safe environment before production use

**What This Means for You**: These security practices protect your Google Workspace and Beyond Identity systems from unauthorized access. The most critical rule is to never share or upload your service account credentials, as these provide access to your organization's data.

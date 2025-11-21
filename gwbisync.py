#!/usr/bin/env python3

import sys
import requests
import json
import logging
from datetime import datetime
from pathlib import Path
from google.oauth2 import service_account
from googleapiclient.discovery import build
from config import (
    GWS_SUPER_ADMIN_EMAIL,
    SERVICE_ACCOUNT_KEY_PATH,
    BI_TENANT_API_TOKEN,
    GWS_GROUPS,
    BI_GROUP_PREFIX,
    GWS_DOMAIN_NAME,
    LOGGING_ENABLED,
    LOGGING_LEVEL,
    LOGGING_DIR,
    LOGGING_FILE_FORMAT,
    TEST_MODE
)

# Set up logging
handlers = [logging.StreamHandler(sys.stdout)]  # Always log to stdout

if LOGGING_ENABLED:
    log_dir = Path(LOGGING_DIR)
    log_dir.mkdir(exist_ok=True)
    log_file = log_dir / datetime.now().strftime(LOGGING_FILE_FORMAT)
    handlers.append(logging.FileHandler(log_file))

logging.basicConfig(
    level=getattr(logging, LOGGING_LEVEL.upper()),
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=handlers
)

logger = logging.getLogger(__name__)

# Log start of sync with configuration info
logger.info("Starting Google Workspace to Beyond Identity sync process")
logger.info(f"Configured to sync the following groups: {', '.join(GWS_GROUPS)}")
logger.info(f"Logging {'enabled' if LOGGING_ENABLED else 'disabled'} at {LOGGING_LEVEL} level")
if TEST_MODE:
    logger.info("*** TEST MODE ENABLED - No actual changes will be made ***")
else:
    logger.info("*** PRODUCTION MODE - Changes will be applied ***")

# Google API Scopes
SCOPES = [
    'https://www.googleapis.com/auth/admin.directory.user',
    'https://www.googleapis.com/auth/admin.directory.group',
    'https://www.googleapis.com/auth/admin.directory.group.member'
]

# API endpoints
BI_SCIM_USERS_URL = "https://api.byndid.com/scim/v2/Users"
BI_SCIM_GROUPS_URL = "https://api.byndid.com/scim/v2/Groups"
BI_NATIVE_USERS_URL = "https://api.byndid.com/v2/users"  # Native API endpoint

# Headers for API calls
headers = {
    "Content-Type": "application/scim+json",
    "Authorization": f"Bearer {BI_TENANT_API_TOKEN}"
}

def get_google_service():
    """Create and return a Google Workspace service instance."""
    creds = service_account.Credentials.from_service_account_file(
        SERVICE_ACCOUNT_KEY_PATH,
        scopes=SCOPES,
        subject=GWS_SUPER_ADMIN_EMAIL
    )
    return build('admin', 'directory_v1', credentials=creds)

def get_group_members(service, group_email):
    """Get all members of a Google Workspace group."""
    all_members = []
    try:
        response = service.members().list(groupKey=group_email).execute()
        members = response.get('members', [])
        all_members.extend(members)

        while 'nextPageToken' in response:
            page_token = response['nextPageToken']
            response = service.members().list(
                groupKey=group_email,
                pageToken=page_token
            ).execute()
            members = response.get('members', [])
            all_members.extend(members)
    except Exception as e:
        if 'notFound' in str(e):
            logger.info(f"Group {group_email} not found")
            return []
        logger.error(f"Error getting members for group {group_email}: {str(e)}")
        return []
    
    return all_members

def get_user_details(service, user_id):
    """Get detailed user information from Google Workspace."""
    try:
        return service.users().get(userKey=user_id).execute()
    except Exception as e:
        logger.error(f"Error getting user details for {user_id}: {str(e)}")
        return None

def create_bi_group(group_email):
    """Create a group in Beyond Identity via SCIM."""
    # Extract group name from email (everything before @)
    group_name = group_email.split('@')[0]
    
    group_payload = {
        "schemas": ["urn:ietf:params:scim:schemas:core:2.0:Group"],
        "displayName": group_name,
        "externalId": group_name  # Use group name as externalId instead of email
    }
    
    # Check if group already exists by group name
    params = {'filter': f'externalId eq "{group_name}"'}
    response = requests.get(BI_SCIM_GROUPS_URL, headers=headers, params=params)
    
    if response.ok:
        groups = response.json().get('Resources', [])
        if groups:
            logger.info(f"Group {group_name} already exists with ID: {groups[0]['id']}")
            return groups[0]['id']
    
    # Create new group if it doesn't exist
    if TEST_MODE:
        logger.info(f"[TEST MODE] Would create group {group_name} in Beyond Identity")
        return "test-group-id"  # Return a dummy ID for test mode
    
    try:
        response = requests.post(BI_SCIM_GROUPS_URL, headers=headers, json=group_payload)
        
        if response.status_code == 201:
            group_id = response.json()['id']
            logger.info(f"Group {group_name} created successfully with ID: {group_id}")
            return group_id
        elif response.status_code == 409:
            # Group might exist but wasn't found in the filter query
            params = {'filter': f'displayName eq "{group_name}"'}
            response = requests.get(BI_SCIM_GROUPS_URL, headers=headers, params=params)
            if response.ok:
                groups = response.json().get('Resources', [])
                if groups:
                    logger.info(f"Group {group_name} found with ID: {groups[0]['id']}")
                    return groups[0]['id']
        logger.error(f"Failed to create group: {response.text}")
        return None
    except Exception as e:
        logger.error(f"Error creating group {group_name}: {str(e)}")
        return None

def create_or_update_bi_user(user_data):
    """Create or update a user in Beyond Identity via SCIM."""
    logger.info(f"Processing user {user_data['primaryEmail']}")
    user_payload = {
        "schemas": ["urn:ietf:params:scim:schemas:core:2.0:User"],
        "userName": user_data['primaryEmail'],
        "active": True,
        "name": {
            "givenName": user_data['name'].get('givenName', ''),
            "familyName": user_data['name'].get('familyName', '')
        },
        "displayName": user_data['name'].get('fullName', ''),
        "externalId": user_data['primaryEmail'],  # Use email as externalId instead of Google Workspace ID
        "emails": [
            {
                "value": user_data['primaryEmail'],
                "primary": True
            }
        ]
    }
    
    # First check if user exists by email (primary matching)
    params = {'filter': f'userName eq "{user_data["primaryEmail"]}"'}
    response = requests.get(BI_SCIM_USERS_URL, headers=headers, params=params)
    
    if response.ok:
        users = response.json().get('Resources', [])
        if users:
            # User exists, check if it's a SCIM-sourced user
            existing_user = users[0]
            user_id = existing_user['id']
            existing_external_id = existing_user.get('externalId', '')
            
            # Check if this is actually a SCIM-sourced user using the native API
            # This is more reliable than just checking externalId format
            if not is_scim_sourced_user(user_id):
                logger.warning(f"User {user_data['primaryEmail']} exists but is not SCIM-sourced (externalId: {existing_external_id}), skipping update")
                return None
            
            # User is SCIM-sourced, proceed with update check
            # Compare current user data with new data to see if update is needed
            needs_update = False
            changes = []
            
            # Check name fields
            existing_name = existing_user.get('name', {})
            new_name = user_payload['name']
            
            if (existing_name.get('givenName', '') != new_name.get('givenName', '') or
                existing_name.get('familyName', '') != new_name.get('familyName', '')):
                needs_update = True
                changes.append('name')
            
            # Check displayName
            if existing_user.get('displayName', '') != user_payload.get('displayName', ''):
                needs_update = True
                changes.append('displayName')
            
            # Check active status
            if existing_user.get('active', True) != user_payload.get('active', True):
                needs_update = True
                changes.append('active status')
            
            # Check email (primary email should be the same, but verify)
            existing_emails = existing_user.get('emails', [])
            primary_email_found = False
            for email in existing_emails:
                if email.get('primary', False) and email.get('value') == user_data['primaryEmail']:
                    primary_email_found = True
                    break
            
            if not primary_email_found:
                needs_update = True
                changes.append('primary email')
            
            if needs_update:
                if TEST_MODE:
                    logger.info(f"[TEST MODE] Would update user {user_data['primaryEmail']} (changes: {', '.join(changes)})")
                    return user_id
                
                # Perform the update
                response = requests.put(
                    f"{BI_SCIM_USERS_URL}/{user_id}",
                    headers=headers,
                    json=user_payload
                )
                if response.status_code == 200:
                    logger.info(f"User {user_data['primaryEmail']} updated successfully (changes: {', '.join(changes)})")
                    return user_id
                else:
                    logger.error(f"Failed to update user {user_data['primaryEmail']}: {response.text}")
                    return None
            else:
                logger.info(f"User {user_data['primaryEmail']} is up to date, no changes needed")
                return user_id
        else:
            # If no user found by email, check by externalId as fallback
            params = {'filter': f'externalId eq "{user_data["primaryEmail"]}"'}
            response = requests.get(BI_SCIM_USERS_URL, headers=headers, params=params)
            if response.ok:
                users = response.json().get('Resources', [])
                if users:
                    # User exists with same externalId but different username
                    logger.warning(f"Warning: User {user_data['primaryEmail']} already exists in BI with a different username")
                    logger.warning("This user will not be synced to avoid conflicts")
                    return None
            
            # Create new user (this will be a SCIM-sourced user)
            if TEST_MODE:
                logger.info(f"[TEST MODE] Would create new user {user_data['primaryEmail']} in Beyond Identity")
                return "test-user-id"  # Return a dummy ID for test mode
            
            response = requests.post(BI_SCIM_USERS_URL, headers=headers, json=user_payload)
            if response.status_code == 201:
                user_id = response.json()['id']
                logger.info(f"User {user_data['primaryEmail']} created successfully as SCIM user")
                return user_id
    
    logger.error(f"Failed to create/update user {user_data['primaryEmail']}: {response.text}")
    return None

def add_user_to_group(user_id, group_id):
    """Add a user to a Beyond Identity group."""
    # First check if user is SCIM-sourced using native API
    if not is_scim_sourced_user(user_id):
        logger.warning(f"User {user_id} is not SCIM-sourced, skipping group addition")
        return
    
    # First check if user is already a member of the group
    response = requests.get(f"{BI_SCIM_GROUPS_URL}/{group_id}", headers=headers)
    if response.status_code == 200:
        group_data = response.json()
        members = group_data.get('members', [])
        
        # Check if user is already a member
        for member in members:
            if member.get('value') == user_id:
                logger.info(f"User {user_id} is already a member of group {group_id}, skipping add operation")
                return
    
    if TEST_MODE:
        logger.info(f"[TEST MODE] Would add user {user_id} to group {group_id}")
        return
    
    patch_data = {
        "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
        "Operations": [
            {
                "op": "add",
                "value": {
                    "members": [{"value": user_id}]
                }
            }
        ]
    }
    
    response = requests.patch(
        f"{BI_SCIM_GROUPS_URL}/{group_id}",
        headers=headers,
        json=patch_data
    )
    
    if response.status_code == 200:
        logger.info(f"User {user_id} added to group {group_id} successfully")
    else:
        logger.error(f"Failed to add user {user_id} to group {group_id}: {response.text}")

def remove_user_from_group(user_id, group_id):
    """Remove a user from a Beyond Identity group."""
    # First check if user is SCIM-sourced using native API
    if not is_scim_sourced_user(user_id):
        logger.warning(f"User {user_id} is not SCIM-sourced, skipping group removal")
        return
    
    # First check if user is actually a member of the group
    response = requests.get(f"{BI_SCIM_GROUPS_URL}/{group_id}", headers=headers)
    if response.status_code == 200:
        group_data = response.json()
        members = group_data.get('members', [])
        
        # Check if user is a member
        user_is_member = False
        for member in members:
            if member.get('value') == user_id:
                user_is_member = True
                break
        
        if not user_is_member:
            logger.info(f"User {user_id} is not a member of group {group_id}, skipping remove operation")
            return
    
    if TEST_MODE:
        logger.info(f"[TEST MODE] Would remove user {user_id} from group {group_id}")
        return
    
    patch_data = {
        "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
        "Operations": [
            {
                "op": "remove",
                "path": f"members[value eq \"{user_id}\"]"
            }
        ]
    }
    
    response = requests.patch(
        f"{BI_SCIM_GROUPS_URL}/{group_id}",
        headers=headers,
        json=patch_data
    )
    
    if response.status_code == 200:
        logger.info(f"User {user_id} removed from group {group_id} successfully")
    else:
        logger.error(f"Failed to remove user {user_id} from group {group_id}: {response.text}")

def suspend_user(user_id):
    """Suspend a user in Beyond Identity."""
    logger.info(f"Attempting to suspend user {user_id}")
    
    # First check if user is SCIM-sourced using native API
    if not is_scim_sourced_user(user_id):
        logger.warning(f"User {user_id} is not SCIM-sourced, skipping suspension")
        return
    
    # Get current user data from SCIM API
    response = requests.get(f"{BI_SCIM_USERS_URL}/{user_id}", headers=headers)
    if response.status_code != 200:
        logger.error(f"Error getting user {user_id}: {response.text}")
        return
    
    user_data = response.json()
    
    # Check if user is already suspended
    if not user_data.get('active', True):
        logger.info(f"User {user_id} is already suspended, no update needed")
        return
    
    # Update user to suspended status
    if TEST_MODE:
        logger.info(f"[TEST MODE] Would suspend user {user_id}")
        return
    
    user_data['active'] = False
    
    response = requests.put(
        f"{BI_SCIM_USERS_URL}/{user_id}",
        headers=headers,
        json=user_data
    )
    
    if response.status_code == 200:
        logger.info(f"User {user_id} suspended successfully")
    else:
        logger.error(f"Failed to suspend user {user_id}: {response.text}")

def create_or_get_byid_enrolled_group(service):
    """Create or get the BYID_Enrolled group in Google Workspace."""
    group_email = f"BYID_Enrolled@{GWS_DOMAIN_NAME}"
    
    try:
        # Check if group exists
        group = service.groups().get(groupKey=group_email).execute()
        logger.info(f"BYID_Enrolled group already exists: {group_email}")
        return group_email
    except Exception as e:
        if 'notFound' in str(e):
            # Create the group if it doesn't exist
            if TEST_MODE:
                logger.info(f"[TEST MODE] Would create BYID_Enrolled group: {group_email}")
                return group_email
            
            group_body = {
                'email': group_email,
                'name': 'BYID_Enrolled',
                'description': 'Users enrolled in Beyond Identity'
            }
            try:
                group = service.groups().insert(body=group_body).execute()
                logger.info(f"Created BYID_Enrolled group: {group_email}")
                return group_email
            except Exception as create_error:
                logger.error(f"Failed to create BYID_Enrolled group: {str(create_error)}")
                return None
        else:
            logger.error(f"Error checking BYID_Enrolled group: {str(e)}")
            return None

def get_bi_user_info(bi_user_id):
    """Get user information from Beyond Identity native API including source and enrollment status."""
    logger.info(f"Getting user info for user {bi_user_id}")
    try:
        # Query the native API endpoint
        response = requests.get(
            f"https://api.byndid.com/v2/users/{bi_user_id}",
            headers={
                "Authorization": f"Bearer {BI_TENANT_API_TOKEN}",
                "Content-Type": "application/json"
            }
        )
        
        if response.status_code == 200:
            user = response.json()
            # Check if user has any active passkeys
            has_active_passkey = user.get("has_active_passkey", False)
            source = user.get("source", "unknown")
            username = user.get("username", "unknown")
            
            logger.info(f"User {username} source: {source}, has active passkeys: {has_active_passkey}")
            return {
                "has_active_passkey": has_active_passkey,
                "source": source,
                "username": username,
                "state": user.get("state", "unknown")
            }
        else:
            logger.error(f"Error getting user info for user {bi_user_id}: {response.text}")
            return None
    except Exception as e:
        logger.error(f"Error getting user info for user {bi_user_id}: {str(e)}")
        return None

def is_scim_sourced_user(bi_user_id):
    """Check if a user is SCIM-sourced using the native API."""
    user_info = get_bi_user_info(bi_user_id)
    if user_info:
        return user_info["source"] == "scim"
    return False

def get_bi_enrollment_status(bi_user_id):
    """Check if a user has any active passkeys using the native API."""
    user_info = get_bi_user_info(bi_user_id)
    if user_info:
        return user_info["has_active_passkey"]
    return False

def update_byid_enrolled_group(service, group_email, user_email, should_be_member):
    """Add or remove a user from the BYID_Enrolled group."""
    if TEST_MODE:
        action = "add to" if should_be_member else "remove from"
        logger.info(f"[TEST MODE] Would {action} {user_email} to/from BYID_Enrolled group")
        return
    
    try:
        if should_be_member:
            # Add user to group
            member_body = {
                'email': user_email,
                'role': 'MEMBER'
            }
            service.members().insert(
                groupKey=group_email,
                body=member_body
            ).execute()
            logger.info(f"Added {user_email} to BYID_Enrolled group")
        else:
            # Remove user from group
            service.members().delete(
                groupKey=group_email,
                memberKey=user_email
            ).execute()
            logger.info(f"Removed {user_email} from BYID_Enrolled group")
    except Exception as e:
        if 'memberKey' in str(e) and 'notFound' in str(e):
            # User is not in group, which is fine if we're trying to remove them
            if not should_be_member:
                logger.info(f"User {user_email} not in BYID_Enrolled group (as expected)")
            else:
                logger.error(f"Error adding {user_email} to BYID_Enrolled group: {str(e)}")
        else:
            logger.error(f"Error updating BYID_Enrolled group for {user_email}: {str(e)}")

def get_detailed_user_info(user_email):
    """Get detailed user information from Beyond Identity."""
    try:
        # First, find the user by email
        params = {'filter': f'userName eq "{user_email}"'}
        response = requests.get(BI_SCIM_USERS_URL, headers=headers, params=params)
        
        if response.status_code == 200:
            users = response.json().get('Resources', [])
            if users:
                user = users[0]
                logger.info("\nDetailed User Information:")
                logger.info(f"User ID: {user.get('id')}")
                logger.info(f"Username: {user.get('userName')}")
                logger.info(f"Active: {user.get('active')}")
                logger.info(f"External ID: {user.get('externalId')}")
                
                # Print name information
                name = user.get('name', {})
                logger.info("\nName Information:")
                logger.info(f"Given Name: {name.get('givenName')}")
                logger.info(f"Family Name: {name.get('familyName')}")
                logger.info(f"Display Name: {name.get('displayName')}")
                
                # Print email information
                emails = user.get('emails', [])
                logger.info("\nEmail Information:")
                for email in emails:
                    logger.info(f"Email: {email.get('value')} (Primary: {email.get('primary', False)})")
                
                # Print passkey information
                passkeys = user.get('passkeys', [])
                logger.info("\nPasskey Information:")
                if passkeys:
                    for i, passkey in enumerate(passkeys, 1):
                        logger.info(f"\nPasskey {i}:")
                        logger.info(f"  ID: {passkey.get('id')}")
                        logger.info(f"  Active: {passkey.get('active')}")
                        logger.info(f"  Created: {passkey.get('created')}")
                        logger.info(f"  Last Used: {passkey.get('lastUsed')}")
                else:
                    logger.info("No passkeys found")
                
                # Print group memberships
                groups = user.get('groups', [])
                logger.info("\nGroup Memberships:")
                if groups:
                    for group in groups:
                        logger.info(f"Group ID: {group.get('value')}")
                        logger.info(f"Display: {group.get('display')}")
                else:
                    logger.info("No group memberships found")
                
                return True
            else:
                logger.info(f"No user found with email {user_email}")
                return False
        else:
            logger.error(f"Error querying user: {response.text}")
            return False
    except Exception as e:
        logger.error(f"Error getting user information: {str(e)}")
        return False

def main():
    logger.info("Starting main sync process")
    
    # Initialize Google Workspace service
    service = get_google_service()
    logger.info("Successfully initialized Google Workspace service")
    
    # Create or get the BYID_Enrolled group
    byid_enrolled_group = create_or_get_byid_enrolled_group(service)
    if not byid_enrolled_group:
        logger.error("Failed to create/get BYID_Enrolled group, exiting")
        return
    
    # Get all BI users first to track existing SCIM users
    response = requests.get(BI_SCIM_USERS_URL, headers=headers)
    if response.status_code != 200:
        logger.error(f"Error getting BI users: {response.text}")
        return
    
    bi_users = response.json().get('Resources', [])
    logger.info(f"Found {len(bi_users)} total users in Beyond Identity")
    
    # Track all users and their group memberships
    all_users = {}  # user_email -> {groups: set(), bi_id: str, was_in_group: bool, is_scim_user: bool}
    
    # Initialize all_users with existing BI users
    for bi_user in bi_users:
        username = bi_user.get('userName')
        bi_user_id = bi_user.get('id')
        
        if username and bi_user_id:
            # Check if this is a SCIM-sourced user using the native API
            if is_scim_sourced_user(bi_user_id):
                all_users[username] = {
                    'groups': set(),
                    'bi_id': bi_user_id,
                    'was_in_group': False,  # Will be set to True if found in current groups
                    'is_scim_user': True,
                    'username': username
                }
                logger.debug(f"Identified SCIM user: {username}")
            else:
                logger.debug(f"Skipping non-SCIM user {username}")
        else:
            logger.debug(f"Skipping user without username or ID: {bi_user.get('id', 'unknown')}")
    
    # Process each group
    for group_email in GWS_GROUPS:
        logger.info(f"\nProcessing group: {group_email}")
        
        # Create or get BI group
        bi_group_id = create_bi_group(group_email)
        if not bi_group_id:
            logger.error(f"Failed to get/create BI group for {group_email}, skipping")
            continue
        
        # Get group members
        members = get_group_members(service, group_email)
        logger.info(f"Found {len(members)} members in group {group_email}")
        
        # Process each member
        for member in members:
            user_id = member['id']
            
            # Get user details first to get the email
            user_data = get_user_details(service, user_id)
            if not user_data:
                continue
            
            user_email = user_data['primaryEmail']
            
            # Initialize user tracking if needed
            if user_email not in all_users:
                all_users[user_email] = {
                    'groups': set(),
                    'bi_id': None,
                    'was_in_group': True,
                    'is_scim_user': False  # Will be set to True when we create/update in BI
                }
            
            # Add group to user's tracked groups and mark as currently in group
            all_users[user_email]['groups'].add(group_email)
            all_users[user_email]['was_in_group'] = True
            
            # Create/update user in BI
            bi_user_id = create_or_update_bi_user(user_data)
            if bi_user_id:
                all_users[user_email]['bi_id'] = bi_user_id
                all_users[user_email]['is_scim_user'] = True  # Mark as SCIM user
                all_users[user_email]['username'] = user_email
                add_user_to_group(bi_user_id, bi_group_id)
                
                # Check enrollment status and update BYID_Enrolled group
                is_enrolled = get_bi_enrollment_status(bi_user_id)
                update_byid_enrolled_group(
                    service,
                    byid_enrolled_group,
                    user_email,
                    is_enrolled
                )
    
    # Process users who are no longer in any groups
    for user_email, user_info in all_users.items():
        if not user_info['is_scim_user']:
            logger.info(f"\nSkipping non-SCIM user {user_info.get('username', user_email)}")
            continue
            
        if not user_info['was_in_group']:
            logger.info(f"\nUser {user_info['username']} is no longer in any tracked groups")
            
            # Remove from all BI groups
            for bi_user in bi_users:
                if bi_user['id'] == user_info['bi_id']:
                    for group in bi_user.get('groups', []):
                        # Check if group is one of our synced groups by comparing group names
                        group_display = group.get('display', '')
                        # Extract group name from the groups we're syncing
                        for gws_group in GWS_GROUPS:
                            gws_group_name = gws_group.split('@')[0]
                            if group_display == gws_group_name:
                                logger.info(f"Removing user from BI group {group.get('display')}")
                                remove_user_from_group(user_info['bi_id'], group['value'])
                                break
            
            # Suspend the user
            suspend_user(user_info['bi_id'])
            
            # Remove from BYID_Enrolled group
            update_byid_enrolled_group(
                service,
                byid_enrolled_group,
                user_email,
                False
            )
        else:
            logger.info(f"\nUser {user_info['username']} is still in tracked groups, checking enrollment")
            # Check enrollment status and update BYID_Enrolled group
            is_enrolled = get_bi_enrollment_status(user_info['bi_id'])
            update_byid_enrolled_group(
                service,
                byid_enrolled_group,
                user_email,
                is_enrolled
            )

    logger.info("Sync process completed successfully")

if __name__ == "__main__":
    main() 
"""
Google Authentication utilities for Colab remote connections.

This module provides authentication mechanisms for connecting to Google Colab
and other Google services from remote environments.
"""

import os
import json
import logging
from typing import Optional, Dict, Any
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.exceptions import RefreshError

logger = logging.getLogger(__name__)

# Default scopes for Google Colab access
DEFAULT_SCOPES = [
    'https://www.googleapis.com/auth/drive',
    'https://www.googleapis.com/auth/colab',
    'https://www.googleapis.com/auth/cloud-platform'
]


class GoogleAuthenticator:
    """Handle Google authentication for Colab remote connections."""
    
    def __init__(
        self,
        credentials_path: Optional[str] = None,
        token_path: Optional[str] = None,
        scopes: Optional[list] = None
    ):
        """
        Initialize the Google authenticator.
        
        Args:
            credentials_path: Path to the OAuth 2.0 credentials file
            token_path: Path to store/load the access token
            scopes: List of OAuth scopes to request
        """
        self.credentials_path = credentials_path or self._find_credentials_file()
        self.token_path = token_path or 'token.json'
        self.scopes = scopes or DEFAULT_SCOPES
        self.credentials: Optional[Credentials] = None
    
    def _find_credentials_file(self) -> Optional[str]:
        """Find credentials file in common locations."""
        common_paths = [
            'credentials.json',
            'client_secret.json',
            os.path.expanduser('~/.config/gcloud/credentials.json'),
            os.path.expanduser('~/.google/credentials.json')
        ]
        
        for path in common_paths:
            if os.path.exists(path):
                logger.info(f"Found credentials file at: {path}")
                return path
        
        logger.warning("No credentials file found in common locations")
        return None
    
    def authenticate(self) -> bool:
        """
        Perform authentication flow.
        
        Returns:
            True if authentication successful, False otherwise
        """
        try:
            # Try to load existing token
            if os.path.exists(self.token_path):
                self.credentials = Credentials.from_authorized_user_file(
                    self.token_path, self.scopes
                )
            
            # If there are no (valid) credentials available, let the user log in
            if not self.credentials or not self.credentials.valid:
                if self.credentials and self.credentials.expired and self.credentials.refresh_token:
                    try:
                        self.credentials.refresh(Request())
                        logger.info("Successfully refreshed existing credentials")
                    except RefreshError:
                        logger.warning("Failed to refresh credentials, starting new flow")
                        self.credentials = None
                
                if not self.credentials:
                    if not self.credentials_path:
                        raise ValueError("No credentials file found. Please provide credentials.json")
                    
                    flow = InstalledAppFlow.from_client_secrets_file(
                        self.credentials_path, self.scopes
                    )
                    self.credentials = flow.run_local_server(port=0)
                    logger.info("Successfully completed authentication flow")
                
                # Save the credentials for the next run
                with open(self.token_path, 'w') as token:
                    token.write(self.credentials.to_json())
                logger.info(f"Credentials saved to {self.token_path}")
            
            return True
            
        except Exception as e:
            logger.error(f"Authentication failed: {e}")
            return False
    
    def get_credentials(self) -> Optional[Credentials]:
        """
        Get the current credentials.
        
        Returns:
            Google credentials object or None if not authenticated
        """
        return self.credentials
    
    def is_authenticated(self) -> bool:
        """
        Check if currently authenticated.
        
        Returns:
            True if authenticated and credentials are valid
        """
        return (
            self.credentials is not None and 
            self.credentials.valid
        )
    
    def revoke_credentials(self) -> bool:
        """
        Revoke current credentials and remove token file.
        
        Returns:
            True if successfully revoked
        """
        try:
            if self.credentials and self.credentials.valid:
                # Revoke the credentials
                import requests
                requests.post(
                    'https://oauth2.googleapis.com/revoke',
                    params={'token': self.credentials.token},
                    headers={'content-type': 'application/x-www-form-urlencoded'}
                )
            
            # Remove token file
            if os.path.exists(self.token_path):
                os.remove(self.token_path)
            
            self.credentials = None
            logger.info("Credentials revoked successfully")
            return True
            
        except Exception as e:
            logger.error(f"Failed to revoke credentials: {e}")
            return False
    
    def get_user_info(self) -> Optional[Dict[str, Any]]:
        """
        Get information about the authenticated user.
        
        Returns:
            Dictionary with user information or None if not authenticated
        """
        if not self.is_authenticated():
            return None
        
        try:
            import requests
            
            response = requests.get(
                'https://www.googleapis.com/oauth2/v2/userinfo',
                headers={'Authorization': f'Bearer {self.credentials.token}'}
            )
            
            if response.status_code == 200:
                return response.json()
            else:
                logger.error(f"Failed to get user info: {response.status_code}")
                return None
                
        except Exception as e:
            logger.error(f"Error getting user info: {e}")
            return None


def quick_auth(credentials_path: Optional[str] = None) -> Optional[Credentials]:
    """
    Quick authentication helper function.
    
    Args:
        credentials_path: Path to credentials file
        
    Returns:
        Google credentials object or None if authentication failed
    """
    authenticator = GoogleAuthenticator(credentials_path=credentials_path)
    
    if authenticator.authenticate():
        return authenticator.get_credentials()
    
    return None


def setup_authentication() -> bool:
    """
    Interactive setup for authentication.
    
    Returns:
        True if setup completed successfully
    """
    print("Setting up Google authentication for Colab remote connections...")
    print("\nTo get started, you'll need:")
    print("1. A Google Cloud Project with the necessary APIs enabled")
    print("2. OAuth 2.0 credentials downloaded as 'credentials.json'")
    print("3. The credentials file in your project directory")
    
    credentials_path = input("\nEnter path to your credentials.json file (or press Enter for default): ").strip()
    if not credentials_path:
        credentials_path = None
    
    authenticator = GoogleAuthenticator(credentials_path=credentials_path)
    
    if authenticator.authenticate():
        user_info = authenticator.get_user_info()
        if user_info:
            print(f"\nAuthentication successful!")
            print(f"Logged in as: {user_info.get('email', 'Unknown')}")
        return True
    else:
        print("\nAuthentication failed. Please check your credentials and try again.")
        return False


if __name__ == "__main__":
    # Run interactive setup when module is executed directly
    setup_authentication()
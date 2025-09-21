"""
Tests for Google authentication module.

This module contains unit tests for the Google authentication functionality
used in Colab remote connections.
"""

import unittest
import os
import tempfile
import json
from unittest.mock import Mock, patch, MagicMock

import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.auth.google_auth import GoogleAuthenticator, quick_auth, setup_authentication


class TestGoogleAuthenticator(unittest.TestCase):
    """Test cases for GoogleAuthenticator class."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.temp_dir = tempfile.mkdtemp()
        self.test_credentials_path = os.path.join(self.temp_dir, 'test_credentials.json')
        self.test_token_path = os.path.join(self.temp_dir, 'test_token.json')
        
        # Create a mock credentials file
        mock_credentials = {
            "installed": {
                "client_id": "test_client_id",
                "client_secret": "test_client_secret",
                "redirect_uris": ["urn:ietf:wg:oauth:2.0:oob", "http://localhost"]
            }
        }
        
        with open(self.test_credentials_path, 'w') as f:
            json.dump(mock_credentials, f)
    
    def tearDown(self):
        """Clean up test fixtures."""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def test_init_with_credentials_path(self):
        """Test initialization with custom credentials path."""
        auth = GoogleAuthenticator(credentials_path=self.test_credentials_path)
        self.assertEqual(auth.credentials_path, self.test_credentials_path)
        self.assertIsNone(auth.credentials)
    
    def test_init_with_token_path(self):
        """Test initialization with custom token path."""
        auth = GoogleAuthenticator(token_path=self.test_token_path)
        self.assertEqual(auth.token_path, self.test_token_path)
    
    def test_init_with_custom_scopes(self):
        """Test initialization with custom scopes."""
        custom_scopes = ['https://www.googleapis.com/auth/drive.readonly']
        auth = GoogleAuthenticator(scopes=custom_scopes)
        self.assertEqual(auth.scopes, custom_scopes)
    
    def test_find_credentials_file(self):
        """Test finding credentials file in common locations."""
        auth = GoogleAuthenticator()
        
        # Test with existing file
        with patch('os.path.exists') as mock_exists:
            mock_exists.side_effect = lambda path: path == 'credentials.json'
            result = auth._find_credentials_file()
            self.assertEqual(result, 'credentials.json')
        
        # Test with no file found
        with patch('os.path.exists', return_value=False):
            result = auth._find_credentials_file()
            self.assertIsNone(result)
    
    @patch('src.auth.google_auth.Credentials')
    @patch('src.auth.google_auth.InstalledAppFlow')
    @patch('os.path.exists')
    def test_authenticate_new_flow(self, mock_exists, mock_flow_class, mock_credentials_class):
        """Test authentication with new OAuth flow."""
        # Setup mocks
        mock_exists.return_value = False  # No existing token
        mock_flow = Mock()
        mock_flow_class.from_client_secrets_file.return_value = mock_flow
        
        mock_creds = Mock()
        mock_creds.valid = True
        mock_creds.to_json.return_value = '{"token": "test_token"}'
        mock_flow.run_local_server.return_value = mock_creds
        
        # Test authentication
        auth = GoogleAuthenticator(
            credentials_path=self.test_credentials_path,
            token_path=self.test_token_path
        )
        
        with patch('builtins.open', unittest.mock.mock_open()) as mock_open:
            result = auth.authenticate()
        
        self.assertTrue(result)
        self.assertEqual(auth.credentials, mock_creds)
        mock_flow.run_local_server.assert_called_once()
        mock_open.assert_called_once()
    
    @patch('src.auth.google_auth.Credentials')
    @patch('os.path.exists')
    def test_authenticate_existing_token(self, mock_exists, mock_credentials_class):
        """Test authentication with existing valid token."""
        # Setup mocks
        mock_exists.return_value = True  # Existing token file
        
        mock_creds = Mock()
        mock_creds.valid = True
        mock_credentials_class.from_authorized_user_file.return_value = mock_creds
        
        # Test authentication
        auth = GoogleAuthenticator(
            credentials_path=self.test_credentials_path,
            token_path=self.test_token_path
        )
        
        result = auth.authenticate()
        
        self.assertTrue(result)
        self.assertEqual(auth.credentials, mock_creds)
    
    @patch('src.auth.google_auth.Credentials')
    @patch('src.auth.google_auth.Request')
    @patch('os.path.exists')
    def test_authenticate_refresh_token(self, mock_exists, mock_request_class, mock_credentials_class):
        """Test authentication with token refresh."""
        # Setup mocks
        mock_exists.return_value = True
        
        mock_creds = Mock()
        mock_creds.valid = False
        mock_creds.expired = True
        mock_creds.refresh_token = 'refresh_token'
        mock_credentials_class.from_authorized_user_file.return_value = mock_creds
        
        mock_request = Mock()
        mock_request_class.return_value = mock_request
        
        # Test authentication
        auth = GoogleAuthenticator(
            credentials_path=self.test_credentials_path,
            token_path=self.test_token_path
        )
        
        with patch('builtins.open', unittest.mock.mock_open()) as mock_open:
            result = auth.authenticate()
        
        self.assertTrue(result)
        mock_creds.refresh.assert_called_once_with(mock_request)
    
    def test_is_authenticated_valid_credentials(self):
        """Test is_authenticated with valid credentials."""
        auth = GoogleAuthenticator()
        
        mock_creds = Mock()
        mock_creds.valid = True
        auth.credentials = mock_creds
        
        self.assertTrue(auth.is_authenticated())
    
    def test_is_authenticated_invalid_credentials(self):
        """Test is_authenticated with invalid credentials."""
        auth = GoogleAuthenticator()
        
        # Test with no credentials
        self.assertFalse(auth.is_authenticated())
        
        # Test with invalid credentials
        mock_creds = Mock()
        mock_creds.valid = False
        auth.credentials = mock_creds
        
        self.assertFalse(auth.is_authenticated())
    
    def test_get_credentials(self):
        """Test getting credentials."""
        auth = GoogleAuthenticator()
        
        # Test with no credentials
        self.assertIsNone(auth.get_credentials())
        
        # Test with credentials
        mock_creds = Mock()
        auth.credentials = mock_creds
        
        self.assertEqual(auth.get_credentials(), mock_creds)
    
    @patch('requests.post')
    @patch('os.path.exists')
    @patch('os.remove')
    def test_revoke_credentials(self, mock_remove, mock_exists, mock_post):
        """Test credential revocation."""
        # Setup mocks
        mock_exists.return_value = True
        mock_post.return_value = Mock(status_code=200)
        
        auth = GoogleAuthenticator(token_path=self.test_token_path)
        
        mock_creds = Mock()
        mock_creds.valid = True
        mock_creds.token = 'test_token'
        auth.credentials = mock_creds
        
        result = auth.revoke_credentials()
        
        self.assertTrue(result)
        self.assertIsNone(auth.credentials)
        mock_post.assert_called_once()
        mock_remove.assert_called_once_with(self.test_token_path)
    
    @patch('requests.get')
    def test_get_user_info_success(self, mock_get):
        """Test successful user info retrieval."""
        # Setup mocks
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            'email': 'test@example.com',
            'name': 'Test User',
            'id': '12345'
        }
        mock_get.return_value = mock_response
        
        auth = GoogleAuthenticator()
        mock_creds = Mock()
        mock_creds.valid = True
        mock_creds.token = 'test_token'
        auth.credentials = mock_creds
        
        user_info = auth.get_user_info()
        
        self.assertIsNotNone(user_info)
        self.assertEqual(user_info['email'], 'test@example.com')
        mock_get.assert_called_once()
    
    @patch('requests.get')
    def test_get_user_info_failure(self, mock_get):
        """Test failed user info retrieval."""
        # Setup mocks
        mock_response = Mock()
        mock_response.status_code = 401
        mock_get.return_value = mock_response
        
        auth = GoogleAuthenticator()
        mock_creds = Mock()
        mock_creds.valid = True
        mock_creds.token = 'test_token'
        auth.credentials = mock_creds
        
        user_info = auth.get_user_info()
        
        self.assertIsNone(user_info)
    
    def test_get_user_info_not_authenticated(self):
        """Test user info retrieval when not authenticated."""
        auth = GoogleAuthenticator()
        user_info = auth.get_user_info()
        self.assertIsNone(user_info)


class TestUtilityFunctions(unittest.TestCase):
    """Test cases for utility functions."""
    
    @patch('src.auth.google_auth.GoogleAuthenticator')
    def test_quick_auth_success(self, mock_auth_class):
        """Test successful quick authentication."""
        mock_auth = Mock()
        mock_auth.authenticate.return_value = True
        mock_creds = Mock()
        mock_auth.get_credentials.return_value = mock_creds
        mock_auth_class.return_value = mock_auth
        
        result = quick_auth('test_credentials.json')
        
        self.assertEqual(result, mock_creds)
        mock_auth.authenticate.assert_called_once()
    
    @patch('src.auth.google_auth.GoogleAuthenticator')
    def test_quick_auth_failure(self, mock_auth_class):
        """Test failed quick authentication."""
        mock_auth = Mock()
        mock_auth.authenticate.return_value = False
        mock_auth_class.return_value = mock_auth
        
        result = quick_auth('test_credentials.json')
        
        self.assertIsNone(result)
    
    @patch('builtins.input')
    @patch('builtins.print')
    @patch('src.auth.google_auth.GoogleAuthenticator')
    def test_setup_authentication_success(self, mock_auth_class, mock_print, mock_input):
        """Test successful authentication setup."""
        mock_input.side_effect = ['', '']  # Use default credentials path
        
        mock_auth = Mock()
        mock_auth.authenticate.return_value = True
        mock_auth.get_user_info.return_value = {'email': 'test@example.com'}
        mock_auth_class.return_value = mock_auth
        
        result = setup_authentication()
        
        self.assertTrue(result)
        mock_auth.authenticate.assert_called_once()
    
    @patch('builtins.input')
    @patch('builtins.print')
    @patch('src.auth.google_auth.GoogleAuthenticator')
    def test_setup_authentication_failure(self, mock_auth_class, mock_print, mock_input):
        """Test failed authentication setup."""
        mock_input.side_effect = ['test_credentials.json']
        
        mock_auth = Mock()
        mock_auth.authenticate.return_value = False
        mock_auth_class.return_value = mock_auth
        
        result = setup_authentication()
        
        self.assertFalse(result)


if __name__ == '__main__':
    unittest.main()
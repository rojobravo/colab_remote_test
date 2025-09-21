"""
Tests for Google Colab connection modules.

This module contains unit tests for the Colab client and connection utilities.
"""

import unittest
import os
import tempfile
import json
import time
from unittest.mock import Mock, patch, MagicMock

import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.connection.colab_client import ColabClient, ColabWebSocketClient
from src.connection.remote_utils import DataTransfer, ConnectionMonitor, create_colab_package, extract_colab_package
from src.auth.google_auth import GoogleAuthenticator


class TestColabClient(unittest.TestCase):
    """Test cases for ColabClient class."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.mock_authenticator = Mock(spec=GoogleAuthenticator)
        self.mock_authenticator.is_authenticated.return_value = True
        self.mock_authenticator.authenticate.return_value = True
        
        mock_credentials = Mock()
        mock_credentials.token = 'test_token'
        self.mock_authenticator.get_credentials.return_value = mock_credentials
    
    def test_init_with_authenticator(self):
        """Test initialization with authenticator."""
        client = ColabClient(self.mock_authenticator)
        self.assertEqual(client.authenticator, self.mock_authenticator)
        self.assertFalse(client.connected)
        self.assertIsNone(client.notebook_id)
    
    def test_init_without_authenticator(self):
        """Test initialization without authenticator."""
        with patch('src.connection.colab_client.GoogleAuthenticator'):
            client = ColabClient()
            self.assertIsNotNone(client.authenticator)
    
    @patch('requests.Session.get')
    def test_connect_success(self, mock_get):
        """Test successful connection."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_get.return_value = mock_response
        
        client = ColabClient(self.mock_authenticator)
        result = client.connect()
        
        self.assertTrue(result)
        self.assertTrue(client.connected)
    
    @patch('requests.Session.get')
    def test_connect_failure(self, mock_get):
        """Test failed connection."""
        mock_response = Mock()
        mock_response.status_code = 401
        mock_get.return_value = mock_response
        
        client = ColabClient(self.mock_authenticator)
        result = client.connect()
        
        self.assertFalse(result)
        self.assertFalse(client.connected)
    
    def test_connect_authentication_failure(self):
        """Test connection with authentication failure."""
        self.mock_authenticator.is_authenticated.return_value = False
        self.mock_authenticator.authenticate.return_value = False
        
        client = ColabClient(self.mock_authenticator)
        result = client.connect()
        
        self.assertFalse(result)
    
    @patch('requests.Session.get')
    def test_list_notebooks_success(self, mock_get):
        """Test successful notebook listing."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            'files': [
                {'id': '1', 'name': 'Notebook 1'},
                {'id': '2', 'name': 'Notebook 2'}
            ]
        }
        mock_get.return_value = mock_response
        
        client = ColabClient(self.mock_authenticator)
        client.connected = True
        
        notebooks = client.list_notebooks()
        
        self.assertEqual(len(notebooks), 2)
        self.assertEqual(notebooks[0]['name'], 'Notebook 1')
    
    def test_list_notebooks_not_connected(self):
        """Test notebook listing when not connected."""
        client = ColabClient(self.mock_authenticator)
        client.connected = False
        
        notebooks = client.list_notebooks()
        
        self.assertEqual(notebooks, [])
    
    @patch('requests.Session.post')
    def test_create_notebook_success(self, mock_post):
        """Test successful notebook creation."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {'id': 'new_notebook_id'}
        mock_post.return_value = mock_response
        
        client = ColabClient(self.mock_authenticator)
        client.connected = True
        
        notebook_id = client.create_notebook('Test Notebook', 'print("Hello")')
        
        self.assertEqual(notebook_id, 'new_notebook_id')
        mock_post.assert_called_once()
    
    def test_create_notebook_not_connected(self):
        """Test notebook creation when not connected."""
        client = ColabClient(self.mock_authenticator)
        client.connected = False
        
        notebook_id = client.create_notebook('Test Notebook')
        
        self.assertIsNone(notebook_id)
    
    @patch('requests.Session.get')
    def test_open_notebook_success(self, mock_get):
        """Test successful notebook opening."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            'id': 'test_notebook_id',
            'name': 'Test Notebook'
        }
        mock_get.return_value = mock_response
        
        client = ColabClient(self.mock_authenticator)
        result = client.open_notebook('test_notebook_id')
        
        self.assertTrue(result)
        self.assertEqual(client.notebook_id, 'test_notebook_id')
    
    def test_execute_cell_no_notebook(self):
        """Test cell execution without open notebook."""
        client = ColabClient(self.mock_authenticator)
        result = client.execute_cell('print("Hello")')
        
        self.assertIn('error', result)
        self.assertEqual(result['error'], 'No notebook opened')
    
    def test_execute_cell_with_notebook(self):
        """Test cell execution with open notebook."""
        client = ColabClient(self.mock_authenticator)
        client.notebook_id = 'test_notebook_id'
        
        result = client.execute_cell('print("Hello World")')
        
        self.assertEqual(result['cell_type'], 'code')
        self.assertEqual(result['source'], 'print("Hello World")')
        self.assertIn('outputs', result)
    
    def test_disconnect(self):
        """Test disconnection."""
        client = ColabClient(self.mock_authenticator)
        client.connected = True
        client.notebook_id = 'test_id'
        client.runtime_id = 'runtime_id'
        
        client.disconnect()
        
        self.assertFalse(client.connected)
        self.assertIsNone(client.notebook_id)
        self.assertIsNone(client.runtime_id)


class TestDataTransfer(unittest.TestCase):
    """Test cases for DataTransfer class."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.mock_client = Mock()
        self.mock_client.session = Mock()
        self.transfer = DataTransfer(self.mock_client)
        
        self.temp_dir = tempfile.mkdtemp()
        self.test_file = os.path.join(self.temp_dir, 'test.txt')
        with open(self.test_file, 'w') as f:
            f.write('Test content')
    
    def tearDown(self):
        """Clean up test fixtures."""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def test_upload_file_success(self):
        """Test successful file upload."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {'id': 'uploaded_file_id'}
        self.mock_client.session.post.return_value = mock_response
        
        result = self.transfer.upload_file(self.test_file)
        
        self.assertTrue(result)
        self.mock_client.session.post.assert_called_once()
    
    def test_upload_file_not_found(self):
        """Test upload of non-existent file."""
        result = self.transfer.upload_file('/non/existent/file.txt')
        
        self.assertFalse(result)
    
    def test_download_file_success(self):
        """Test successful file download."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.content = b'Downloaded content'
        self.mock_client.session.get.return_value = mock_response
        
        download_path = os.path.join(self.temp_dir, 'downloaded.txt')
        result = self.transfer.download_file('test_file_id', download_path)
        
        self.assertTrue(result)
        self.assertTrue(os.path.exists(download_path))
        
        with open(download_path, 'rb') as f:
            content = f.read()
        self.assertEqual(content, b'Downloaded content')
    
    def test_download_file_failure(self):
        """Test failed file download."""
        mock_response = Mock()
        mock_response.status_code = 404
        self.mock_client.session.get.return_value = mock_response
        
        download_path = os.path.join(self.temp_dir, 'failed_download.txt')
        result = self.transfer.download_file('invalid_file_id', download_path)
        
        self.assertFalse(result)
        self.assertFalse(os.path.exists(download_path))
    
    def test_upload_directory_success(self):
        """Test successful directory upload."""
        # Create test directory structure
        test_dir = os.path.join(self.temp_dir, 'test_upload_dir')
        os.makedirs(test_dir)
        
        test_file1 = os.path.join(test_dir, 'file1.txt')
        with open(test_file1, 'w') as f:
            f.write('Content 1')
        
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {'id': 'folder_id'}
        self.mock_client.session.post.return_value = mock_response
        
        result = self.transfer.upload_directory(test_dir)
        
        self.assertEqual(result, 'folder_id')
    
    def test_upload_directory_not_found(self):
        """Test upload of non-existent directory."""
        result = self.transfer.upload_directory('/non/existent/directory')
        
        self.assertIsNone(result)


class TestConnectionMonitor(unittest.TestCase):
    """Test cases for ConnectionMonitor class."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.mock_client = Mock()
        self.mock_client.session = Mock()
        self.mock_client.authenticator = Mock()
        self.mock_client.authenticator.is_authenticated.return_value = True
        self.mock_client.notebook_id = 'test_notebook_id'
        
        self.monitor = ConnectionMonitor(self.mock_client)
    
    def test_check_connection_health_success(self):
        """Test successful connection health check."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.elapsed.total_seconds.return_value = 0.1
        self.mock_client.session.get.return_value = mock_response
        
        health = self.monitor.check_connection_health()
        
        self.assertTrue(health['connected'])
        self.assertTrue(health['authenticated'])
        self.assertTrue(health['notebook_open'])
        self.assertEqual(health['status'], 'healthy')
        self.assertEqual(health['response_time'], 0.1)
    
    def test_check_connection_health_failure(self):
        """Test failed connection health check."""
        self.mock_client.session.get.side_effect = Exception('Connection failed')
        
        health = self.monitor.check_connection_health()
        
        self.assertFalse(health['connected'])
        self.assertFalse(health['authenticated'])
        self.assertFalse(health['notebook_open'])
        self.assertEqual(health['status'], 'error')
        self.assertIn('error', health)
    
    def test_get_connection_stats_no_data(self):
        """Test getting stats with no monitoring data."""
        stats = self.monitor.get_connection_stats()
        
        self.assertTrue(stats['no_data'])
    
    def test_get_connection_stats_with_data(self):
        """Test getting stats with monitoring data."""
        # Add some mock data
        self.monitor.connection_history = [
            {
                'timestamp': time.time(),
                'status': {'connected': True, 'response_time': 0.1}
            },
            {
                'timestamp': time.time(),
                'status': {'connected': True, 'response_time': 0.2}
            },
            {
                'timestamp': time.time(),
                'status': {'connected': False, 'response_time': 0}
            }
        ]
        
        stats = self.monitor.get_connection_stats()
        
        self.assertAlmostEqual(stats['uptime_percentage'], 66.67, places=1)
        self.assertEqual(stats['total_checks'], 3)
        self.assertAlmostEqual(stats['avg_response_time'], 0.15, places=2)


class TestUtilityFunctions(unittest.TestCase):
    """Test cases for utility functions."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.temp_dir = tempfile.mkdtemp()
    
    def tearDown(self):
        """Clean up test fixtures."""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def test_create_colab_package(self):
        """Test creating a Colab package."""
        # Create test files
        test_files = []
        for i in range(3):
            file_path = os.path.join(self.temp_dir, f'test{i}.txt')
            with open(file_path, 'w') as f:
                f.write(f'Content {i}')
            test_files.append(file_path)
        
        package_path = os.path.join(self.temp_dir, 'test_package.zip')
        result = create_colab_package(test_files, package_path)
        
        self.assertEqual(result, package_path)
        self.assertTrue(os.path.exists(package_path))
    
    def test_create_colab_package_with_missing_files(self):
        """Test creating package with some missing files."""
        existing_file = os.path.join(self.temp_dir, 'existing.txt')
        with open(existing_file, 'w') as f:
            f.write('Existing content')
        
        test_files = [existing_file, '/non/existent/file.txt']
        package_path = os.path.join(self.temp_dir, 'test_package.zip')
        
        result = create_colab_package(test_files, package_path)
        
        self.assertEqual(result, package_path)
        self.assertTrue(os.path.exists(package_path))
    
    def test_extract_colab_package(self):
        """Test extracting a Colab package."""
        # Create a test package
        test_files = []
        for i in range(2):
            file_path = os.path.join(self.temp_dir, f'original{i}.txt')
            with open(file_path, 'w') as f:
                f.write(f'Original content {i}')
            test_files.append(file_path)
        
        package_path = os.path.join(self.temp_dir, 'test_extract.zip')
        create_colab_package(test_files, package_path)
        
        # Extract to new directory
        extract_dir = os.path.join(self.temp_dir, 'extracted')
        result = extract_colab_package(package_path, extract_dir)
        
        self.assertTrue(result)
        self.assertTrue(os.path.exists(extract_dir))
        
        # Check extracted files
        for i in range(2):
            extracted_file = os.path.join(extract_dir, f'original{i}.txt')
            self.assertTrue(os.path.exists(extracted_file))
            
            with open(extracted_file, 'r') as f:
                content = f.read()
            self.assertEqual(content, f'Original content {i}')
    
    def test_extract_colab_package_invalid_file(self):
        """Test extracting invalid package."""
        invalid_package = os.path.join(self.temp_dir, 'invalid.zip')
        extract_dir = os.path.join(self.temp_dir, 'extract_fail')
        
        result = extract_colab_package(invalid_package, extract_dir)
        
        self.assertFalse(result)


class TestColabWebSocketClient(unittest.TestCase):
    """Test cases for ColabWebSocketClient class."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.mock_colab_client = Mock()
        self.mock_colab_client.authenticator = Mock()
        
        mock_credentials = Mock()
        mock_credentials.token = 'test_token'
        self.mock_colab_client.authenticator.get_credentials.return_value = mock_credentials
        
        self.ws_client = ColabWebSocketClient(self.mock_colab_client)
    
    def test_init(self):
        """Test WebSocket client initialization."""
        self.assertEqual(self.ws_client.colab_client, self.mock_colab_client)
        self.assertIsNone(self.ws_client.websocket)
        self.assertEqual(self.ws_client.message_handlers, [])
    
    def test_add_message_handler(self):
        """Test adding message handler."""
        handler = Mock()
        self.ws_client.add_message_handler(handler)
        
        self.assertIn(handler, self.ws_client.message_handlers)
    
    @patch('websockets.connect')
    async def test_connect_success(self, mock_connect):
        """Test successful WebSocket connection."""
        mock_websocket = Mock()
        mock_connect.return_value = mock_websocket
        
        result = await self.ws_client.connect('test_notebook_id')
        
        self.assertTrue(result)
        self.assertEqual(self.ws_client.websocket, mock_websocket)
    
    @patch('websockets.connect')
    async def test_connect_failure(self, mock_connect):
        """Test failed WebSocket connection."""
        mock_connect.side_effect = Exception('Connection failed')
        
        result = await self.ws_client.connect('test_notebook_id')
        
        self.assertFalse(result)
        self.assertIsNone(self.ws_client.websocket)


if __name__ == '__main__':
    unittest.main()
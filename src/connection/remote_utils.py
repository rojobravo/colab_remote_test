"""
Remote utilities for Google Colab connections.

This module provides utility functions for managing remote connections,
data transfer, and common operations with Google Colab.
"""

import os
import io
import json
import logging
import zipfile
from typing import Optional, Dict, Any, List, Union, BinaryIO
from pathlib import Path
import mimetypes

logger = logging.getLogger(__name__)


class DataTransfer:
    """Handle data transfer between local environment and Colab."""
    
    def __init__(self, colab_client):
        """
        Initialize data transfer utility.
        
        Args:
            colab_client: Authenticated Colab client
        """
        self.colab_client = colab_client
    
    def upload_file(self, local_path: str, remote_path: Optional[str] = None) -> bool:
        """
        Upload a file to Colab environment.
        
        Args:
            local_path: Path to local file
            remote_path: Optional remote path (defaults to same name)
            
        Returns:
            True if upload successful
        """
        try:
            if not os.path.exists(local_path):
                logger.error(f"Local file not found: {local_path}")
                return False
            
            remote_path = remote_path or os.path.basename(local_path)
            
            # Read file content
            with open(local_path, 'rb') as f:
                content = f.read()
            
            # Determine MIME type
            mime_type, _ = mimetypes.guess_type(local_path)
            mime_type = mime_type or 'application/octet-stream'
            
            # Create file metadata
            file_metadata = {
                'name': remote_path,
                'mimeType': mime_type
            }
            
            # Upload to Google Drive (accessible from Colab)
            response = self.colab_client.session.post(
                'https://www.googleapis.com/upload/drive/v3/files',
                params={'uploadType': 'multipart'},
                files={
                    'metadata': (None, json.dumps(file_metadata), 'application/json'),
                    'media': (None, content, mime_type)
                }
            )
            
            if response.status_code == 200:
                file_data = response.json()
                logger.info(f"Uploaded file: {local_path} -> {remote_path} (ID: {file_data['id']})")
                return True
            else:
                logger.error(f"Upload failed: {response.status_code}")
                return False
                
        except Exception as e:
            logger.error(f"Error uploading file: {e}")
            return False
    
    def download_file(self, file_id: str, local_path: str) -> bool:
        """
        Download a file from Colab environment.
        
        Args:
            file_id: Google Drive file ID
            local_path: Local path to save file
            
        Returns:
            True if download successful
        """
        try:
            response = self.colab_client.session.get(
                f'https://www.googleapis.com/drive/v3/files/{file_id}',
                params={'alt': 'media'}
            )
            
            if response.status_code == 200:
                # Create directory if it doesn't exist
                os.makedirs(os.path.dirname(local_path), exist_ok=True)
                
                with open(local_path, 'wb') as f:
                    f.write(response.content)
                
                logger.info(f"Downloaded file: {file_id} -> {local_path}")
                return True
            else:
                logger.error(f"Download failed: {response.status_code}")
                return False
                
        except Exception as e:
            logger.error(f"Error downloading file: {e}")
            return False
    
    def upload_directory(self, local_dir: str, remote_parent_id: Optional[str] = None) -> Optional[str]:
        """
        Upload a directory to Colab environment.
        
        Args:
            local_dir: Path to local directory
            remote_parent_id: Parent folder ID in Google Drive
            
        Returns:
            Remote folder ID if successful
        """
        try:
            if not os.path.isdir(local_dir):
                logger.error(f"Local directory not found: {local_dir}")
                return None
            
            # Create remote folder
            folder_name = os.path.basename(local_dir)
            folder_metadata = {
                'name': folder_name,
                'mimeType': 'application/vnd.google-apps.folder'
            }
            
            if remote_parent_id:
                folder_metadata['parents'] = [remote_parent_id]
            
            response = self.colab_client.session.post(
                'https://www.googleapis.com/drive/v3/files',
                json=folder_metadata
            )
            
            if response.status_code == 200:
                folder_data = response.json()
                folder_id = folder_data['id']
                
                # Upload files in directory
                for root, dirs, files in os.walk(local_dir):
                    for file in files:
                        local_file_path = os.path.join(root, file)
                        relative_path = os.path.relpath(local_file_path, local_dir)
                        
                        # Create subdirectories if needed
                        if os.path.dirname(relative_path):
                            # This is a simplified version - full implementation
                            # would handle nested directory creation
                            pass
                        
                        self.upload_file(local_file_path)
                
                logger.info(f"Uploaded directory: {local_dir} -> {folder_name} (ID: {folder_id})")
                return folder_id
            else:
                logger.error(f"Failed to create remote folder: {response.status_code}")
                return None
                
        except Exception as e:
            logger.error(f"Error uploading directory: {e}")
            return None


class ConnectionMonitor:
    """Monitor and manage Colab connection health."""
    
    def __init__(self, colab_client):
        """
        Initialize connection monitor.
        
        Args:
            colab_client: Colab client to monitor
        """
        self.colab_client = colab_client
        self.connection_history: List[Dict[str, Any]] = []
        self.monitoring = False
    
    def start_monitoring(self, interval: int = 30) -> None:
        """
        Start monitoring connection health.
        
        Args:
            interval: Check interval in seconds
        """
        import threading
        import time
        
        def monitor_loop():
            while self.monitoring:
                status = self.check_connection_health()
                self.connection_history.append({
                    'timestamp': time.time(),
                    'status': status
                })
                
                # Keep only last 100 records
                if len(self.connection_history) > 100:
                    self.connection_history = self.connection_history[-100:]
                
                time.sleep(interval)
        
        self.monitoring = True
        monitor_thread = threading.Thread(target=monitor_loop, daemon=True)
        monitor_thread.start()
        logger.info("Connection monitoring started")
    
    def stop_monitoring(self) -> None:
        """Stop connection monitoring."""
        self.monitoring = False
        logger.info("Connection monitoring stopped")
    
    def check_connection_health(self) -> Dict[str, Any]:
        """
        Check current connection health.
        
        Returns:
            Dictionary with connection status information
        """
        try:
            # Test basic connectivity
            response = self.colab_client.session.get(
                'https://colab.research.google.com/api/ping',
                timeout=10
            )
            
            health_status = {
                'connected': response.status_code == 200,
                'response_time': response.elapsed.total_seconds(),
                'authenticated': self.colab_client.authenticator.is_authenticated(),
                'notebook_open': self.colab_client.notebook_id is not None
            }
            
            if health_status['connected']:
                health_status['status'] = 'healthy'
            else:
                health_status['status'] = 'unhealthy'
            
            return health_status
            
        except Exception as e:
            return {
                'connected': False,
                'authenticated': False,
                'notebook_open': False,
                'status': 'error',
                'error': str(e)
            }
    
    def get_connection_stats(self) -> Dict[str, Any]:
        """
        Get connection statistics.
        
        Returns:
            Dictionary with connection statistics
        """
        if not self.connection_history:
            return {'no_data': True}
        
        connected_count = sum(1 for record in self.connection_history if record['status']['connected'])
        total_count = len(self.connection_history)
        
        response_times = [
            record['status'].get('response_time', 0) 
            for record in self.connection_history 
            if record['status']['connected']
        ]
        
        return {
            'uptime_percentage': (connected_count / total_count) * 100,
            'total_checks': total_count,
            'avg_response_time': sum(response_times) / len(response_times) if response_times else 0,
            'max_response_time': max(response_times) if response_times else 0,
            'min_response_time': min(response_times) if response_times else 0
        }


def create_colab_package(files: List[str], package_name: str = "colab_package.zip") -> str:
    """
    Create a package of files for easy upload to Colab.
    
    Args:
        files: List of file paths to include
        package_name: Name of the output package
        
    Returns:
        Path to created package
    """
    try:
        with zipfile.ZipFile(package_name, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for file_path in files:
                if os.path.exists(file_path):
                    arcname = os.path.basename(file_path)
                    zipf.write(file_path, arcname)
                    logger.info(f"Added to package: {file_path}")
                else:
                    logger.warning(f"File not found, skipping: {file_path}")
        
        logger.info(f"Created package: {package_name}")
        return package_name
        
    except Exception as e:
        logger.error(f"Error creating package: {e}")
        raise


def extract_colab_package(package_path: str, extract_dir: str = ".") -> bool:
    """
    Extract a Colab package.
    
    Args:
        package_path: Path to package file
        extract_dir: Directory to extract to
        
    Returns:
        True if extraction successful
    """
    try:
        with zipfile.ZipFile(package_path, 'r') as zipf:
            zipf.extractall(extract_dir)
        
        logger.info(f"Extracted package: {package_path} -> {extract_dir}")
        return True
        
    except Exception as e:
        logger.error(f"Error extracting package: {e}")
        return False


def get_colab_runtime_info() -> Dict[str, Any]:
    """
    Get information about the Colab runtime environment.
    
    Returns:
        Dictionary with runtime information
    """
    try:
        import platform
        import sys
        
        info = {
            'python_version': sys.version,
            'platform': platform.platform(),
            'processor': platform.processor(),
            'python_executable': sys.executable,
            'current_directory': os.getcwd()
        }
        
        # Check if running in Colab
        try:
            import google.colab
            info['in_colab'] = True
            info['colab_version'] = google.colab.__version__
        except ImportError:
            info['in_colab'] = False
        
        return info
        
    except Exception as e:
        logger.error(f"Error getting runtime info: {e}")
        return {'error': str(e)}
"""
Google Colab client for remote connections.

This module provides a client interface for connecting to and interacting
with Google Colab notebooks from remote environments.
"""

import json
import logging
import asyncio
import websockets
from typing import Optional, Dict, Any, List, Callable
from datetime import datetime
import requests

from ..auth.google_auth import GoogleAuthenticator

logger = logging.getLogger(__name__)


class ColabClient:
    """Client for connecting to Google Colab notebooks remotely."""
    
    def __init__(self, authenticator: Optional[GoogleAuthenticator] = None):
        """
        Initialize the Colab client.
        
        Args:
            authenticator: Google authenticator instance
        """
        self.authenticator = authenticator or GoogleAuthenticator()
        self.session = requests.Session()
        self.connected = False
        self.notebook_id: Optional[str] = None
        self.runtime_id: Optional[str] = None
        
    def connect(self) -> bool:
        """
        Establish connection to Google Colab.
        
        Returns:
            True if connection successful
        """
        try:
            # Authenticate first
            if not self.authenticator.is_authenticated():
                if not self.authenticator.authenticate():
                    logger.error("Authentication failed")
                    return False
            
            # Set up session headers
            credentials = self.authenticator.get_credentials()
            self.session.headers.update({
                'Authorization': f'Bearer {credentials.token}',
                'Content-Type': 'application/json'
            })
            
            # Test connection
            response = self.session.get('https://colab.research.google.com/')
            if response.status_code == 200:
                self.connected = True
                logger.info("Successfully connected to Google Colab")
                return True
            else:
                logger.error(f"Failed to connect to Colab: {response.status_code}")
                return False
                
        except Exception as e:
            logger.error(f"Connection failed: {e}")
            return False
    
    def list_notebooks(self) -> List[Dict[str, Any]]:
        """
        List available Colab notebooks.
        
        Returns:
            List of notebook information dictionaries
        """
        if not self.connected:
            logger.error("Not connected to Colab")
            return []
        
        try:
            # This is a simplified version - actual implementation would
            # use the proper Colab API endpoints
            response = self.session.get(
                'https://www.googleapis.com/drive/v3/files',
                params={
                    'q': "mimeType='application/vnd.google.colaboratory'",
                    'fields': 'files(id,name,modifiedTime,webViewLink)'
                }
            )
            
            if response.status_code == 200:
                data = response.json()
                return data.get('files', [])
            else:
                logger.error(f"Failed to list notebooks: {response.status_code}")
                return []
                
        except Exception as e:
            logger.error(f"Error listing notebooks: {e}")
            return []
    
    def create_notebook(self, name: str, content: Optional[str] = None) -> Optional[str]:
        """
        Create a new Colab notebook.
        
        Args:
            name: Name for the new notebook
            content: Optional initial content
            
        Returns:
            Notebook ID if successful, None otherwise
        """
        if not self.connected:
            logger.error("Not connected to Colab")
            return None
        
        try:
            # Default notebook structure
            notebook_content = {
                "cells": [
                    {
                        "cell_type": "code",
                        "source": [content or "# Welcome to your new Colab notebook!"],
                        "metadata": {},
                        "execution_count": None,
                        "outputs": []
                    }
                ],
                "metadata": {
                    "colab": {
                        "name": name
                    },
                    "kernelspec": {
                        "display_name": "Python 3",
                        "name": "python3"
                    }
                },
                "nbformat": 4,
                "nbformat_minor": 0
            }
            
            # Create file metadata
            file_metadata = {
                'name': f"{name}.ipynb",
                'mimeType': 'application/vnd.google.colaboratory',
                'parents': []  # Root directory
            }
            
            # Upload to Google Drive
            response = self.session.post(
                'https://www.googleapis.com/upload/drive/v3/files',
                params={'uploadType': 'multipart'},
                files={
                    'metadata': (None, json.dumps(file_metadata), 'application/json'),
                    'media': (None, json.dumps(notebook_content), 'application/json')
                }
            )
            
            if response.status_code == 200:
                notebook_data = response.json()
                notebook_id = notebook_data['id']
                logger.info(f"Created notebook: {name} (ID: {notebook_id})")
                return notebook_id
            else:
                logger.error(f"Failed to create notebook: {response.status_code}")
                return None
                
        except Exception as e:
            logger.error(f"Error creating notebook: {e}")
            return None
    
    def open_notebook(self, notebook_id: str) -> bool:
        """
        Open a specific notebook for interaction.
        
        Args:
            notebook_id: ID of the notebook to open
            
        Returns:
            True if successful
        """
        try:
            # Get notebook information
            response = self.session.get(
                f'https://www.googleapis.com/drive/v3/files/{notebook_id}',
                params={'fields': 'id,name,webViewLink'}
            )
            
            if response.status_code == 200:
                self.notebook_id = notebook_id
                notebook_info = response.json()
                logger.info(f"Opened notebook: {notebook_info['name']}")
                return True
            else:
                logger.error(f"Failed to open notebook: {response.status_code}")
                return False
                
        except Exception as e:
            logger.error(f"Error opening notebook: {e}")
            return False
    
    def execute_cell(self, code: str, cell_type: str = "code") -> Dict[str, Any]:
        """
        Execute code in the current notebook.
        
        Args:
            code: Code to execute
            cell_type: Type of cell (code, markdown, etc.)
            
        Returns:
            Execution result dictionary
        """
        if not self.notebook_id:
            return {"error": "No notebook opened"}
        
        try:
            # This is a simplified simulation of code execution
            # In a real implementation, this would use the Colab kernel API
            
            execution_result = {
                "cell_type": cell_type,
                "source": code,
                "execution_count": 1,
                "outputs": [],
                "timestamp": datetime.now().isoformat()
            }
            
            if cell_type == "code":
                # Simulate code execution
                if "print(" in code:
                    # Extract print statements for simulation
                    import re
                    prints = re.findall(r'print\((.*?)\)', code)
                    for print_content in prints:
                        execution_result["outputs"].append({
                            "output_type": "stream",
                            "name": "stdout",
                            "text": [eval(print_content) if print_content.startswith('"') or print_content.startswith("'") else print_content]
                        })
                
                execution_result["status"] = "completed"
            
            logger.info(f"Executed cell in notebook {self.notebook_id}")
            return execution_result
            
        except Exception as e:
            logger.error(f"Error executing cell: {e}")
            return {"error": str(e)}
    
    def get_notebook_content(self) -> Optional[Dict[str, Any]]:
        """
        Get the content of the current notebook.
        
        Returns:
            Notebook content dictionary or None if error
        """
        if not self.notebook_id:
            logger.error("No notebook opened")
            return None
        
        try:
            response = self.session.get(
                f'https://www.googleapis.com/drive/v3/files/{self.notebook_id}',
                params={'alt': 'media'}
            )
            
            if response.status_code == 200:
                return response.json()
            else:
                logger.error(f"Failed to get notebook content: {response.status_code}")
                return None
                
        except Exception as e:
            logger.error(f"Error getting notebook content: {e}")
            return None
    
    def save_notebook(self, content: Dict[str, Any]) -> bool:
        """
        Save notebook content.
        
        Args:
            content: Notebook content to save
            
        Returns:
            True if successful
        """
        if not self.notebook_id:
            logger.error("No notebook opened")
            return False
        
        try:
            response = self.session.patch(
                f'https://www.googleapis.com/upload/drive/v3/files/{self.notebook_id}',
                params={'uploadType': 'media'},
                data=json.dumps(content),
                headers={'Content-Type': 'application/json'}
            )
            
            if response.status_code == 200:
                logger.info(f"Saved notebook {self.notebook_id}")
                return True
            else:
                logger.error(f"Failed to save notebook: {response.status_code}")
                return False
                
        except Exception as e:
            logger.error(f"Error saving notebook: {e}")
            return False
    
    def disconnect(self) -> None:
        """Disconnect from Colab."""
        self.connected = False
        self.notebook_id = None
        self.runtime_id = None
        self.session.close()
        logger.info("Disconnected from Google Colab")


class ColabWebSocketClient:
    """WebSocket client for real-time Colab communication."""
    
    def __init__(self, colab_client: ColabClient):
        """
        Initialize WebSocket client.
        
        Args:
            colab_client: Authenticated Colab client
        """
        self.colab_client = colab_client
        self.websocket = None
        self.message_handlers: List[Callable] = []
    
    async def connect(self, notebook_id: str) -> bool:
        """
        Connect to notebook WebSocket.
        
        Args:
            notebook_id: ID of the notebook to connect to
            
        Returns:
            True if connection successful
        """
        try:
            # In a real implementation, this would connect to the actual
            # Colab WebSocket endpoint for the specific notebook
            ws_url = f"wss://colab.research.google.com/ws/{notebook_id}"
            
            credentials = self.colab_client.authenticator.get_credentials()
            headers = {
                'Authorization': f'Bearer {credentials.token}'
            }
            
            self.websocket = await websockets.connect(ws_url, extra_headers=headers)
            logger.info(f"Connected to notebook WebSocket: {notebook_id}")
            return True
            
        except Exception as e:
            logger.error(f"WebSocket connection failed: {e}")
            return False
    
    async def send_message(self, message: Dict[str, Any]) -> None:
        """
        Send message through WebSocket.
        
        Args:
            message: Message to send
        """
        if self.websocket:
            await self.websocket.send(json.dumps(message))
    
    async def listen(self) -> None:
        """Listen for WebSocket messages."""
        if not self.websocket:
            return
        
        try:
            async for message in self.websocket:
                data = json.loads(message)
                for handler in self.message_handlers:
                    handler(data)
        except Exception as e:
            logger.error(f"WebSocket listening error: {e}")
    
    def add_message_handler(self, handler: Callable) -> None:
        """
        Add message handler.
        
        Args:
            handler: Function to handle incoming messages
        """
        self.message_handlers.append(handler)
    
    async def disconnect(self) -> None:
        """Disconnect WebSocket."""
        if self.websocket:
            await self.websocket.close()
            self.websocket = None
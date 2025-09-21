"""
Basic connection example for Google Colab remote access.

This module demonstrates how to establish a basic connection to Google Colab
and perform simple operations.
"""

import logging
import sys
import os

# Add src to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from src.auth.google_auth import GoogleAuthenticator
from src.connection.colab_client import ColabClient
from src.connection.remote_utils import DataTransfer, ConnectionMonitor

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def basic_connection_example():
    """Demonstrate basic connection to Google Colab."""
    
    print("=== Google Colab Remote Connection Example ===\n")
    
    # Step 1: Authentication
    print("1. Setting up authentication...")
    authenticator = GoogleAuthenticator()
    
    if not authenticator.authenticate():
        print("❌ Authentication failed!")
        return False
    
    print("✅ Authentication successful!")
    
    # Get user info
    user_info = authenticator.get_user_info()
    if user_info:
        print(f"   Logged in as: {user_info.get('email', 'Unknown')}")
    
    # Step 2: Connect to Colab
    print("\n2. Connecting to Google Colab...")
    client = ColabClient(authenticator)
    
    if not client.connect():
        print("❌ Connection to Colab failed!")
        return False
    
    print("✅ Connected to Google Colab!")
    
    # Step 3: List existing notebooks
    print("\n3. Listing existing notebooks...")
    notebooks = client.list_notebooks()
    
    if notebooks:
        print(f"   Found {len(notebooks)} notebooks:")
        for i, notebook in enumerate(notebooks[:5]):  # Show first 5
            print(f"   {i+1}. {notebook['name']} (ID: {notebook['id']})")
        if len(notebooks) > 5:
            print(f"   ... and {len(notebooks) - 5} more")
    else:
        print("   No notebooks found or unable to list notebooks")
    
    # Step 4: Create a test notebook
    print("\n4. Creating a test notebook...")
    test_notebook_id = client.create_notebook(
        "Remote Connection Test",
        "print('Hello from remote connection!')\nprint('This notebook was created remotely!')"
    )
    
    if test_notebook_id:
        print(f"✅ Created test notebook with ID: {test_notebook_id}")
    else:
        print("❌ Failed to create test notebook")
    
    # Step 5: Open and interact with notebook
    if test_notebook_id:
        print("\n5. Opening and executing code in test notebook...")
        
        if client.open_notebook(test_notebook_id):
            print("✅ Opened test notebook")
            
            # Execute some test code
            result = client.execute_cell("print('Remote execution successful!')")
            if result.get('status') == 'completed':
                print("✅ Code execution successful!")
                if result.get('outputs'):
                    print("   Output:", result['outputs'])
            else:
                print("❌ Code execution failed")
        else:
            print("❌ Failed to open test notebook")
    
    # Step 6: Test data transfer
    print("\n6. Testing data transfer capabilities...")
    transfer = DataTransfer(client)
    
    # Create a test file
    test_file = "test_data.txt"
    with open(test_file, 'w') as f:
        f.write("This is test data for remote upload!\nCreated by the connection example.")
    
    if transfer.upload_file(test_file):
        print(f"✅ Successfully uploaded {test_file}")
        os.remove(test_file)  # Clean up local file
    else:
        print(f"❌ Failed to upload {test_file}")
    
    # Step 7: Monitor connection
    print("\n7. Testing connection monitoring...")
    monitor = ConnectionMonitor(client)
    
    health = monitor.check_connection_health()
    print(f"   Connection status: {health['status']}")
    print(f"   Connected: {health['connected']}")
    print(f"   Authenticated: {health['authenticated']}")
    
    if health.get('response_time'):
        print(f"   Response time: {health['response_time']:.2f}s")
    
    # Step 8: Cleanup and disconnect
    print("\n8. Cleaning up and disconnecting...")
    client.disconnect()
    print("✅ Disconnected from Google Colab")
    
    print("\n🎉 Basic connection example completed successfully!")
    return True


def interactive_notebook_session():
    """Interactive session for working with Colab notebooks."""
    
    print("=== Interactive Colab Notebook Session ===\n")
    
    # Set up client
    authenticator = GoogleAuthenticator()
    if not authenticator.authenticate():
        print("Authentication failed!")
        return
    
    client = ColabClient(authenticator)
    if not client.connect():
        print("Connection failed!")
        return
    
    print("Connected! Available commands:")
    print("  list - List notebooks")
    print("  create <name> - Create new notebook")
    print("  open <id> - Open notebook by ID")
    print("  execute <code> - Execute code in current notebook")
    print("  content - Show current notebook content")
    print("  quit - Exit session")
    
    current_notebook = None
    
    while True:
        try:
            command = input("\n> ").strip()
            
            if command == "quit":
                break
            elif command == "list":
                notebooks = client.list_notebooks()
                for i, nb in enumerate(notebooks):
                    print(f"{i+1}. {nb['name']} (ID: {nb['id']})")
            
            elif command.startswith("create "):
                name = command[7:]
                nb_id = client.create_notebook(name)
                if nb_id:
                    print(f"Created notebook: {nb_id}")
                    current_notebook = nb_id
            
            elif command.startswith("open "):
                nb_id = command[5:]
                if client.open_notebook(nb_id):
                    print(f"Opened notebook: {nb_id}")
                    current_notebook = nb_id
            
            elif command.startswith("execute "):
                if not current_notebook:
                    print("No notebook open!")
                    continue
                
                code = command[8:]
                result = client.execute_cell(code)
                print("Execution result:", result)
            
            elif command == "content":
                if not current_notebook:
                    print("No notebook open!")
                    continue
                
                content = client.get_notebook_content()
                if content:
                    print("Notebook content:", content)
            
            else:
                print("Unknown command!")
        
        except KeyboardInterrupt:
            break
        except Exception as e:
            print(f"Error: {e}")
    
    client.disconnect()
    print("Session ended.")


def connection_stress_test():
    """Stress test the connection to identify potential issues."""
    
    print("=== Connection Stress Test ===\n")
    
    authenticator = GoogleAuthenticator()
    if not authenticator.authenticate():
        print("Authentication failed!")
        return
    
    client = ColabClient(authenticator)
    if not client.connect():
        print("Connection failed!")
        return
    
    monitor = ConnectionMonitor(client)
    
    print("Starting connection monitoring...")
    monitor.start_monitoring(interval=5)  # Check every 5 seconds
    
    try:
        import time
        
        # Run for 1 minute
        for i in range(12):  # 12 * 5 seconds = 1 minute
            print(f"Test iteration {i+1}/12...")
            
            # Perform various operations
            notebooks = client.list_notebooks()
            print(f"  Listed {len(notebooks)} notebooks")
            
            # Test code execution if we have a notebook
            if notebooks:
                if client.open_notebook(notebooks[0]['id']):
                    result = client.execute_cell("print('Stress test iteration')")
                    print(f"  Code execution: {'✅' if result.get('status') == 'completed' else '❌'}")
            
            time.sleep(5)
        
        monitor.stop_monitoring()
        
        # Show statistics
        stats = monitor.get_connection_stats()
        print("\n=== Connection Statistics ===")
        print(f"Uptime: {stats.get('uptime_percentage', 0):.1f}%")
        print(f"Average response time: {stats.get('avg_response_time', 0):.2f}s")
        print(f"Max response time: {stats.get('max_response_time', 0):.2f}s")
        
    except KeyboardInterrupt:
        print("\nStress test interrupted")
        monitor.stop_monitoring()
    
    client.disconnect()
    print("Stress test completed.")


if __name__ == "__main__":
    print("Google Colab Remote Connection Examples\n")
    print("Available examples:")
    print("1. Basic connection example")
    print("2. Interactive notebook session")
    print("3. Connection stress test")
    
    choice = input("\nSelect example (1-3): ").strip()
    
    if choice == "1":
        basic_connection_example()
    elif choice == "2":
        interactive_notebook_session()
    elif choice == "3":
        connection_stress_test()
    else:
        print("Invalid choice. Running basic example...")
        basic_connection_example()
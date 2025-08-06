#!/usr/bin/env python3

"""
Test script to isolate Azure OpenAI client initialization issue
"""

import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

def test_openai_import():
    """Test OpenAI import"""
    try:
        from openai import AzureOpenAI
        print("✅ Successfully imported AzureOpenAI")
        return True
    except Exception as e:
        print(f"❌ Failed to import AzureOpenAI: {e}")
        return False

def test_minimal_client():
    """Test minimal Azure OpenAI client creation"""
    try:
        from openai import AzureOpenAI
        
        # Get credentials from environment
        api_key = os.getenv("AZURE_OPENAI_API_KEY")
        endpoint = os.getenv("AZURE_OPENAI_ENDPOINT") 
        api_version = os.getenv("AZURE_OPENAI_API_VERSION", "2024-10-21")
        
        print(f"Using endpoint: {endpoint}")
        print(f"Using API version: 2023-05-15")
        print(f"API key present: {'Yes' if api_key else 'No'}")
        
        # Try to create client with the correct Azure OpenAI pattern
        client = AzureOpenAI(
            azure_endpoint=endpoint,
            api_key=api_key,
            api_version="2023-05-15"  # Use stable API version
        )
        
        print("✅ Azure OpenAI client created successfully")
        return client
        
    except Exception as e:
        print(f"❌ Failed to create Azure OpenAI client: {e}")
        return None

def test_connection(client):
    """Test connection with a simple API call"""
    if not client:
        print("❌ No client to test")
        return False
        
    try:
        deployment_name = os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "gpt-4o-mini")
        print(f"Testing with deployment: {deployment_name}")
        
        response = client.chat.completions.create(
            model=deployment_name,
            messages=[{"role": "user", "content": "Hello"}],
            max_tokens=10,
            temperature=0
        )
        
        print("✅ Successfully called Azure OpenAI API")
        print(f"Response: {response.choices[0].message.content}")
        return True
        
    except Exception as e:
        print(f"❌ Failed to call Azure OpenAI API: {e}")
        return False

if __name__ == "__main__":
    print("=== Azure OpenAI Client Test ===")
    
    # Test import
    if not test_openai_import():
        exit(1)
    
    # Test client creation
    client = test_minimal_client()
    
    # Test connection
    if client:
        test_connection(client)

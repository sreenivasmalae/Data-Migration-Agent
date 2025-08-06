#!/usr/bin/env python3

# Fresh test script with minimal dependencies
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

def test_fresh_client():
    """Test with completely fresh approach"""
    try:
        from openai import AzureOpenAI
        
        # Use the exact pattern you provided
        client = AzureOpenAI(
            azure_endpoint="https://dev-eastus-sreenu-openai.openai.azure.com/",
            api_key=os.getenv("AZURE_OPENAI_API_KEY"),
            api_version="2023-05-15"
        )
        
        print("✅ Azure OpenAI client created successfully!")
        
        # Test with deployment name
        deployment_name = os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "gpt-4o-mini")
        
        response = client.chat.completions.create(
            model=deployment_name,
            messages=[
                {"role": "system", "content": "You are a helpful assistant."},
                {"role": "user", "content": "Say hello in one word."}
            ],
            temperature=0.7,
            max_tokens=10
        )
        
        print("✅ Successfully called Azure OpenAI API!")
        print(f"Response: {response.choices[0].message.content}")
        return True
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("=== Fresh Azure OpenAI Client Test ===")
    test_fresh_client()

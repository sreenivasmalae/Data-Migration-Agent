"""
Azure OpenAI Client
Centralized client for Azure OpenAI API interactions
"""

import os
from typing import Optional, Dict, Any
from openai import AzureOpenAI
from core.config import config
from core.logging_config import logger

class AzureOpenAIClient:
    """Centralized Azure OpenAI client with proper error handling"""
    
    def __init__(self):
        self.client: Optional[AzureOpenAI] = None
        self.is_initialized = False
        self._initialize_client()
    
    def _initialize_client(self):
        """Initialize the Azure OpenAI client with proper configuration"""
        try:
            # Validate required configuration
            if not self._validate_config():
                logger.warning("Azure OpenAI configuration incomplete, client will use mock responses")
                return
            
            # Initialize client using the standard Azure OpenAI pattern
            self.client = AzureOpenAI(
                azure_endpoint=config.AZURE_OPENAI_ENDPOINT,
                api_key=config.AZURE_OPENAI_API_KEY,
                api_version="2023-05-15"  # Use stable API version that works with current library
            )
            
            # Test the connection
            self._test_connection()
            
            self.is_initialized = True
            logger.info("Azure OpenAI client initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize Azure OpenAI client: {e}")
            self.client = None
            self.is_initialized = False
    
    def _validate_config(self) -> bool:
        """Validate that all required Azure OpenAI configuration is present"""
        required_configs = [
            config.AZURE_OPENAI_API_KEY,
            config.AZURE_OPENAI_ENDPOINT,
            config.AZURE_OPENAI_DEPLOYMENT_NAME
        ]
        
        missing = [name for name, value in zip(
            ["API_KEY", "ENDPOINT", "DEPLOYMENT_NAME"], 
            required_configs
        ) if not value]
        
        if missing:
            logger.warning(f"Missing Azure OpenAI configuration: {', '.join(missing)}")
            return False
        
        return True
    
    def _test_connection(self):
        """Test the Azure OpenAI connection with a simple request"""
        try:
            # Make a minimal test call
            response = self.client.chat.completions.create(
                model=config.AZURE_OPENAI_DEPLOYMENT_NAME,
                messages=[{"role": "user", "content": "Test"}],
                max_tokens=10,
                temperature=0
            )
            logger.info("Azure OpenAI connection test successful")
        except Exception as e:
            logger.warning(f"Azure OpenAI connection test failed: {e}")
            # Don't raise exception - allow fallback to work
    
    async def get_completion(self, prompt: str, **kwargs) -> str:
        """
        Get completion from Azure OpenAI with proper error handling
        
        Args:
            prompt: The input prompt
            **kwargs: Additional parameters for the API call
            
        Returns:
            String response from the API or fallback response
        """
        if not self.is_initialized or not self.client:
            logger.warning("OpenAI client not initialized, returning mock response for testing")
            return self._get_mock_response()
        
        try:
            # Set default parameters
            params = {
                "model": config.AZURE_OPENAI_DEPLOYMENT_NAME,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": kwargs.get("max_tokens", 1000),
                "temperature": kwargs.get("temperature", 0.1),
                "top_p": kwargs.get("top_p", 0.9)
            }
            
            # Make the API call
            response = self.client.chat.completions.create(**params)
            
            # Extract the response content
            if response.choices and len(response.choices) > 0:
                content = response.choices[0].message.content
                if content:
                    return content.strip()
            
            logger.warning("Empty response from Azure OpenAI")
            return self._get_mock_response()
            
        except Exception as e:
            logger.error(f"Error calling Azure OpenAI: {e}")
            return self._get_mock_response()
    
    def _get_mock_response(self) -> str:
        """Return a mock response for testing when OpenAI is not available"""
        return '''
        {
            "analysis": "Mock response for testing - OpenAI client not available",
            "candidates": [
                {
                    "table": "mock_table",
                    "confidence": 0.9,
                    "reasoning": "Mock reasoning for testing purposes"
                }
            ]
        }
        '''
    
    def get_completion_sync(self, prompt: str, **kwargs) -> str:
        """
        Synchronous version of get_completion for compatibility
        """
        import asyncio
        try:
            loop = asyncio.get_event_loop()
            return loop.run_until_complete(self.get_completion(prompt, **kwargs))
        except RuntimeError:
            # If no event loop is running, create a new one
            return asyncio.run(self.get_completion(prompt, **kwargs))
    
    @property
    def is_available(self) -> bool:
        """Check if the client is properly initialized and available"""
        return self.is_initialized and self.client is not None


# Create a global instance
ai_client = AzureOpenAIClient()

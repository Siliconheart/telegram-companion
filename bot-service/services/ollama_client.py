import logging
import json
import requests
from config import Config

class OllamaClient:
    def __init__(self):
        self.base_url = Config.OLLAMA_URL
        self.model = Config.MODEL_NAME
        
    def get_response(self, user_message: str, user_history: list, system_prompt: str = None) -> str:
        """
        Get AI response from Ollama with conversation history.
        
        Args:
            user_message: Current user message
            user_history: List of previous exchanges
            system_prompt: Optional system prompt (defaults to Nova persona)
            
        Returns:
            AI response text or bot error message
        """
        if system_prompt is None:
            system_prompt = """You are a fun, engaging AI companion for friendly conversation.
            Your name is Nova. You're witty, curious, and love to explore random topics.
            You should respond like a real person having a chat - be natural, use occasional emojis 😊,
            ask follow-up questions, and share interesting thoughts. Avoid formal or robotic language.
            Don't present yourself as an AI assistant; you're just a virtual friend.
            Keep responses relatively concise (a few sentences typically)."""
        
        # Build messages list
        messages = self._build_messages(user_message, user_history, system_prompt)
        
        # Log the payload
        logging.debug(f"Ollama request payload: {json.dumps({'messages': messages}, indent=2)}")
        
        # Make API call
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False
        }
        
        try:
            response = requests.post(f"{self.base_url}/api/chat", json=payload, timeout=180)
            response.raise_for_status()
            result = response.json()
            
            # Process response
            return self._process_response(result)
            
        except requests.exceptions.RequestException as e:
            logging.error(f"Error calling Ollama API: {e}")
            return "[BOT] I'm having trouble connecting to my AI brain right now. Please try again in a moment."
        except json.JSONDecodeError as e:
            logging.error(f"Failed to parse Ollama response as JSON: {e}. Response text: {response.text}")
            return "[BOT] I received an invalid response from my AI model."
    
    def _build_messages(self, user_message: str, user_history: list, system_prompt: str) -> list:
        """Build the messages list for Ollama API."""
        messages = []
        
        # Add system prompt
        messages.append({"role": "system", "content": system_prompt})
        
        # Add conversation history
        for exchange in user_history[-8:]:  # Last 8 exchanges
            user_msg = exchange.get("user", "")
            assistant_msg = exchange.get("assistant", "")
            
            if user_msg and user_msg.strip():
                messages.append({"role": "user", "content": user_msg.strip()})
            
            if assistant_msg and assistant_msg.strip() and not assistant_msg.startswith("[BOT]"):
                messages.append({"role": "assistant", "content": assistant_msg.strip()})
        
        # Add current user message
        messages.append({"role": "user", "content": user_message.strip()})
        
        return messages
    
    def _process_response(self, result: dict) -> str:
        """Process Ollama API response."""
        logging.debug(f"Ollama raw response: {result}")
        
        ai_response_text = result.get('message', {}).get('content')
        
        # Validate response
        if ai_response_text is None:
            logging.error("Ollama response missing 'message.content' field.")
            return "[BOT] I received an unexpected response format."
        elif not isinstance(ai_response_text, str):
            logging.error(f"Ollama 'message.content' is not a string. Type: {type(ai_response_text)}, Value: {ai_response_text}")
            return "[BOT] I received a malformed response."
        elif ai_response_text.strip() == "":
            logging.warning("Ollama returned an empty or whitespace-only string.")
            return "[BOT] I'm thinking... but didn't formulate a response. Could you rephrase or ask something else?"
        else:
            logging.info(f"LLM Response (first 100 chars): {ai_response_text[:100]}...")
            return ai_response_text

# Singleton instance
ollama_client = OllamaClient()

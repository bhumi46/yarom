"""
LLM Backend Service.
Provides unified interface for different LLM providers (OpenAI, Ollama, Local).
Automatically selects best backend based on configuration and hardware.
"""
import os
from abc import ABC, abstractmethod
from typing import Optional, Generator
from dataclasses import dataclass

from src.core.compute import get_llm_backend, LLMBackend, get_compute_device


@dataclass
class LLMResponse:
    """Response from LLM."""
    content: str
    model: str
    tokens_used: Optional[int] = None
    finish_reason: Optional[str] = None


class BaseLLMBackend(ABC):
    """Abstract base class for LLM backends."""
    
    @abstractmethod
    def generate(self, prompt: str, system_prompt: Optional[str] = None,
                 temperature: float = 0.7, max_tokens: int = 1000) -> LLMResponse:
        """Generate a response from the LLM."""
        pass
    
    @abstractmethod
    def stream(self, prompt: str, system_prompt: Optional[str] = None,
               temperature: float = 0.7) -> Generator[str, None, None]:
        """Stream a response from the LLM."""
        pass
    
    @abstractmethod
    def is_available(self) -> bool:
        """Check if the backend is available."""
        pass


class OpenAIBackend(BaseLLMBackend):
    """OpenAI API backend."""
    
    def __init__(self, api_key: Optional[str] = None, model: str = "gpt-3.5-turbo"):
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY", "")
        self.model = model
        self._client = None
    
    @property
    def client(self):
        if self._client is None:
            try:
                from openai import OpenAI
                self._client = OpenAI(api_key=self.api_key)
            except ImportError:
                raise ImportError("openai package not installed. Run: pip install openai")
        return self._client
    
    def is_available(self) -> bool:
        return bool(self.api_key)
    
    def generate(self, prompt: str, system_prompt: Optional[str] = None,
                 temperature: float = 0.7, max_tokens: int = 1000) -> LLMResponse:
        if not self.is_available():
            return LLMResponse(
                content="OpenAI API key not configured.",
                model=self.model
            )
        
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens
            )
            
            return LLMResponse(
                content=response.choices[0].message.content,
                model=self.model,
                tokens_used=response.usage.total_tokens if response.usage else None,
                finish_reason=response.choices[0].finish_reason
            )
        except Exception as e:
            return LLMResponse(
                content=f"Error calling OpenAI: {str(e)}",
                model=self.model
            )
    
    def stream(self, prompt: str, system_prompt: Optional[str] = None,
               temperature: float = 0.7) -> Generator[str, None, None]:
        if not self.is_available():
            yield "OpenAI API key not configured."
            return
        
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
                stream=True
            )
            
            for chunk in response:
                if chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
        except Exception as e:
            yield f"Error: {str(e)}"


class OllamaBackend(BaseLLMBackend):
    """Ollama local LLM backend."""
    
    def __init__(self, host: Optional[str] = None, model: str = "llama2"):
        self.host = host or os.environ.get("OLLAMA_HOST", "http://localhost:11434")
        self.model = os.environ.get("OLLAMA_MODEL", model)
    
    def is_available(self) -> bool:
        try:
            import urllib.request
            req = urllib.request.Request(f"{self.host}/api/tags", method="GET")
            with urllib.request.urlopen(req, timeout=2) as resp:
                return resp.status == 200
        except Exception:
            return False
    
    def generate(self, prompt: str, system_prompt: Optional[str] = None,
                 temperature: float = 0.7, max_tokens: int = 1000) -> LLMResponse:
        if not self.is_available():
            return LLMResponse(
                content=f"Ollama not available at {self.host}",
                model=self.model
            )
        
        try:
            import urllib.request
            import json
            
            full_prompt = prompt
            if system_prompt:
                full_prompt = f"{system_prompt}\n\n{prompt}"
            
            data = json.dumps({
                "model": self.model,
                "prompt": full_prompt,
                "stream": False,
                "options": {
                    "temperature": temperature,
                    "num_predict": max_tokens
                }
            }).encode('utf-8')
            
            req = urllib.request.Request(
                f"{self.host}/api/generate",
                data=data,
                headers={"Content-Type": "application/json"},
                method="POST"
            )
            
            with urllib.request.urlopen(req, timeout=120) as resp:
                result = json.loads(resp.read().decode('utf-8'))
                
                return LLMResponse(
                    content=result.get("response", ""),
                    model=self.model,
                    tokens_used=result.get("eval_count"),
                    finish_reason="stop" if result.get("done") else None
                )
        except Exception as e:
            return LLMResponse(
                content=f"Error calling Ollama: {str(e)}",
                model=self.model
            )
    
    def stream(self, prompt: str, system_prompt: Optional[str] = None,
               temperature: float = 0.7) -> Generator[str, None, None]:
        if not self.is_available():
            yield f"Ollama not available at {self.host}"
            return
        
        try:
            import urllib.request
            import json
            
            full_prompt = prompt
            if system_prompt:
                full_prompt = f"{system_prompt}\n\n{prompt}"
            
            data = json.dumps({
                "model": self.model,
                "prompt": full_prompt,
                "stream": True,
                "options": {
                    "temperature": temperature
                }
            }).encode('utf-8')
            
            req = urllib.request.Request(
                f"{self.host}/api/generate",
                data=data,
                headers={"Content-Type": "application/json"},
                method="POST"
            )
            
            with urllib.request.urlopen(req, timeout=300) as resp:
                for line in resp:
                    if line:
                        chunk = json.loads(line.decode('utf-8'))
                        if chunk.get("response"):
                            yield chunk["response"]
                        if chunk.get("done"):
                            break
        except Exception as e:
            yield f"Error: {str(e)}"


class FallbackBackend(BaseLLMBackend):
    """Fallback backend when no LLM is available."""
    
    def is_available(self) -> bool:
        return True  # Always available
    
    def generate(self, prompt: str, system_prompt: Optional[str] = None,
                 temperature: float = 0.7, max_tokens: int = 1000) -> LLMResponse:
        return LLMResponse(
            content=self._fallback_response(prompt),
            model="fallback"
        )
    
    def stream(self, prompt: str, system_prompt: Optional[str] = None,
               temperature: float = 0.7) -> Generator[str, None, None]:
        yield self._fallback_response(prompt)
    
    def _fallback_response(self, prompt: str) -> str:
        return (
            "I'm running in offline mode without an LLM backend.\n\n"
            "To enable AI features, please configure one of:\n"
            "1. OpenAI API: Set OPENAI_API_KEY in .env\n"
            "2. Ollama: Install and run `ollama serve`\n\n"
            f"Your request: {prompt[:100]}..."
        )


class LLMService:
    """
    Unified LLM service that automatically selects the best backend.
    
    Usage:
        llm = LLMService()
        response = llm.generate("What's the weather?")
        print(response.content)
    """
    
    def __init__(self, backend: Optional[LLMBackend] = None):
        self._backend_type = backend or get_llm_backend()
        self._backend: Optional[BaseLLMBackend] = None
    
    @property
    def backend(self) -> BaseLLMBackend:
        if self._backend is None:
            self._backend = self._create_backend()
        return self._backend
    
    def _create_backend(self) -> BaseLLMBackend:
        """Create the appropriate backend."""
        if self._backend_type == LLMBackend.OPENAI:
            backend = OpenAIBackend()
            if backend.is_available():
                return backend
        
        if self._backend_type == LLMBackend.OLLAMA:
            backend = OllamaBackend()
            if backend.is_available():
                return backend
        
        if self._backend_type == LLMBackend.AUTO:
            # Try OpenAI first
            openai = OpenAIBackend()
            if openai.is_available():
                return openai
            
            # Then Ollama
            ollama = OllamaBackend()
            if ollama.is_available():
                return ollama
        
        # Fallback
        return FallbackBackend()
    
    def generate(self, prompt: str, system_prompt: Optional[str] = None,
                 temperature: float = 0.7, max_tokens: int = 1000) -> LLMResponse:
        """Generate a response from the LLM."""
        return self.backend.generate(prompt, system_prompt, temperature, max_tokens)
    
    def stream(self, prompt: str, system_prompt: Optional[str] = None,
               temperature: float = 0.7) -> Generator[str, None, None]:
        """Stream a response from the LLM."""
        yield from self.backend.stream(prompt, system_prompt, temperature)
    
    def is_available(self) -> bool:
        """Check if the backend is available."""
        return self.backend.is_available()
    
    @property
    def backend_name(self) -> str:
        """Get the name of the active backend."""
        return self.backend.__class__.__name__
    
    def get_info(self) -> dict:
        """Get information about the LLM service."""
        device = get_compute_device()
        return {
            "backend": self.backend_name,
            "backend_type": self._backend_type.value,
            "available": self.is_available(),
            "compute_device": device.value,
            "model": getattr(self.backend, 'model', 'unknown')
        }


# Global LLM service instance
_llm_service: Optional[LLMService] = None


def get_llm_service() -> LLMService:
    """Get the global LLM service instance."""
    global _llm_service
    if _llm_service is None:
        _llm_service = LLMService()
    return _llm_service


def generate(prompt: str, system_prompt: Optional[str] = None,
             temperature: float = 0.7, max_tokens: int = 1000) -> str:
    """
    Convenience function to generate a response.
    
    Usage:
        response = generate("What's 2+2?")
    """
    llm = get_llm_service()
    return llm.generate(prompt, system_prompt, temperature, max_tokens).content

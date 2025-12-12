"""
Lightweight Caching Layer.
Reduces API calls by caching responses with TTL (Time-To-Live).
"""
import time
import json
import hashlib
from pathlib import Path
from typing import Optional, Any, Callable
from dataclasses import dataclass, field
from functools import wraps
import threading

from src.config import BASE_DIR


@dataclass
class CacheEntry:
    """Single cache entry with TTL."""
    value: Any
    expires_at: float
    created_at: float = field(default_factory=time.time)


class LRUCache:
    """
    Lightweight LRU (Least Recently Used) Cache with TTL.
    
    Features:
    - Memory-efficient with max size limit
    - TTL-based expiration
    - Thread-safe operations
    - Optional disk persistence
    """
    
    def __init__(self, max_size: int = 100, default_ttl: int = 300):
        """
        Args:
            max_size: Maximum number of entries (default: 100)
            default_ttl: Default time-to-live in seconds (default: 5 minutes)
        """
        self.max_size = max_size
        self.default_ttl = default_ttl
        self._cache: dict[str, CacheEntry] = {}
        self._access_order: list[str] = []  # For LRU tracking
        self._lock = threading.RLock()
        self._hits = 0
        self._misses = 0
    
    def get(self, key: str) -> Optional[Any]:
        """Get value from cache if exists and not expired."""
        with self._lock:
            if key not in self._cache:
                self._misses += 1
                return None
            
            entry = self._cache[key]
            
            # Check expiration
            if time.time() > entry.expires_at:
                self._remove(key)
                self._misses += 1
                return None
            
            # Update access order for LRU
            self._update_access(key)
            self._hits += 1
            return entry.value
    
    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> None:
        """Set value in cache with optional custom TTL."""
        with self._lock:
            ttl = ttl or self.default_ttl
            expires_at = time.time() + ttl
            
            # Evict if at capacity
            while len(self._cache) >= self.max_size:
                self._evict_lru()
            
            self._cache[key] = CacheEntry(value=value, expires_at=expires_at)
            self._update_access(key)
    
    def delete(self, key: str) -> bool:
        """Delete a key from cache."""
        with self._lock:
            return self._remove(key)
    
    def clear(self) -> None:
        """Clear all cache entries."""
        with self._lock:
            self._cache.clear()
            self._access_order.clear()
    
    def _remove(self, key: str) -> bool:
        """Internal remove helper."""
        if key in self._cache:
            del self._cache[key]
            if key in self._access_order:
                self._access_order.remove(key)
            return True
        return False
    
    def _update_access(self, key: str) -> None:
        """Update LRU access order."""
        if key in self._access_order:
            self._access_order.remove(key)
        self._access_order.append(key)
    
    def _evict_lru(self) -> None:
        """Evict least recently used entry."""
        if self._access_order:
            lru_key = self._access_order[0]
            self._remove(lru_key)
    
    def cleanup_expired(self) -> int:
        """Remove all expired entries. Returns count of removed."""
        with self._lock:
            now = time.time()
            expired_keys = [
                k for k, v in self._cache.items() 
                if now > v.expires_at
            ]
            for key in expired_keys:
                self._remove(key)
            return len(expired_keys)
    
    def stats(self) -> dict:
        """Get cache statistics."""
        with self._lock:
            total = self._hits + self._misses
            hit_rate = (self._hits / total * 100) if total > 0 else 0
            return {
                "size": len(self._cache),
                "max_size": self.max_size,
                "hits": self._hits,
                "misses": self._misses,
                "hit_rate": f"{hit_rate:.1f}%"
            }


class DiskCache:
    """
    Persistent disk-based cache for larger data.
    Used for meeting summaries, weekly data, etc.
    """
    
    def __init__(self, cache_dir: Optional[Path] = None):
        self.cache_dir = cache_dir or (BASE_DIR / ".cache")
        self.cache_dir.mkdir(exist_ok=True)
    
    def _get_path(self, key: str) -> Path:
        """Get file path for cache key."""
        # Hash the key for safe filename
        key_hash = hashlib.md5(key.encode()).hexdigest()[:16]
        return self.cache_dir / f"{key_hash}.json"
    
    def get(self, key: str) -> Optional[Any]:
        """Get value from disk cache."""
        path = self._get_path(key)
        if not path.exists():
            return None
        
        try:
            with open(path, "r") as f:
                data = json.load(f)
            
            # Check expiration
            if time.time() > data.get("expires_at", 0):
                path.unlink()
                return None
            
            return data.get("value")
        except (json.JSONDecodeError, IOError):
            return None
    
    def set(self, key: str, value: Any, ttl: int = 3600) -> None:
        """Set value in disk cache."""
        path = self._get_path(key)
        data = {
            "value": value,
            "expires_at": time.time() + ttl,
            "created_at": time.time()
        }
        
        try:
            with open(path, "w") as f:
                json.dump(data, f)
        except (IOError, TypeError):
            pass  # Fail silently
    
    def clear(self) -> None:
        """Clear all disk cache."""
        for file in self.cache_dir.glob("*.json"):
            file.unlink()


# Global cache instances
_memory_cache = LRUCache(max_size=50, default_ttl=300)  # 5 min default
_disk_cache = DiskCache()


def cached(ttl: int = 300, use_disk: bool = False):
    """
    Decorator for caching function results.
    
    Args:
        ttl: Time-to-live in seconds
        use_disk: Use disk cache for persistence
    
    Usage:
        @cached(ttl=600)
        def expensive_function(arg1, arg2):
            ...
    """
    def decorator(func: Callable):
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Create cache key from function name and arguments
            key_parts = [func.__name__]
            key_parts.extend(str(a) for a in args)
            key_parts.extend(f"{k}={v}" for k, v in sorted(kwargs.items()))
            cache_key = ":".join(key_parts)
            
            cache = _disk_cache if use_disk else _memory_cache
            
            # Try cache first
            result = cache.get(cache_key)
            if result is not None:
                return result
            
            # Call function and cache result
            result = func(*args, **kwargs)
            cache.set(cache_key, result, ttl)
            return result
        
        return wrapper
    return decorator


def get_cache_stats() -> dict:
    """Get statistics for memory cache."""
    return _memory_cache.stats()


def clear_all_caches() -> None:
    """Clear both memory and disk caches."""
    _memory_cache.clear()
    _disk_cache.clear()

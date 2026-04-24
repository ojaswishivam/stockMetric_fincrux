import os
import time
import json
from typing import Any

class DiskCache:
    def __init__(self, cache_dir: str = ".cache", ttl_seconds: int = 86400):
        self.cache_dir = cache_dir
        self.ttl_seconds = ttl_seconds
        if not os.path.exists(self.cache_dir):
            os.makedirs(self.cache_dir)
            
    def _get_path(self, key: str) -> str:
        # Sanitize key for filesystem
        safe_key = "".join(c if c.isalnum() else "_" for c in key)
        return os.path.join(self.cache_dir, f"{safe_key}.json")
        
    def set(self, key: str, value: Any):
        path = self._get_path(key)
        data = {
            "value": value,
            "timestamp": time.time()
        }
        try:
            with open(path, "w") as f:
                json.dump(data, f)
        except Exception:
            pass
            
    def get(self, key: str) -> Any:
        path = self._get_path(key)
        if os.path.exists(path):
            try:
                with open(path, "r") as f:
                    data = json.load(f)
                if time.time() - data["timestamp"] < self.ttl_seconds:
                    return data["value"]
            except Exception:
                pass
        return None

global_cache = DiskCache()

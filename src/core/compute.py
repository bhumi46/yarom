"""
Compute Device Detection and Management.
Handles CPU/GPU detection and provides unified interface for compute operations.
"""
import os
import platform
from typing import Optional, Literal
from dataclasses import dataclass
from enum import Enum


class ComputeDevice(Enum):
    """Available compute devices."""
    CPU = "cpu"
    CUDA = "cuda"      # NVIDIA GPU
    MPS = "mps"        # Apple Silicon
    ROCM = "rocm"      # AMD GPU


@dataclass
class DeviceInfo:
    """Information about a compute device."""
    device: ComputeDevice
    name: str
    memory_total: Optional[int] = None  # bytes
    memory_available: Optional[int] = None  # bytes
    compute_capability: Optional[str] = None
    driver_version: Optional[str] = None


def detect_cuda() -> Optional[DeviceInfo]:
    """Detect NVIDIA CUDA GPU."""
    try:
        import torch
        if torch.cuda.is_available():
            device_name = torch.cuda.get_device_name(0)
            total_mem = torch.cuda.get_device_properties(0).total_memory
            free_mem = torch.cuda.memory_reserved(0) - torch.cuda.memory_allocated(0)
            
            # Get compute capability
            major, minor = torch.cuda.get_device_capability(0)
            compute_cap = f"{major}.{minor}"
            
            return DeviceInfo(
                device=ComputeDevice.CUDA,
                name=device_name,
                memory_total=total_mem,
                memory_available=free_mem,
                compute_capability=compute_cap,
                driver_version=torch.version.cuda
            )
    except ImportError:
        pass
    except Exception:
        pass
    return None


def detect_mps() -> Optional[DeviceInfo]:
    """Detect Apple Silicon MPS (Metal Performance Shaders)."""
    if platform.system() != "Darwin":
        return None
    
    try:
        import torch
        if hasattr(torch.backends, 'mps') and torch.backends.mps.is_available():
            return DeviceInfo(
                device=ComputeDevice.MPS,
                name="Apple Silicon GPU",
                compute_capability="Metal"
            )
    except ImportError:
        pass
    except Exception:
        pass
    return None


def detect_rocm() -> Optional[DeviceInfo]:
    """Detect AMD ROCm GPU."""
    try:
        import torch
        if hasattr(torch.version, 'hip') and torch.version.hip is not None:
            if torch.cuda.is_available():  # ROCm uses CUDA API
                return DeviceInfo(
                    device=ComputeDevice.ROCM,
                    name=torch.cuda.get_device_name(0),
                    driver_version=torch.version.hip
                )
    except ImportError:
        pass
    except Exception:
        pass
    return None


def get_cpu_info() -> DeviceInfo:
    """Get CPU information."""
    import multiprocessing
    
    cpu_name = platform.processor() or "Unknown CPU"
    cpu_count = multiprocessing.cpu_count()
    
    return DeviceInfo(
        device=ComputeDevice.CPU,
        name=f"{cpu_name} ({cpu_count} cores)"
    )


def get_compute_device(force_cpu: bool = False) -> ComputeDevice:
    """
    Get the best available compute device.
    
    Args:
        force_cpu: If True, always return CPU regardless of GPU availability
        
    Returns:
        ComputeDevice enum indicating the best available device
    """
    # Check environment variable
    if os.environ.get("FORCE_CPU", "").lower() in ("true", "1", "yes"):
        force_cpu = True
    
    if force_cpu:
        return ComputeDevice.CPU
    
    # Try to detect GPU in order of preference
    if detect_cuda():
        return ComputeDevice.CUDA
    
    if detect_mps():
        return ComputeDevice.MPS
    
    if detect_rocm():
        return ComputeDevice.ROCM
    
    return ComputeDevice.CPU


def get_device_info(device: Optional[ComputeDevice] = None) -> DeviceInfo:
    """
    Get detailed information about a compute device.
    
    Args:
        device: Specific device to get info for. If None, uses best available.
        
    Returns:
        DeviceInfo dataclass with device details
    """
    if device is None:
        device = get_compute_device()
    
    if device == ComputeDevice.CUDA:
        info = detect_cuda()
        if info:
            return info
    elif device == ComputeDevice.MPS:
        info = detect_mps()
        if info:
            return info
    elif device == ComputeDevice.ROCM:
        info = detect_rocm()
        if info:
            return info
    
    return get_cpu_info()


def get_torch_device() -> str:
    """
    Get the PyTorch device string.
    
    Returns:
        Device string for torch.device() - "cuda", "mps", or "cpu"
    """
    device = get_compute_device()
    
    if device == ComputeDevice.CUDA:
        return "cuda"
    elif device == ComputeDevice.MPS:
        return "mps"
    elif device == ComputeDevice.ROCM:
        return "cuda"  # ROCm uses CUDA API
    else:
        return "cpu"


def get_all_devices() -> list[DeviceInfo]:
    """Get information about all available compute devices."""
    devices = [get_cpu_info()]
    
    cuda = detect_cuda()
    if cuda:
        devices.append(cuda)
    
    mps = detect_mps()
    if mps:
        devices.append(mps)
    
    rocm = detect_rocm()
    if rocm:
        devices.append(rocm)
    
    return devices


def format_memory(bytes_val: int) -> str:
    """Format bytes to human readable string."""
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if bytes_val < 1024:
            return f"{bytes_val:.1f} {unit}"
        bytes_val /= 1024
    return f"{bytes_val:.1f} PB"


def print_device_info():
    """Print all available compute devices."""
    devices = get_all_devices()
    best = get_compute_device()
    
    print("\n" + "=" * 50)
    print("🖥️  COMPUTE DEVICES")
    print("=" * 50)
    
    for info in devices:
        is_best = info.device == best
        marker = "✓" if is_best else " "
        
        print(f"\n[{marker}] {info.device.value.upper()}")
        print(f"    Name: {info.name}")
        
        if info.memory_total:
            print(f"    Memory: {format_memory(info.memory_total)}")
        
        if info.compute_capability:
            print(f"    Compute: {info.compute_capability}")
        
        if info.driver_version:
            print(f"    Driver: {info.driver_version}")
    
    print("\n" + "=" * 50)
    print(f"Using: {best.value.upper()}")
    print("=" * 50 + "\n")


# ============================================
# LLM Backend Selection
# ============================================

class LLMBackend(Enum):
    """Available LLM backends."""
    OPENAI = "openai"
    OLLAMA = "ollama"
    LOCAL = "local"
    AUTO = "auto"


def get_llm_backend() -> LLMBackend:
    """
    Determine which LLM backend to use based on configuration.
    
    Priority:
    1. Environment variable LLM_BACKEND
    2. Auto-detect based on available resources
    """
    backend_str = os.environ.get("LLM_BACKEND", "auto").lower()
    
    if backend_str == "openai":
        return LLMBackend.OPENAI
    elif backend_str == "ollama":
        return LLMBackend.OLLAMA
    elif backend_str == "local":
        return LLMBackend.LOCAL
    elif backend_str == "auto":
        # Auto-detect: prefer OpenAI if API key exists, else Ollama
        if os.environ.get("OPENAI_API_KEY"):
            return LLMBackend.OPENAI
        elif _is_ollama_available():
            return LLMBackend.OLLAMA
        else:
            return LLMBackend.OPENAI  # Default, will fail gracefully
    
    return LLMBackend.OPENAI


def _is_ollama_available() -> bool:
    """Check if Ollama server is available."""
    try:
        import urllib.request
        host = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
        req = urllib.request.Request(f"{host}/api/tags", method="GET")
        with urllib.request.urlopen(req, timeout=2) as resp:
            return resp.status == 200
    except Exception:
        return False


def get_optimal_config() -> dict:
    """
    Get optimal configuration based on available hardware.
    
    Returns dict with recommended settings for:
    - LLM backend
    - Model size
    - Batch size
    - Context length
    """
    device = get_compute_device()
    info = get_device_info(device)
    
    config = {
        "device": device.value,
        "llm_backend": get_llm_backend().value,
    }
    
    # Determine optimal settings based on available memory
    if device == ComputeDevice.CUDA and info.memory_total:
        vram_gb = info.memory_total / (1024 ** 3)
        
        if vram_gb >= 24:
            config.update({
                "recommended_model": "llama2:70b",
                "context_length": 8192,
                "batch_size": 32
            })
        elif vram_gb >= 12:
            config.update({
                "recommended_model": "llama2:13b",
                "context_length": 4096,
                "batch_size": 16
            })
        elif vram_gb >= 8:
            config.update({
                "recommended_model": "llama2:7b",
                "context_length": 4096,
                "batch_size": 8
            })
        else:
            config.update({
                "recommended_model": "llama2:7b-q4",
                "context_length": 2048,
                "batch_size": 4
            })
    elif device == ComputeDevice.MPS:
        config.update({
            "recommended_model": "llama2:7b",
            "context_length": 4096,
            "batch_size": 8
        })
    else:  # CPU
        config.update({
            "recommended_model": "llama2:7b-q4",
            "context_length": 2048,
            "batch_size": 1,
            "note": "For better performance, use OpenAI API or add GPU"
        })
    
    return config


if __name__ == "__main__":
    print_device_info()
    print("\nOptimal Configuration:")
    import json
    print(json.dumps(get_optimal_config(), indent=2))

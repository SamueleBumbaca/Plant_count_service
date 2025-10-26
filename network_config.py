#!/usr/bin/env python3
"""
Load network configuration from IP_ports file
This utility provides a safe way to access network configuration without hardcoding IPs
"""
import os
from pathlib import Path
from typing import Dict, Optional


def load_network_config(config_file: Optional[str] = None) -> Dict[str, str]:
    """
    Load network configuration from IP_ports file.
    
    Args:
        config_file: Path to IP_ports file. If None, searches in common locations.
    
    Returns:
        Dictionary with network configuration
    """
    if config_file is None:
        # Search in common locations
        search_paths = [
            Path(__file__).parent / "IP_ports",
            Path(__file__).parent.parent / "IP_ports",
            Path.cwd() / "IP_ports",
            Path.home() / ".plant_count" / "IP_ports",
        ]
        
        for path in search_paths:
            if path.exists():
                config_file = str(path)
                break
        
        if config_file is None:
            raise FileNotFoundError(
                "IP_ports configuration file not found. "
                "Please create it from IP_ports.example or specify path."
            )
    
    config = {}
    with open(config_file, 'r') as f:
        for line in f:
            line = line.strip()
            # Skip comments and empty lines
            if not line or line.startswith('#'):
                continue
            
            # Parse KEY=VALUE format
            if '=' in line:
                key, value = line.split('=', 1)
                key = key.strip()
                value = value.strip()
                
                # Handle variable substitution ${VAR}
                if '${' in value and '}' in value:
                    # Simple substitution - replace ${VAR} with config[VAR]
                    import re
                    for match in re.finditer(r'\$\{(\w+)\}', value):
                        var_name = match.group(1)
                        if var_name in config:
                            value = value.replace(match.group(0), config[var_name])
                
                config[key] = value
    
    return config


def get_server_url() -> str:
    """Get the server URL from configuration."""
    try:
        config = load_network_config()
        external_ip = config.get('EXTERNAL_IP', 'localhost')
        port = config.get('SERVER_PORT', '7677')
        return f"http://{external_ip}:{port}"
    except FileNotFoundError:
        # Fallback to environment variable or default
        return os.getenv("SERVER_URL", "http://localhost:7677")


def get_server_host_port() -> tuple:
    """Get server host and port for uvicorn."""
    try:
        config = load_network_config()
        host = config.get('SERVER_HOST', '0.0.0.0')
        port = int(config.get('SERVER_PORT', '7677'))
        return host, port
    except (FileNotFoundError, ValueError):
        return '0.0.0.0', 7677


if __name__ == '__main__':
    # Test configuration loading
    try:
        config = load_network_config()
        print("Network Configuration:")
        print("=" * 50)
        for key, value in config.items():
            if not key.startswith('_'):
                print(f"{key}: {value}")
    except FileNotFoundError as e:
        print(f"Error: {e}")

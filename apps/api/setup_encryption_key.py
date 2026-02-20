#!/usr/bin/env python3
"""
Script to generate and set up encryption key for TubeQuant API.
Run this script to generate a new Fernet key and update your .env file.
"""

import os
import sys
from pathlib import Path
from cryptography.fernet import Fernet


def generate_fernet_key():
    """Generate a new Fernet key."""
    return Fernet.generate_key().decode()


def update_env_file(key: str):
    """Update .env file with the new encryption key."""
    env_path = Path(".env")
    
    if env_path.exists():
        # Read existing .env file
        with open(env_path, 'r') as f:
            lines = f.readlines()
        
        # Update or add ENCRYPTION_KEY
        key_updated = False
        for i, line in enumerate(lines):
            if line.startswith('ENCRYPTION_KEY='):
                lines[i] = f'ENCRYPTION_KEY={key}\n'
                key_updated = True
                break
        
        if not key_updated:
            lines.append(f'\n# Encryption key for API keys (Fernet)\n')
            lines.append(f'ENCRYPTION_KEY={key}\n')
        
        # Write back to .env
        with open(env_path, 'w') as f:
            f.writelines(lines)
        
        print(f"✅ Updated ENCRYPTION_KEY in .env file")
    else:
        # Create new .env file
        with open(env_path, 'w') as f:
            f.write('# Encryption key for API keys (Fernet)\n')
            f.write(f'ENCRYPTION_KEY={key}\n')
        
        print(f"✅ Created .env file with ENCRYPTION_KEY")


def main():
    """Main setup function."""
    print("🔐 TubeQuant Encryption Key Setup")
    print("=" * 40)
    
    # Generate new key
    print("Generating new Fernet key...")
    key = generate_fernet_key()
    print(f"Generated key: {key}")
    
    # Update .env file
    print("\nUpdating .env file...")
    update_env_file(key)
    
    # Test the key
    print("\nTesting encryption key...")
    try:
        fernet = Fernet(key.encode())
        test_data = b"test message"
        encrypted = fernet.encrypt(test_data)
        decrypted = fernet.decrypt(encrypted)
        
        if decrypted == test_data:
            print("✅ Encryption key is working correctly!")
        else:
            print("❌ Encryption key test failed!")
            sys.exit(1)
    except Exception as e:
        print(f"❌ Error testing encryption key: {e}")
        sys.exit(1)
    
    print("\n🎉 Setup complete! Your API is now ready to encrypt LLM API keys.")
    print("\nNext steps:")
    print("1. Restart your API server")
    print("2. Test the LLM endpoints")


if __name__ == "__main__":
    main()

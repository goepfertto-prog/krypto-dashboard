#!/usr/bin/env python3
"""
Setup script for Gmail Payment Monitor.
Run this first to configure OAuth2 credentials.
"""

import os
import json

CREDENTIALS_FILE = 'credentials.json'


def create_credentials_template():
    """Create a template credentials.json file."""
    template = {
        "installed": {
            "client_id": "YOUR_CLIENT_ID.apps.googleusercontent.com",
            "project_id": "your-project-id",
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "auth_provider_x509_cert_url": "https://www.googleapis.com/oauth2/v1/certs",
            "client_secret": "YOUR_CLIENT_SECRET",
            "redirect_uris": ["http://localhost"]
        }
    }

    if not os.path.exists(CREDENTIALS_FILE):
        with open(CREDENTIALS_FILE, 'w') as f:
            json.dump(template, f, indent=2)
        print(f"Created {CREDENTIALS_FILE} template")
        print("Please edit it with your OAuth2 credentials from Google Cloud Console")
    else:
        print(f"{CREDENTIALS_FILE} already exists")


def main():
    print("Gmail Payment Monitor - Setup")
    print("=" * 40)

    # Create credentials template
    create_credentials_template()

    print("\nSetup Instructions:")
    print("1. Go to https://console.cloud.google.com/")
    print("2. Create a new project or select existing")
    print("3. Enable Gmail API: APIs & Services > Library > Gmail API > Enable")
    print("4. Create OAuth2 credentials:")
    print("   - APIs & Services > Credentials > Create Credentials > OAuth client ID")
    print("   - Application type: Desktop app")
    print("   - Name: Gmail Payment Monitor")
    print("5. Download the JSON and replace credentials.json")
    print("6. Run: python gmail_monitor.py")
    print("\nThe first run will open a browser for OAuth2 authorization.")
    print("Token will be saved to token.pickle for future runs.")


if __name__ == '__main__':
    main()
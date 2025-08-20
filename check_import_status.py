#!/usr/bin/env python3
"""
Check import status quickly
"""

import requests

# Authenticate
auth_data = {"email": "admin@example.com", "password": "password123"}
response = requests.post("http://localhost:8055/auth/login", json=auth_data)
token = response.json()['data']['access_token']

headers = {'Authorization': f'Bearer {token}'}

# Check counts
panels_resp = requests.get("http://localhost:8055/items/panels?aggregate[count]=*", headers=headers)
paragraphs_resp = requests.get("http://localhost:8055/items/paragraphs?aggregate[count]=*", headers=headers)
questions_resp = requests.get("http://localhost:8055/items/questions?aggregate[count]=*", headers=headers)

print("📊 IMPORT STATUS:")
if panels_resp.status_code == 200:
    panels_count = panels_resp.json()['data'][0]['count']
    print(f"   Panels: {panels_count}")

if paragraphs_resp.status_code == 200:
    paragraphs_count = paragraphs_resp.json()['data'][0]['count']
    print(f"   Paragraphs: {paragraphs_count}")

if questions_resp.status_code == 200:
    questions_count = questions_resp.json()['data'][0]['count']
    print(f"   Questions: {questions_count}")
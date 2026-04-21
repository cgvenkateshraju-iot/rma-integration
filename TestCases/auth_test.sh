#!/bin/bash
# Auto login + verify authentication for RMA backend
# Usage: ./auth_test.sh <username> <password>
# Example: ./auth_test.sh admin admin

USER=${1:-admin}
PASS=${2:-admin}
BASE_URL="http://127.0.0.1:8043"
COOKIE_FILE="cookies.txt"

echo "🔹 Step 1: Getting CSRF token..."
CSRF=$(curl -s -c "$COOKIE_FILE" "$BASE_URL/auth/login" | grep -oP 'value="\K[^"]+')

if [ -z "$CSRF" ]; then
  echo "❌ Failed to fetch CSRF token. Check server."
  exit 1
fi

echo "✅ CSRF token: $CSRF"

echo "🔹 Step 2: Logging in as '$USER'..."
LOGIN_RESPONSE=$(curl -s -X POST \
  -F "username=$USER" \
  -F "password=$PASS" \
  -F "csrf_token=$CSRF" \
  -b "$COOKIE_FILE" -c "$COOKIE_FILE" \
  "$BASE_URL/auth/login" -i)

if echo "$LOGIN_RESPONSE" | grep -q "303 See Other"; then
  echo "✅ Login successful (redirected)."
else
  echo "⚠️  Login may have failed. Response:"
  echo "$LOGIN_RESPONSE"
fi

echo "🔹 Step 3: Checking session..."
ME=$(curl -s -b "$COOKIE_FILE" "$BASE_URL/auth/me")
echo "$ME" | grep -q '"authenticated":true'

if [ $? -eq 0 ]; then
  echo "✅ Verified: Logged in successfully."
else
  echo "❌ Not logged in. Response:"
  echo "$ME"
  exit 1
fi

echo "🔹 Step 4: Fetching dashboard summary..."
curl -s -b "$COOKIE_FILE" "$BASE_URL/dash" | jq . || echo "(No jq output, but response above)"

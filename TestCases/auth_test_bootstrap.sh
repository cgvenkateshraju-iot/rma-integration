#!/bin/bash
# Auto signup + login + verify authentication for RMA backend
# Usage: ./auth_test.sh <username> <password>
# Example: ./auth_test.sh admin admin

USER=${1:-admin}
PASS=${2:-admin}
BASE_URL="http://127.0.0.1:8043"
COOKIE_FILE="cookies.txt"

echo "🔹 Step 0: Checking current session..."
ME=$(curl -s -b "$COOKIE_FILE" "$BASE_URL/auth/me")
if echo "$ME" | grep -q '"authenticated":true'; then
  echo "✅ Already logged in as $(echo "$ME" | jq -r '.username')"
  exit 0
fi

echo "🔹 Step 1: Checking if any user exists..."
USER_EXISTS=$(sqlite3 utils/logs.db "SELECT COUNT(*) FROM users;" 2>/dev/null || echo "0")

if [ "$USER_EXISTS" = "0" ]; then
  echo "⚠️  No users found — auto-creating admin account..."
  CSRF=$(curl -s -c "$COOKIE_FILE" "$BASE_URL/auth/signup" | grep -oP 'value="\K[^"]+')
  if [ -z "$CSRF" ]; then
    echo "❌ Could not fetch CSRF token for signup."
    exit 1
  fi

  curl -s -X POST \
    -F "username=$USER" \
    -F "password=$PASS" \
    -F "csrf_token=$CSRF" \
    -b "$COOKIE_FILE" -c "$COOKIE_FILE" \
    "$BASE_URL/auth/signup" -i | grep "303" >/dev/null

  if [ $? -eq 0 ]; then
    echo "✅ Admin account created."
  else
    echo "⚠️  Signup may have failed or user already exists."
  fi
else
  echo "✅ User table already initialized."
fi

echo "🔹 Step 2: Getting login CSRF token..."
CSRF=$(curl -s -c "$COOKIE_FILE" "$BASE_URL/auth/login" | grep -oP 'value="\K[^"]+')

if [ -z "$CSRF" ]; then
  echo "❌ Failed to fetch CSRF token. Check server."
  exit 1
fi

echo "✅ CSRF token: $CSRF"

echo "🔹 Step 3: Logging in as '$USER'..."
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

echo "🔹 Step 4: Checking session..."
ME=$(curl -s -b "$COOKIE_FILE" "$BASE_URL/auth/me")
echo "$ME" | grep -q '"authenticated":true'

if [ $? -eq 0 ]; then
  echo "✅ Verified: Logged in as $(echo "$ME" | jq -r '.username')"
else
  echo "❌ Not logged in. Response:"
  echo "$ME"
  exit 1
fi

echo "🔹 Step 5: Fetching dashboard summary..."
curl -s -b "$COOKIE_FILE" "$BASE_URL/dash" | jq . || echo "(No jq output, but response above)"

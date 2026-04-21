#!/bin/bash
# Complete RMA auth + API integration tester with auto bootstrap
# Usage: ./auth_test_full.sh [username] [password]

USER=${1:-admin}
PASS=${2:-admin}
BASE_URL="http://127.0.0.1:8043"
COOKIE_FILE="cookies.txt"
DOCKER_CONTAINER=$(docker ps --format '{{.Names}}' | grep -m1 log_server_app_mini)

# Colors
GREEN="\033[1;32m"
YELLOW="\033[1;33m"
RED="\033[1;31m"
NC="\033[0m"

divider() { echo -e "${YELLOW}--------------------------------------------------${NC}"; }

echo -e "${YELLOW}🔹 Step 0: Checking current session...${NC}"
ME=$(curl -s -b "$COOKIE_FILE" "$BASE_URL/auth/me")
if echo "$ME" | grep -q '"authenticated":true'; then
  echo -e "${GREEN}✅ Already logged in as $(echo "$ME" | jq -r '.username')${NC}"
else
  divider
  echo -e "${YELLOW}Session invalid — proceeding to bootstrap login flow...${NC}"
  
  echo -e "${YELLOW}🔹 Step 1: Checking if any user exists...${NC}"
  if [ -f "utils/logs.db" ]; then
    USER_EXISTS=$(sqlite3 utils/logs.db "SELECT COUNT(*) FROM users;" 2>/dev/null || echo "0")
  elif [ -n "$DOCKER_CONTAINER" ]; then
    USER_EXISTS=$(docker exec "$DOCKER_CONTAINER" sqlite3 /app/utils/logs.db "SELECT COUNT(*) FROM users;" 2>/dev/null || echo "0")
  else
    USER_EXISTS="0"
  fi

  if [ "$USER_EXISTS" = "0" ]; then
    echo -e "${YELLOW}⚠️  No users found — auto-creating admin account...${NC}"
    CSRF=$(curl -s -c "$COOKIE_FILE" "$BASE_URL/auth/signup" | grep -oP 'value="\K[^"]+')
    curl -s -X POST \
      -F "username=$USER" \
      -F "password=$PASS" \
      -F "csrf_token=$CSRF" \
      -b "$COOKIE_FILE" -c "$COOKIE_FILE" \
      "$BASE_URL/auth/signup" -i | grep "303" >/dev/null
    echo -e "${GREEN}✅ Admin account created.${NC}"
  else
    echo -e "${GREEN}✅ User table already initialized.${NC}"
  fi

  divider
  echo -e "${YELLOW}🔹 Step 2: Getting login CSRF token...${NC}"
  CSRF=$(curl -s -c "$COOKIE_FILE" "$BASE_URL/auth/login" | grep -oP 'value="\K[^"]+')
  echo -e "${GREEN}✅ CSRF token: $CSRF${NC}"

  echo -e "${YELLOW}🔹 Step 3: Logging in as '$USER'...${NC}"
  LOGIN_RESPONSE=$(curl -s -X POST \
    -F "username=$USER" \
    -F "password=$PASS" \
    -F "csrf_token=$CSRF" \
    -b "$COOKIE_FILE" -c "$COOKIE_FILE" \
    "$BASE_URL/auth/login" -i)

  if echo "$LOGIN_RESPONSE" | grep -q "303 See Other"; then
    echo -e "${GREEN}✅ Login successful.${NC}"
  else
    echo -e "${RED}❌ Login failed.${NC}"
    exit 1
  fi
fi

divider
echo -e "${YELLOW}🔹 Step 4: Checking session again...${NC}"
ME=$(curl -s -b "$COOKIE_FILE" "$BASE_URL/auth/me")
if echo "$ME" | grep -q '"authenticated":true'; then
  echo -e "${GREEN}✅ Session confirmed: $(echo "$ME" | jq -r '.username')${NC}"
else
  echo -e "${RED}❌ Session check failed.${NC}"
  exit 1
fi

divider
echo -e "${YELLOW}🔹 Step 5: Fetching API Endpoints...${NC}"

API_TESTS=(
  "/dash"
  "/reports"
  "/report-summary"
  "/usb-list"
)
PASS_COUNT=0
FAIL_COUNT=0

for endpoint in "${API_TESTS[@]}"; do
  RESP=$(curl -s -b "$COOKIE_FILE" "$BASE_URL$endpoint")
  if echo "$RESP" | grep -q '"ok":true'; then
    echo -e "${GREEN}✅ $endpoint OK${NC}"
    ((PASS_COUNT++))
  else
    echo -e "${RED}❌ $endpoint failed${NC}"
    ((FAIL_COUNT++))
  fi
done

divider
echo -e "${YELLOW}📊 Summary:${NC}"
echo -e "${GREEN}✅ Passed: $PASS_COUNT${NC}"
echo -e "${RED}❌ Failed: $FAIL_COUNT${NC}"

if [ "$FAIL_COUNT" -eq 0 ]; then
  echo -e "${GREEN}🎉 All API endpoints verified successfully.${NC}"
else
  echo -e "${RED}⚠️ Some endpoints failed. Check logs or backend.${NC}"
fi

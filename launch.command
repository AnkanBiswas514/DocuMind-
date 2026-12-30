#!/bin/bash
# DocuMind Launcher for macOS/Linux - Double-click to start everything

set -e

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
BACKEND_DIR="$PROJECT_DIR/backend"
FRONTEND_DIR="$PROJECT_DIR/frontend"

# Colors
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

echo -e "${BLUE}========================================${NC}"
echo -e "${BLUE}  🚀 Starting DocuMind${NC}"
echo -e "${BLUE}========================================${NC}"
echo

# Helper: check if port is in use
port_in_use() {
    lsof -i :$1 >/dev/null 2>&1
}

# Helper: wait for service
wait_for_service() {
    local url=$1
    local name=$2
    local max_attempts=30
    local attempt=0

    echo -ne "${YELLOW}⏳ Waiting for $name...${NC}"
    while [ $attempt -lt $max_attempts ]; do
        if curl -s "$url" >/dev/null 2>&1; then
            echo -e " ${GREEN}✓${NC}"
            return 0
        fi
        sleep 1
        attempt=$((attempt + 1))
        echo -n "."
    done
    echo -e " ${RED}✗ Timeout${NC}"
    return 1
}

# Cleanup on exit
cleanup() {
    echo -e "\n${YELLOW}🛑 Shutting down...${NC}"
    kill $BACKEND_PID $FRONTEND_PID 2>/dev/null
    pkill -f "ollama serve" 2>/dev/null
    exit 0
}
trap cleanup INT TERM EXIT

# Check/start Ollama
if ! port_in_use 11434; then
    echo -e "${YELLOW}📦 Starting Ollama...${NC}"
    ollama serve > /dev/null 2>&1 &
    sleep 2
fi

# Check if model exists, pull if needed
if ! ollama list | grep -q "llama3.1:8b"; then
    echo -e "${YELLOW}📥 Pulling llama3.1:8b model (first run only)...${NC}"
    ollama pull llama3.1:8b
fi

# Start Backend
echo -e "${BLUE}🔧 Starting Backend...${NC}"
cd "$BACKEND_DIR"
if [ ! -d "venv" ]; then
    python3 -m venv venv
fi
source venv/bin/activate
pip install -q -r requirements.txt 2>/dev/null

if [ ! -f .env ]; then
    cp .env.example .env
    echo -e "${YELLOW}⚠️  Edit backend/.env with your LLM settings${NC}"
fi

# Start backend in background
uvicorn app.main:app --reload > backend.log 2>&1 &
BACKEND_PID=$!
echo "Backend PID: $BACKEND_PID"

# Wait for backend
wait_for_service "http://localhost:8000/api/health" "Backend"

# Start Frontend
echo -e "${BLUE}🎨 Starting Frontend...${NC}"
cd "$FRONTEND_DIR"
if [ ! -d "node_modules" ]; then
    npm install --prefer-offline 2>/dev/null
fi

npm run dev > frontend.log 2>&1 &
FRONTEND_PID=$!
echo "Frontend PID: $FRONTEND_PID"

# Wait for frontend
wait_for_service "http://localhost:5173" "Frontend"

# Open browser
echo -e "${GREEN}✅ DocuMind is ready! Opening browser...${NC}"
open http://localhost:5173

echo -e "${GREEN}✅ DocuMind running! Press Ctrl+C to stop.${NC}"
echo -e "   Frontend: ${BLUE}http://localhost:5173${NC}"
echo -e "   Backend API: ${BLUE}http://localhost:8000/docs${NC}"
echo -e "   Logs: ${YELLOW}backend/backend.log${NC} | ${YELLOW}frontend/frontend.log${NC}"

# Keep script running
wait $BACKEND_PID $FRONTEND_PID
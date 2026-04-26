#!/bin/bash
# ═══════════════════════════════════════════════
# XAU MANIA — VPS Installation Script
# Run: chmod +x install.sh && ./install.sh
# ═══════════════════════════════════════════════
set -e

echo "═══════════════════════════════════════════════"
echo "   XAU MANIA — Installing..."
echo "═══════════════════════════════════════════════"

# 1. System dependencies
echo "[1/4] Installing system packages..."
sudo apt-get update -qq
sudo apt-get install -y -qq python3 python3-venv python3-pip sqlite3

# 2. Create virtual environment
echo "[2/4] Creating virtual environment..."
python3 -m venv venv
source venv/bin/activate

# 3. Install Python packages
echo "[3/4] Installing Python dependencies..."
pip install --upgrade pip -q
pip install -r requirements.txt -q

# 4. Setup .env if not exists
echo "[4/4] Checking .env configuration..."
if [ ! -f .env ]; then
    cp .env.example .env
    echo ""
    echo "⚠️  IMPORTANT: Edit .env with your API keys!"
    echo "    nano .env"
    echo ""
fi

echo ""
echo "═══════════════════════════════════════════════"
echo "   ✅ Installation Complete!"
echo "═══════════════════════════════════════════════"
echo ""
echo "Next steps:"
echo "  1. Edit .env:     nano .env"
echo "  2. Run agent:     source venv/bin/activate && python main.py"
echo "  3. Or use pm2:    pm2 start ecosystem.config.js"
echo ""

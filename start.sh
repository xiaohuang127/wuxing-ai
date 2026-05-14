#!/bin/bash
# 五行艾灸智能助手 - 一键启动脚本

cd "$(dirname "$0")"

echo "=================================="
echo "  🌿 五行艾灸智能助手启动器"
echo "=================================="
echo ""

# 检查 Python
if ! command -v python3 &> /dev/null; then
    echo "❌ 错误：未找到 python3"
    echo "   请安装 Python 3.8 或更高版本"
    exit 1
fi

# 检查 Flask
if ! python3 -c "import flask" 2>/dev/null; then
    echo "📦 正在安装 Flask..."
    python3 -m pip install --break-system-packages flask 2>/dev/null || \
    python3 -m pip install --user flask 2>/dev/null || \
    pip3 install flask 2>/dev/null

    if ! python3 -c "import flask" 2>/dev/null; then
        echo "❌ Flask 安装失败"
        echo "   请手动运行: pip3 install flask"
        exit 1
    fi
    echo "✅ Flask 安装成功"
fi

# 检查文件
if [ ! -f "web_app.py" ]; then
    echo "❌ 错误：找不到 web_app.py"
    exit 1
fi

if [ ! -f "五行艾灸知识库.json" ]; then
    echo "❌ 错误：找不到 五行艾灸知识库.json"
    exit 1
fi

if [ ! -d "templates" ]; then
    echo "❌ 错误：找不到 templates 目录"
    exit 1
fi

# 停止旧进程
pkill -f "web_app.py" 2>/dev/null
sleep 1

# 启动服务
echo ""
echo "🚀 正在启动服务..."
echo ""

# 使用 nohup 让服务在后台持续运行，关闭终端也不会停止
nohup python3 web_app.py > web_app.log 2>&1 &
PID=$!
sleep 3

# 检查服务是否启动成功
if curl -s -o /dev/null -w "%{http_code}" http://localhost:8080/ | grep -q "200"; then
    echo "✅ 服务启动成功！"
    echo ""
    echo "📱 请在浏览器打开："
    echo "   http://localhost:8080"
    echo ""
    echo "💡 提示："
    echo "   - 服务已在后台运行，关闭终端不会停止"
    echo "   - 日志保存在 web_app.log"
    echo "   - 如需停止服务，运行: pkill -f web_app.py"
    echo ""

    # 尝试自动打开浏览器（macOS）
    if command -v open &> /dev/null; then
        open "http://localhost:8080"
    fi
else
    # 检查日志
    echo "⚠️  服务可能未正常启动，查看日志："
    tail -20 web_app.log
fi

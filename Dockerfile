# 使用轻量级 Python 3.11 镜像
FROM python:3.11-slim

WORKDIR /app

# 提前安装依赖，利用 Docker 缓存层
# 兼容标准 pip 直接从您的 pyproject.toml 安装依赖
COPY pyproject.toml .
COPY .env .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir . || \
    pip install --no-cache-dir "flask>=3.1.3" "requests>=2.34.2"

# 复制您的主程序代码（确保文件名与您的实际文件名一致）
COPY aipay_simulator.py .

# 暴露模拟器运行的端口
EXPOSE 5050

# 启动模拟服务 (启用 Python 缓冲输出以实时在 docker logs 中查看日志)
ENV PYTHONUNBUFFERED=1
CMD ["python", "aipay_simulator.py"]
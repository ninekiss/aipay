# AI Pay

AI Pay 是一个基于 Flask 的模拟支付系统，旨在帮助开发者测试和调试与 New-API 的支付集成。它提供了一个简单的接口来模拟支付请求，并将结果返回给 New-API，以验证支付流程的正确性。

## 功能特点
- 模拟支付请求：接受来自 New-API 的支付请求，并根据预设的规则返回成功或失败的结果。
- 易于配置：通过环境变量配置安全密钥、New-API 地址和管理员令牌等参数。
- 适用于开发和测试阶段：帮助开发者在没有真实支付环境的情况下验证支付流程。

## 安装和运行
1. 克隆仓库并进入项目目录：
```bash
git clone
cd aipay
```

2. 安装依赖：
```bash
uv sync
```

3. 配置环境变量：
复制 `.env.example` 文件为 `.env`，并根据实际情况修改其中的配置项：
```bash
cp .env.example .env
``` 
编辑 `.env` 文件，设置以下参数：
- `PORT`: Flask 运行端口，默认为 5050。
- `NEW_API_ADMIN_TOKEN`: 从 New-API 后台获取的系统访问令牌。
- `SECURITY_KEY`: 易支付 MD5 签名密钥，必须与 New-API 后台设置一致。
- `NEW_API_BASE_URL`: 您的 New-API 运行地址，默认为 `http://new-api:3000/`。
- `NEW_API_ADMIN_USER_ID`: 管理员的用户ID，通常为 1。
4. 运行模拟器：
```bash
uv run aipay_simulator.py
```
## 使用 docker compose
**确保您已经安装了 Docker 和 Docker Compose。**
运行以下命令来启动 AI Pay 模拟器：
```bash
docker compose up -d
```


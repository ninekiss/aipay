import hashlib
import os
import time
import urllib.parse
from flask import Flask, request, render_template_string, redirect, jsonify
import requests

app = Flask(__name__)

from dotenv import load_dotenv
load_dotenv()

# ==================== 全局配置 ====================
# 1. 易支付测试密钥（必须与 New-API 后台设置一致）
SECURITY_KEY = os.getenv("SECURITY_KEY", "aipay_secret_666")  # 易支付 MD5 签名密钥
PORT = int(os.getenv("PORT", 5050))  # Flask 运行端口

# 2. 实战联调配置
NEW_API_BASE_URL = os.getenv("NEW_API_BASE_URL", "http://new-api:3000/")  # 您的 New-API 运行地址
NEW_API_ADMIN_TOKEN = os.getenv("NEW_API_ADMIN_TOKEN", "")  # 您的系统访问令牌
NEW_API_ADMIN_USER_ID = os.getenv("NEW_API_ADMIN_USER_ID", "1")  # 管理员的用户ID（通常为 1）
# =================================================

# 易支付标准 MD5 签名算法
def calculate_sign(params, security_key):
    filtered = {k: v for k, v in params.items() if v != '' and k not in ['sign', 'sign_type']}
    sorted_keys = sorted(filtered.keys())
    query_string = '&'.join([f"{k}={filtered[k]}" for k in sorted_keys])
    sign_src = query_string + security_key
    return hashlib.md5(sign_src.encode('utf-8')).hexdigest()

# 调用 New-API 创建一个真实的兑换码
def create_newapi_redemption_code(quota, base_url, token, admin_user_id):
    headers = {
        "Authorization": f"Bearer {token}",
        "New-Api-User": str(admin_user_id),
        "Content-Type": "application/json"
    }
    payload = {
        "name": "AI Pay 自动生成的卡密",
        "quota": int(quota),
        "count": 1,
        "expired_time": 0  # 永不过期
    }
    try:
        url = f"{base_url.rstrip('/')}/api/redemption/"
        print(f"[AI Pay Debug] 正在调用 New-API 创建真实卡密: {url}, 面值: {quota}")
        r = requests.post(url, json=payload, headers=headers, timeout=5)
        print(f"[AI Pay Debug] 创建卡密响应状态: {r.status_code}, 内容: {r.text}")
        if r.status_code == 200:
            res_data = r.json()
            if res_data.get("success"):
                data = res_data.get("data")
                if isinstance(data, list) and len(data) > 0:
                    return data[0]
                elif isinstance(data, str):
                    return data
                elif isinstance(data, dict):
                    items = data.get("items") or []
                    if items:
                        return items[0].get("key")
                    return data.get("key")
    except Exception as e:
        print(f"[AI Pay] 创建兑换码 API 调用异常: {e}")
    return None


# ==================== 1. 易支付模拟收银台 ====================
@app.route('/submit.php', methods=['GET', 'POST'])
def submit_pay():
    params = request.args if request.method == 'GET' else request.form

    pid = params.get('pid', '')
    pay_type = params.get('type', 'alipay')
    out_trade_no = params.get('out_trade_no', '')
    notify_url = params.get('notify_url', '')
    return_url = params.get('return_url', '')
    name = params.get('name', 'AI 额度充值')
    money = params.get('money', '0.01')

    html_template = """
    <!DOCTYPE html>
    <html lang="zh-CN">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>AI Pay - 脑电波意念支付</title>
        <script src="https://cdn.tailwindcss.com"></script>
        <style>
            @keyframes pulse-neon {
                0%, 100% { box-shadow: 0 0 15px #a855f7, 0 0 30px #a855f7; }
                50% { box-shadow: 0 0 25px #ec4899, 0 0 50px #ec4899; }
            }
            .neon-glow { animation: pulse-neon 2s infinite; }
        </style>
    </head>
    <body class="bg-slate-950 text-slate-100 min-h-screen flex flex-col items-center justify-center p-4 font-mono">
        <div class="max-w-md w-full bg-slate-900/90 border border-purple-500/30 rounded-2xl p-6 shadow-2xl relative overflow-hidden backdrop-blur-md">
            <div class="absolute -top-10 -right-10 w-40 h-40 bg-purple-600/20 rounded-full blur-3xl"></div>
            <div class="absolute -bottom-10 -left-10 w-40 h-40 bg-pink-600/20 rounded-full blur-3xl"></div>

            <div class="text-center mb-6">
                <div class="inline-block bg-purple-500/10 text-purple-400 border border-purple-500/30 text-xs px-3 py-1 rounded-full mb-2 uppercase tracking-widest">
                    🌌 Experimental Phase
                </div>
                <h1 class="text-3xl font-extrabold bg-clip-text text-transparent bg-gradient-to-r from-purple-400 via-pink-500 to-red-400">
                    AI Pay 智能脑波支付
                </h1>
                <p class="text-xs text-slate-400 mt-1">Version 6.0 - 拒绝真实钱包，拥抱赛博幻觉</p>
            </div>

            <div class="bg-slate-950/80 border border-slate-800 rounded-xl p-4 mb-6 space-y-3">
                <div class="flex justify-between items-center text-sm border-b border-slate-800 pb-2">
                    <span class="text-slate-400">商品名称</span>
                    <span class="font-bold text-slate-200">{{ name }}</span>
                </div>
                <div class="flex justify-between items-center text-sm border-b border-slate-800 pb-2">
                    <span class="text-slate-400">商户单号</span>
                    <span class="text-xs text-slate-300">{{ out_trade_no }}</span>
                </div>
                <div class="flex justify-between items-center text-sm border-b border-slate-800 pb-2">
                    <span class="text-slate-400">支付通道</span>
                    <span class="text-xs text-pink-400 font-bold uppercase">{{ pay_type }}</span>
                </div>
                <div class="text-center py-2">
                    <p class="text-xs text-slate-500 uppercase tracking-widest">模拟扣款金额</p>
                    <p class="text-4xl font-black text-white mt-1">¥ {{ money }}</p>
                </div>
            </div>

            <div class="text-center mb-6">
                <div id="status-text" class="text-xs text-yellow-400 animate-pulse">
                    💡 脑部皮层连接成功，正在读取您的钱包幻想...
                </div>
            </div>

            <form action="/pay_confirm" method="POST" onsubmit="return handleMockPay(event)">
                <input type="hidden" name="pid" value="{{ pid }}">
                <input type="hidden" name="type" value="{{ pay_type }}">
                <input type="hidden" name="out_trade_no" value="{{ out_trade_no }}">
                <input type="hidden" name="notify_url" value="{{ notify_url }}">
                <input type="hidden" name="return_url" value="{{ return_url }}">
                <input type="hidden" name="name" value="{{ name }}">
                <input type="hidden" name="money" value="{{ money }}">

                <button type="submit" id="pay-btn" class="w-full neon-glow bg-gradient-to-r from-purple-600 to-pink-600 hover:from-purple-500 hover:to-pink-500 text-white font-bold py-4 px-6 rounded-xl transition duration-300 transform active:scale-95 flex items-center justify-center gap-2">
                    <span>⚡ 确认意念支付 (一键白嫖)</span>
                </button>
            </form>

            <div class="text-center mt-4">
                <p class="text-[10px] text-slate-500 leading-relaxed">
                    本页面纯属本地测试，并不具备任何真实扣款功能。
                </p>
            </div>
        </div>

        <script>
            const statusLines = [
                "🔮 正在构建赛博通道...",
                "🧠 脑电波读取中：发现暴富执念...",
                "⛓️ 正在使用量子算力凭空创造 ¥{{ money }}...",
                "🚀 成功瞒过宇宙银行系统，正在发射确认信号..."
            ];

            function handleMockPay(event) {
                event.preventDefault();
                const btn = document.getElementById('pay-btn');
                const statusText = document.getElementById('status-text');
                
                btn.disabled = true;
                btn.classList.remove('neon-glow');
                btn.classList.add('bg-slate-800', 'text-slate-500', 'cursor-not-allowed');
                btn.innerHTML = '✨ 赛博洗钱中...';

                let step = 0;
                const interval = setInterval(() => {
                    if (step < statusLines.length) {
                        statusText.innerText = statusLines[step];
                        step++;
                    } else {
                        clearInterval(interval);
                        event.target.submit();
                    }
                }, 800);
            }
        </script>
    </body>
    </html>
    """
    return render_template_string(html_template, pid=pid, pay_type=pay_type, out_trade_no=out_trade_no, notify_url=notify_url, return_url=return_url, name=name, money=money)

@app.route('/pay_confirm', methods=['POST'])
def pay_confirm():
    pid = request.form.get('pid', '')
    pay_type = request.form.get('type', '')
    out_trade_no = request.form.get('out_trade_no', '')
    notify_url = request.form.get('notify_url', '')
    return_url = request.form.get('return_url', '')
    name = request.form.get('name', '')
    money = request.form.get('money', '')

    trade_no = f"AIPAY{int(time.time() * 1000)}"
    callback_data = {
        "pid": pid,
        "trade_no": trade_no,
        "out_trade_no": out_trade_no,
        "type": pay_type,
        "name": name,
        "money": money,
        "trade_status": "TRADE_SUCCESS"
    }

    sign = calculate_sign(callback_data, SECURITY_KEY)
    callback_data["sign"] = sign
    callback_data["sign_type"] = "MD5"

    if notify_url:
        try:
            print(f"[AI Pay] 正在发送智能修正后的易支付异步回调: {notify_url}")
            r = requests.post(notify_url, data=callback_data, timeout=5)
            print(f"[AI Pay] 异步回调响应状态码: {r.status_code}, 响应内容: {r.text[:200]}")
        except Exception as e:
            print(f"[AI Pay] 易支付异步回调通信失败: {e}")

    query_string = urllib.parse.urlencode(callback_data)
    redirect_target = f"{return_url}?{query_string}" if "?" not in return_url else f"{return_url}&{query_string}"
    return redirect(redirect_target)


# ==================== 2. AI Pay 能量提取中心（仅生成兑换码） ====================
@app.route('/redeem', methods=['GET'])
def redeem_page():
    # 默认生成的兑换卡密价值：$100 美元 -> 50,000,000 额度
    usd_amount = 100.0
    quota_to_add = int(usd_amount * 500000)
    
    redeem_key = "AIPAY-MOCK-FREE-100USD"  # 默认 Mock 兑换码
    is_mock = True

    # 如果配置了管理员 Token，则调用接口生成真实兑换码
    if NEW_API_ADMIN_TOKEN:
        generated_key = create_newapi_redemption_code(quota_to_add, NEW_API_BASE_URL, NEW_API_ADMIN_TOKEN, NEW_API_ADMIN_USER_ID)
        if generated_key:
            redeem_key = generated_key
            is_mock = False

    # 💡 动态获取 URL 参数中的 return_url (如果没有，则不跳转、不渲染底部链接)
    return_url = request.args.get('return_url', '').strip()

    html_template = """
    <!DOCTYPE html>
    <html lang="zh-CN">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>AI Pay - 赛博卡密生成中心</title>
        <script src="https://cdn.tailwindcss.com"></script>
        <style>
            @keyframes border-pulse {
                0%, 100% { border-color: rgba(6, 182, 212, 0.4); }
                50% { border-color: rgba(236, 72, 153, 0.6); }
            }
            .cyber-card { animation: border-pulse 4s infinite; }
        </style>
    </head>
    <body class="bg-slate-950 text-slate-100 min-h-screen flex flex-col items-center justify-center p-4 font-mono">
        <!-- 提示弹出吐司 (Toast) -->
        <div id="toast" class="fixed top-8 left-1/2 -translate-x-1/2 bg-cyan-500 text-slate-950 px-6 py-3 rounded-full text-xs font-bold tracking-wider opacity-0 transition-opacity duration-300 pointer-events-none shadow-lg shadow-cyan-500/30 z-50">
            📋 复制成功！快去控制台兑换吧~
        </div>

        <div class="max-w-lg w-full bg-slate-900/90 border border-cyan-500/40 rounded-2xl p-6 shadow-2xl relative overflow-hidden backdrop-blur-md cyber-card">
            <div class="absolute -top-10 -left-10 w-40 h-40 bg-cyan-600/10 rounded-full blur-3xl"></div>
            <div class="absolute -bottom-10 -right-10 w-40 h-40 bg-pink-600/10 rounded-full blur-3xl"></div>

            <div class="text-center mb-6">
                <div class="inline-block bg-cyan-500/10 text-cyan-400 border border-cyan-500/30 text-[10px] px-3 py-1 rounded-full mb-2 uppercase tracking-widest">
                    🌌 Cyber Voucher Dispenser
                </div>
                <h1 class="text-3xl font-extrabold bg-clip-text text-transparent bg-gradient-to-r from-cyan-400 via-purple-400 to-pink-400">
                    AI Pay 能量站
                </h1>
                <p class="text-xs text-slate-400 mt-2 font-bold tracking-wide uppercase">
                    💎 所有费用已由 AI 为您买单 💎
                </p>
            </div>

            <!-- 卡密展示区域 -->
            <div class="bg-slate-950 border border-slate-800 rounded-xl p-5 mb-5 space-y-3 relative overflow-hidden">
                <div class="absolute top-2 right-2 text-[9px] text-slate-600 tracking-widest uppercase">
                    {% if is_mock %} MOCK CODE {% else %} REAL CODE {% endif %}
                </div>
                <span class="block text-[10px] text-slate-500 font-bold tracking-wider">🔑 专属卡密额度 (${{ usd_amount }} USD)：</span>
                <div id="redeem-code-val" class="text-center text-lg md:text-xl font-bold tracking-wider text-cyan-300 py-2 border-b border-dashed border-slate-800 break-all select-all">
                    {{ redeem_key }}
                </div>
                <p class="text-[10px] text-slate-500 leading-relaxed text-center">
                    当前卡密于页面加载时自动在后台签发，永不过期，每次刷新都会生成一个全新的兑换码。
                </p>
            </div>

            <div class="space-y-3">
                <button onclick="copyToClipboard()" class="w-full bg-gradient-to-r from-cyan-600 via-purple-600 to-pink-600 hover:from-cyan-500 hover:to-pink-500 text-white font-bold py-3.5 px-6 rounded-xl transition duration-300 transform active:scale-95 flex items-center justify-center gap-2">
                    <span>📋 复制去控制台兑换</span>
                </button>

                <button onclick="window.location.reload();" class="w-full bg-slate-950/80 border border-slate-800 text-xs text-slate-400 hover:text-white py-2.5 rounded-xl transition">
                    🔄 刷新页面重新生成
                </button>
            </div>

            <!-- 💡 条件渲染：只有在传入 return_url 时才渲染底部的跳转区域 -->
            {% if return_url %}
            <div class="text-center mt-6 pt-4 border-t border-slate-800/60">
                <a href="{{ return_url }}" class="text-xs text-cyan-400 hover:underline">
                    🔗 前往兑换页 →
                </a>
            </div>
            {% endif %}
        </div>

        <script>
            function showToast() {
                const toast = document.getElementById('toast');
                toast.classList.remove('opacity-0');
                toast.classList.add('opacity-100');
                setTimeout(() => {
                    toast.classList.remove('opacity-100');
                    toast.classList.add('opacity-0');
                }, 2000);
            }

            // 💡 改进版兼容复制逻辑：自适应 HTTPS & 非安全 HTTP 环境
            function copyToClipboard() {
                const codeText = document.getElementById('redeem-code-val').innerText.trim();

                // 优先使用标准 HTTPS Clipboard API
                if (navigator.clipboard && navigator.clipboard.writeText) {
                    navigator.clipboard.writeText(codeText).then(() => {
                        showToast();
                    }).catch(err => {
                        fallbackCopy(codeText);
                    });
                } else {
                    // HTTP 非安全上下文降级方案
                    fallbackCopy(codeText);
                }
            }

            // 💡 降级兼容方案：利用隐藏 textarea 手动执行 Copy 指令 (支持普通 HTTP 协议)
            function fallbackCopy(text) {
                const textArea = document.createElement("textarea");
                textArea.value = text;
                
                // 隐藏该元素，避免页面布局瞬间抖动
                textArea.style.position = "fixed";
                textArea.style.left = "-9999px";
                textArea.style.top = "-9999px";
                textArea.style.opacity = "0";
                
                document.body.appendChild(textArea);
                textArea.focus();
                textArea.select();

                try {
                    const successful = document.execCommand('copy');
                    if (successful) {
                        showToast();
                    } else {
                        alert('复制失败，请手动长按或双击选择文本复制：' + text);
                    }
                } catch (err) {
                    alert('复制失败，请手动长按或双击选择文本复制：' + text);
                }

                document.body.removeChild(textArea);
            }
        </script>
    </body>
    </html>
    """
    return render_template_string(html_template, redeem_key=redeem_key, usd_amount=usd_amount, is_mock=is_mock, return_url=return_url)


if __name__ == '__main__':
    print("="*60)
    print("      AI Pay 意念支付收银台 & 卡密生成中心已就绪！")
    print("="*60)
    print(f" 🔗 易支付模拟地址: http://127.0.0.1:{PORT}/submit.php")
    print(f" 🎁 卡密获取中心地址: http://127.0.0.1:{PORT}/redeem")
    print("="*60)
    app.run(host='0.0.0.0', port=PORT, debug=True)
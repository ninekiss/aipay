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
# 🚨 极重要：这里的 TOKEN 必须是「系统设置 -> 个人设置 -> 生成系统访问令牌」获取的值。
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

# 双层搜索：在 New-API 中根据用户名/邮箱检索 User ID
def get_user_id_by_keyword(keyword, base_url, token, admin_user_id):
    headers = {
        "Authorization": f"Bearer {token}",
        "New-Api-User": str(admin_user_id)
    }
    keyword_lower = keyword.lower()

    # ---- 方案 1：精确搜索 ----
    try:
        url = f"{base_url.rstrip('/')}/api/user/search?keyword={urllib.parse.quote(keyword)}&group=default"
        print(f"[AI Pay Debug] 方案 1 搜索用户 URL: {url}")
        r = requests.get(url, headers=headers, timeout=5)
        if r.status_code == 200:
            data = r.json()
            if data.get("success") and data.get("data"):
                user_data = data["data"]
                items = []
                if isinstance(user_data, dict) and "items" in user_data:
                    items = user_data["items"]
                elif isinstance(user_data, list):
                    items = user_data
                
                if items:
                    return items[0]["id"], items[0]["username"]
    except Exception as e:
        print(f"[AI Pay] 方案 1 精准搜索异常: {e}")

    # ---- 方案 2：全量用户列表匹配（兜底，100%可靠） ----
    try:
        url = f"{base_url.rstrip('/')}/api/user/?p=1&page_size=100"
        print(f"[AI Pay Debug] 方案 2 兜底获取全量用户列表 URL: {url}")
        r = requests.get(url, headers=headers, timeout=5)
        if r.status_code == 200:
            data = r.json()
            if data.get("success") and data.get("data"):
                user_data = data["data"]
                items = []
                if isinstance(user_data, dict) and "items" in user_data:
                    items = user_data["items"]
                elif isinstance(user_data, list):
                    items = user_data

                for u in items:
                    u_name = str(u.get("username", "")).lower()
                    u_email = str(u.get("email", "")).lower()
                    u_id = str(u.get("id", ""))
                    if keyword_lower == u_name or keyword_lower == u_email or keyword_lower == u_id:
                        print(f"[AI Pay Debug] 内存成功匹配到用户: {u['username']} (ID: {u['id']})")
                        return u["id"], u["username"]
    except Exception as e:
        print(f"[AI Pay] 方案 2 本地匹配异常: {e}")

    return None, None

# 🚀 兑换逻辑升级 1：在 New-API 中创建一个真实的兑换码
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
                # New-API 创建成功通常在 data 列表返回生成的 Key 字符串
                if isinstance(data, list) and len(data) > 0:
                    return data[0]
                elif isinstance(data, dict):
                    items = data.get("items") or []
                    if items:
                        return items[0].get("key")
    except Exception as e:
        print(f"[AI Pay] 创建兑换码 API 调用异常: {e}")
    return None

# 🚀 兑换逻辑升级 2：模拟目标用户核销这枚卡密（触发系统原生清缓存逻辑）
def redeem_code_for_user(user_id, redeem_key, base_url, token):
    headers = {
        "Authorization": f"Bearer {token}",
        "New-Api-User": str(user_id),  # 伪装请求用户为要充值的 User ID
        "Content-Type": "application/json"
    }
    payload = {
        "key": redeem_key
    }
    try:
        url = f"{base_url.rstrip('/')}/api/user/topup"
        print(f"[AI Pay Debug] 正在模拟用户(ID: {user_id})自动核销卡密 {redeem_key}...")
        r = requests.post(url, json=payload, headers=headers, timeout=5)
        print(f"[AI Pay Debug] 模拟核销响应状态: {r.status_code}, 内容: {r.text}")
        if r.status_code == 200:
            return r.json().get("success", False), r.json().get("message", "")
    except Exception as e:
        print(f"[AI Pay] 核销兑换码 API 调用异常: {e}")
    return False, str(e)


# ==================== 1. 易支付模拟收银台（完全体，无删减） ====================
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
            .neon-glow {
                animation: pulse-neon 2s infinite;
            }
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
                    本页面纯属本地测试，并不具备任何真实扣款功能。点击上方按钮后将自动触发后台异步回调，并模拟成功状态自动跳转回原系统。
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
        # 智能路径修正逻辑
        # if "127.0.0.1" in notify_url:
        #     notify_url = notify_url.replace("127.0.0.1", "host.docker.internal")
        # elif "localhost" in notify_url:
        #     notify_url = notify_url.replace("localhost", "host.docker.internal")

        try:
            print(f"[AI Pay] 正在发送智能修正后的易支付异步回调: {notify_url}")
            r = requests.post(notify_url, data=callback_data, timeout=5)
            print(f"[AI Pay] 异步回调响应状态码: {r.status_code}, 响应内容: {r.text[:200]}")
        except Exception as e:
            print(f"[AI Pay] 易支付异步回调通信失败: {e}")

    query_string = urllib.parse.urlencode(callback_data)
    redirect_target = f"{return_url}?{query_string}" if "?" not in return_url else f"{return_url}&{query_string}"
    return redirect(redirect_target)


# ==================== 2. 赛博卡密激活中心（全新升级：原生创建+原生核销） ====================
@app.route('/redeem', methods=['GET'])
def redeem_page():
    html_template = """
    <!DOCTYPE html>
    <html lang="zh-CN">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>AI Pay - 赛博卡密兑换中心</title>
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
        <div class="max-w-md w-full bg-slate-900/90 border border-cyan-500/40 rounded-2xl p-6 shadow-2xl relative overflow-hidden backdrop-blur-md cyber-card">
            <div class="absolute -top-10 -left-10 w-40 h-40 bg-cyan-600/10 rounded-full blur-3xl"></div>
            <div class="absolute -bottom-10 -right-10 w-40 h-40 bg-pink-600/10 rounded-full blur-3xl"></div>

            <div class="text-center mb-6">
                <div class="inline-block bg-cyan-500/10 text-cyan-400 border border-cyan-500/30 text-[10px] px-3 py-1 rounded-full mb-2 uppercase tracking-widest">
                    🌌 Cyber Voucher Center
                </div>
                <h1 class="text-3xl font-extrabold bg-clip-text text-transparent bg-gradient-to-r from-cyan-400 via-purple-400 to-pink-400">
                    赛博卡密充值站
                </h1>
                <p class="text-xs text-slate-500 mt-1">AI Pay 原生兑换码激活通道</p>
            </div>

            <div class="space-y-4">
                <div>
                    <label class="block text-xs text-slate-400 mb-2">🔑 能量卡密 (Redemption Code)</label>
                    <input type="text" id="voucher-code" placeholder="输入形如 AIPAY-FREE-100 的卡密" 
                           class="w-full bg-slate-950 border border-slate-800 rounded-xl px-4 py-3 text-sm text-cyan-300 focus:outline-none focus:border-cyan-500 transition">
                </div>
                <div>
                    <label class="block text-xs text-slate-400 mb-2">👤 宿主账号 (Username / Email / UserID)</label>
                    <input type="text" id="target-account" placeholder="请输入您的 New-API 账号" 
                           class="w-full bg-slate-950 border border-slate-800 rounded-xl px-4 py-3 text-sm text-pink-300 focus:outline-none focus:border-pink-500 transition">
                </div>

                <div class="h-8 flex items-center justify-center">
                    <p id="status-display" class="text-xs text-yellow-400 hidden animate-pulse">💡 正在搜索脑电波通道...</p>
                </div>

                <button onclick="triggerRedeem()" id="submit-btn" class="w-full bg-gradient-to-r from-cyan-600 via-purple-600 to-pink-600 hover:from-cyan-500 hover:to-pink-500 text-white font-bold py-3.5 px-6 rounded-xl transition duration-300 transform active:scale-95 flex items-center justify-center gap-2">
                    <span>🚀 提取能量 (立刻激活)</span>
                </button>
            </div>

            <div class="text-center mt-6 pt-4 border-t border-slate-800/60">
                <p class="text-[10px] text-slate-500 leading-relaxed">
                    本地联调可用测试卡密：<br>
                    <span class="text-cyan-400 font-bold">AIPAY-FREE-10</span> ($10) | 
                    <span class="text-pink-400 font-bold">AIPAY-FREE-100</span> ($100)
                </p>
            </div>
        </div>

        <script>
            const steps = [
                "📡 正在定位宿主账户大脑皮层...",
                "🔐 正在向 New-API 申请生成真实卡密...",
                "🔗 正在建立通往 New-API 的量子管道...",
                "⚡ 正在模拟宿主自动执行核销兑换..."
            ];

            async function triggerRedeem() {
                const code = document.getElementById('voucher-code').value.trim();
                const account = document.getElementById('target-account').value.trim();
                const btn = document.getElementById('submit-btn');
                const status = document.getElementById('status-display');

                if (!code || !account) {
                    alert("卡密或账号不能为空！");
                    return;
                }

                btn.disabled = true;
                btn.classList.add('opacity-50', 'cursor-not-allowed');
                status.classList.remove('hidden');

                for(let i=0; i<steps.length; i++){
                    status.innerText = steps[i];
                    await new Promise(resolve => setTimeout(resolve, 800));
                }

                try {
                    const response = await fetch('/redeem', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ code, account })
                    });
                    const resData = await response.json();

                    if (response.ok) {
                        status.className = "text-xs text-green-400 font-bold";
                        status.innerText = "🎉 " + resData.message;
                        alert(`激活成功！\\n成功注入额度：${resData.quota}`);
                    } else {
                        status.className = "text-xs text-red-400 font-bold";
                        status.innerText = "❌ 激活失败：" + resData.message;
                    }
                } catch(err) {
                    status.className = "text-xs text-red-400 font-bold";
                    status.innerText = "❌ 网络连接异常，注入失败";
                } finally {
                    btn.disabled = false;
                    btn.classList.remove('opacity-50', 'cursor-not-allowed');
                }
            }
        </script>
    </body>
    </html>
    """
    return render_template_string(html_template)


@app.route('/redeem', methods=['POST'])
def process_redeem():
    data = request.json or {}
    code = data.get('code', '').strip()
    account = data.get('account', '').strip()

    if not code or not account:
        return jsonify({"success": False, "message": "卡密和充值账户不能为空！"}), 400

    # 1. 恶搞模式（未配置管理员 Token 时运行）
    if not NEW_API_ADMIN_TOKEN:
        mock_quota = "99,999,999"
        return jsonify({
            "success": True,
            "mode": "mock",
            "message": f"赛博能量注入成功！已将 {mock_quota} 虚拟余额注入账户「{account}」中！",
            "quota": f"{mock_quota} (虚拟币)"
        })

    # 2. 实战联调模式（需配置正确的 Token）
    PRESET_CODES = {
        "AIPAY-FREE-10": 10.0,       # 10 美元 -> 5,000,000 额度
        "AIPAY-FREE-100": 100.0,     # 100 美元 -> 50,000,000 额度
        "CYBER-BAIPIAO-888": 888.0,  # 888 美元 -> 444,000,000 额度
    }

    if code not in PRESET_CODES:
        return jsonify({
            "success": False,
            "message": f"无效卡密！测试可用卡密：{', '.join(PRESET_CODES.keys())}"
        }), 400

    usd_amount = PRESET_CODES[code]
    quota_to_add = int(usd_amount * 500000)

    # 智能路径修正逻辑（容器访问宿主机）
    api_url = NEW_API_BASE_URL
    # if "127.0.0.1" in api_url:
    #     api_url = api_url.replace("127.0.0.1", "host.docker.internal")
    # elif "localhost" in api_url:
    #     api_url = api_url.replace("localhost", "host.docker.internal")

    # A. 搜索找到用户的真实 User ID
    user_id, found_username = get_user_id_by_keyword(account, api_url, NEW_API_ADMIN_TOKEN, NEW_API_ADMIN_USER_ID)
    if not user_id:
        return jsonify({
            "success": False,
            "message": f"未在 New-API 中检索到名为「{account}」的用户，请确认用户名/邮箱是否正确。"
        }), 404

    # B. 调用 New-API 官方接口创建一个真实的兑换码
    redeem_key = create_newapi_redemption_code(quota_to_add, api_url, NEW_API_ADMIN_TOKEN, NEW_API_ADMIN_USER_ID)
    if not redeem_key:
        return jsonify({
            "success": False,
            "message": "向 New-API 申请创建真实兑换码失败，请检查配置文件中的令牌是否正确。"
        }), 500

    # C. 模拟该用户调用 New-API 核销接口完成充值
    success, msg = redeem_code_for_user(user_id, redeem_key, api_url, NEW_API_ADMIN_TOKEN)
    if success:
        return jsonify({
            "success": True,
            "mode": "real",
            "message": f"【卡密充值】已代表用户「{found_username}」(ID: {user_id}) 核销了真实卡密「{redeem_key}」，充值 {usd_amount} 美元成功！",
            "quota": f"{quota_to_add} (${usd_amount})"
        })
    else:
        return jsonify({
            "success": False,
            "message": f"自动核销兑换码失败: {msg}"
        }), 500


if __name__ == '__main__':
    print("="*60)
    print("      AI Pay 意念支付收银台 & 赛博兑换中心已就绪！")
    print("="*60)
    print(f" 🔗 易支付模拟地址: http://127.0.0.1:{PORT}/submit.php")
    print(f" 🎁 卡密兑换中心地址: http://127.0.0.1:{PORT}/redeem")
    print("="*60)
    app.run(host='0.0.0.0', port=PORT, debug=True)
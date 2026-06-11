"""
飞书 Webhook 模式机器人 - 使用 Flask + ngrok 内网穿透
无需公网 IP，通过 ngrok 暴露本地 HTTP 服务给飞书
"""
import asyncio
import json
import threading
from flask import Flask, request, jsonify
from pyngrok import ngrok

from app.agent.manus import Manus
from app.logger import logger

# ============ 配置区 ============
APP_ID = "cli_aa9d012c86b85cb3"
APP_SECRET = "zRWUs4zHuMyDT5kXGLmDghUJnfZJo6Ht"
PORT = 8080
# ===============================

app = Flask(__name__)


async def call_agent(user_text: str) -> str:
    agent = await Manus.create()
    try:
        await agent.run(user_text)
        if hasattr(agent, "messages") and agent.messages:
            return agent.messages[-1].content
        return "Agent 处理完毕，未返回文本。"
    except Exception as e:
        logger.error(f"Agent 异常: {e}")
        return f"处理异常: {e}"
    finally:
        await agent.cleanup()


def send_reply(message_id: str, text: str) -> bool:
    """通过飞书 API 回复消息"""
    import lark_oapi as lark
    from lark_oapi.api.im.v1 import ReplyMessageRequest, ReplyMessageRequestBody

    client = lark.Client.builder() \
        .app_id(APP_ID) \
        .app_secret(APP_SECRET) \
        .build()

    if len(text) > 15000:
        text = text[:15000] + "…(已截断)"

    reply_content = json.dumps({"text": text})
    req = ReplyMessageRequest.builder() \
        .message_id(message_id) \
        .request_body(
            ReplyMessageRequestBody.builder()
                .msg_type("text")
                .content(reply_content)
                .build()
        ) \
        .build()

    resp = client.im.v1.message.reply(req)
    return resp.code == 0


@app.route("/", methods=["GET", "POST", "PUT", "DELETE"])
@app.route("/<path:subpath>", methods=["GET", "POST", "PUT", "DELETE"])
def feishu_callback(subpath=""):
    """飞书事件回调端点"""
    # 先记录所有原始请求信息
    raw_data = request.get_data(as_text=True)
    logger.info(f"[回调] 收到请求: headers={dict(request.headers)}")
    logger.info(f"[回调] 原始body(前500): {raw_data[:500]}")

    body = request.get_json(force=True)
    logger.info(f"[回调] 解析后JSON: {json.dumps(body, ensure_ascii=False)[:500]}")

    # URL 验证（首次配置 webhook 时飞书会发 challenge）
    if body.get("type") == "url_verification":
        challenge = body.get("challenge", "")
        logger.info(f"URL 验证请求，challenge: {challenge}")
        return jsonify({"challenge": challenge})

    # 处理事件
    event = body.get("event", {})
    event_type = body.get("header", {}).get("event_type", "")

    if event_type != "im.message.receive_v1":
        logger.info(f"收到非消息事件: {event_type}")
        return jsonify({"code": 0})

    message = event.get("message", {})
    msg_type = message.get("message_type", "")

    # 过滤非文本消息
    if msg_type != "text":
        return jsonify({"code": 0})

    try:
        user_text = json.loads(message.get("content", "{}")).get("text", "").strip()
    except json.JSONDecodeError:
        return jsonify({"code": 0})

    if not user_text:
        return jsonify({"code": 0})

    sender_type = event.get("sender", {}).get("sender_type", "")
    if sender_type == "bot":
        return jsonify({"code": 0})

    logger.info(f"收到消息: {user_text}")

    # 调用 Agent 处理
    loop = asyncio.new_event_loop()
    try:
        reply = loop.run_until_complete(call_agent(user_text))
    finally:
        loop.close()

    # 回复
    message_id = message.get("message_id", "")
    if send_reply(message_id, reply):
        logger.info("回复成功")
    else:
        logger.error("回复失败")

    return jsonify({"code": 0})


def start_flask():
    app.run(host="0.0.0.0", port=PORT, debug=False, use_reloader=False)


def main():
    # ========== 启动 ngrok 隧道 ==========
    # 首次使用需要 ngrok authtoken，免费注册: https://dashboard.ngrok.com/signup
    # 如果不设置 token，pyngrok 使用匿名连接，每次重启 URL 会变
    print("=== 正在启动 ngrok 隧道 ===")
    try:
        tunnel = ngrok.connect(PORT, "http")
        public_url = tunnel.public_url
        print(f"ngrok 公网地址: {public_url}")
        print(f"请将飞书事件回调 URL 设置为: {public_url}/")
    except Exception as e:
        print(f"ngrok 启动失败: {e}")
        print("尝试使用 pyngrok 匿名模式...")
        # 如果是因为 auth 问题，设置 auth_token
        # ngrok.set_auth_token("你的ngrok_token")
        tunnel = ngrok.connect(PORT, "http")
        public_url = tunnel.public_url
        print(f"ngrok 公网地址: {public_url}")

    print(f"\n{'='*60}")
    print(f"飞书 Webhook 配置步骤：")
    print(f"1. 打开飞书开放平台 → 你的应用 → 事件与回调")
    print(f"2. 订阅模式选「将事件发送至开发者服务器」")
    print(f"3. Request URL 填: {public_url}/")
    print(f"4. 添加事件: im.message.receive_v1")
    print(f"5. 保存 → 发布")
    print(f"{'='*60}\n")

    # ========== 启动 Flask 服务器 ==========
    flask_thread = threading.Thread(target=start_flask, daemon=True)
    flask_thread.start()
    print(f"Flask 服务器已启动在 http://0.0.0.0:{PORT}")
    print("等待飞书事件回调...")

    # 保持主线程运行
    try:
        flask_thread.join()
    except KeyboardInterrupt:
        print("\n正在关闭...")
        ngrok.disconnect(public_url)


if __name__ == "__main__":
    main()

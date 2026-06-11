import asyncio
import json
import lark_oapi as lark
from lark_oapi.api.im.v1 import (
    P2ImMessageReceiveV1,
    ReplyMessageRequest,
    ReplyMessageRequestBody,
)
from app.agent.manus import Manus
from app.logger import logger

# ============ 配置区 ============
APP_ID = "cli_aa9d012c86b85cb3"
APP_SECRET = "zRWUs4zHuMyDT5kXGLmDghUJnfZJo6Ht"
# ===============================

# 用于调用飞书 API 的客户端（发送回复消息）
client = lark.Client.builder() \
    .app_id(APP_ID) \
    .app_secret(APP_SECRET) \
    .build()


async def call_agent(user_text: str) -> str:
    """调用 OpenManus Agent 处理用户消息，返回回复文本"""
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


def on_message(data: P2ImMessageReceiveV1) -> None:
    """飞书长连接收到消息时的回调（同步函数）"""
    event = data.event
    message = event.message

    # 忽略机器人自己的消息，防止死循环
    sender_type = getattr(getattr(event, 'sender', None), 'sender_type', '')
    if sender_type == 'bot':
        return

    # 只处理文本消息
    if message.msg_type != "text":
        return

    # 解析消息内容（飞书消息 content 是 JSON 字符串）
    try:
        user_text = json.loads(message.content).get("text", "").strip()
    except (json.JSONDecodeError, AttributeError):
        return

    if not user_text:
        return

    logger.info(f"收到消息: {user_text}")

    # 同步回调中调用异步 Agent：创建独立事件循环
    loop = asyncio.new_event_loop()
    try:
        reply = loop.run_until_complete(call_agent(user_text))
    finally:
        loop.close()

    # 飞书单条消息上限约 20000 字符，留一些余量
    if len(reply) > 15000:
        reply = reply[:15000] + "…(已截断)"

    # 通过飞书 API 回复消息
    reply_content = json.dumps({"text": reply})
    req = ReplyMessageRequest.builder() \
        .message_id(message.message_id) \
        .request_body(
            ReplyMessageRequestBody.builder()
                .msg_type("text")
                .content(reply_content)
                .build()
        ) \
        .build()

    resp = client.im.v1.message.reply(req)
    if resp.code == 0:
        logger.info("回复成功")
    else:
        logger.error(f"回复失败: code={resp.code}, msg={resp.msg}")


def main():
    # 注册事件处理器：接收消息 v2.0
    event_handler = lark.EventDispatcherHandler.builder("", "") \
        .register_p2_im_message_receive_v1(on_message) \
        .build()

    logger.info("正在建立飞书长连接...")
    print("=== 飞书机器人启动中 ===")

    ws_client = lark.ws.Client(
        APP_ID,
        APP_SECRET,
        event_handler=event_handler,
        log_level=lark.LogLevel.DEBUG,
    )
    ws_client.start()


if __name__ == "__main__":
    main()

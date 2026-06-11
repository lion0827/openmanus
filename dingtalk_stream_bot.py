import asyncio
import dingtalk_stream
from app.agent.manus import Manus
from app.logger import logger

# ============ 配置区（已填入你的凭证）============
CLIENT_ID = "dingplycisp4nw1j4pdu"
CLIENT_SECRET = "FB6InLX-8oal_ZwGq_ra4sKFyRp5I34-z_ncWb04l-RnFDss6xgo6gQLyPDeOiLY"
# ===================================================


class AgentBotHandler(dingtalk_stream.ChatbotHandler):
    """处理钉钉机器人的消息，转发给 OpenManus Agent 并回复结果"""

    async def process(self, callback):
        # 1. 解析用户发来的消息
        message = dingtalk_stream.ChatbotMessage.from_dict(callback.data)
        user_text = message.text.content.strip()
        sender_id = callback.headers.sender_id
        logger.info(f"收到消息 [{sender_id}]: {user_text}")

        # 2. 调用 OpenManus Agent 处理
        agent = await Manus.create()
        try:
            await agent.run(user_text)

            # 3. 从对话历史中提取最终回复
            if hasattr(agent, "messages") and agent.messages:
                reply = agent.messages[-1].content
            else:
                reply = "Agent 处理完毕，未返回文本。"
        except Exception as e:
            reply = f"Agent 处理异常: {str(e)}"
            logger.error(reply)
        finally:
            await agent.cleanup()

        # 4. 截断过长回复（钉钉单条消息限制约 5000 字符）
        if len(reply) > 5000:
            reply = reply[:5000] + "…(已截断)"

        # 5. 回复用户
        self.reply_text(reply, message)
        return dingtalk_stream.AckMessage.STATUS_OK, "OK"


def main():
    credential = dingtalk_stream.Credential(CLIENT_ID, CLIENT_SECRET)
    client = dingtalk_stream.DingTalkStreamClient(credential)
    client.register_callback_handler("chat", AgentBotHandler())
    logger.info("Stream 机器人已启动，等待消息...")
    print("=== 如果你看到这行，说明脚本已启动 ===")
    client.start_forever()

if __name__ == "__main__":
    main()
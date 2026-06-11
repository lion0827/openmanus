"""
裸 WebSocket 测试：绕过 lark-oapi SDK，直接连接飞书并 dump 所有收到的数据
"""
import asyncio
import json
import requests
import websockets

APP_ID = "cli_aa9d012c86b85cb3"
APP_SECRET = "zRWUs4zHuMyDT5kXGLmDghUJnfZJo6Ht"


def get_ws_url():
    """通过飞书 API 获取 WebSocket 连接地址（与 SDK 同样的方式）"""
    resp = requests.post(
        "https://open.feishu.cn/callback/ws/endpoint",
        headers={"locale": "zh"},
        json={"AppID": APP_ID, "AppSecret": APP_SECRET},
    )
    data = resp.json()
    print(f"[API] 获取连接地址: code={data['code']}, msg={data.get('msg', '')}")
    if data["code"] != 0:
        raise Exception(f"获取连接地址失败: {data}")
    url = data["data"]["URL"]
    print(f"[API] WebSocket URL: {url}")
    return url


async def main():
    url = get_ws_url()
    print(f"\n[WS] 正在连接...")

    async with websockets.connect(url) as ws:
        print(f"[WS] 已连接!")

        frame_count = 0
        while True:
            try:
                msg = await ws.recv()
                frame_count += 1

                if isinstance(msg, bytes):
                    print(f"\n{'='*60}")
                    print(f"[FRAME #{frame_count}] 长度={len(msg)} bytes")
                    print(f"[FRAME #{frame_count}] HEX (前100字节): {msg[:100].hex()}")
                    print(f"[FRAME #{frame_count}] RAW (前200字节): {msg[:200]}")

                    # 尝试解析为文本
                    try:
                        text = msg.decode('utf-8')
                        print(f"[FRAME #{frame_count}] TEXT: {text[:500]}")
                    except:
                        pass
                else:
                    print(f"\n[FRAME #{frame_count}] TEXT: {msg[:500]}")

            except websockets.ConnectionClosed:
                print("[WS] 连接断开")
                break
            except Exception as e:
                print(f"[WS] 错误: {type(e).__name__}: {e}")
                break


if __name__ == "__main__":
    asyncio.run(main())

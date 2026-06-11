import asyncio
from typing import Any, Dict, List, Optional

import requests
from pydantic import BaseModel, Field

from app.logger import logger
from app.tool.base import BaseTool, ToolResult


class HotItem(BaseModel):
    """单条热榜条目"""
    title: str = Field(description="热榜标题")
    url: str = Field(description="热榜链接")
    heat: str = Field(description="热度")


class ZhihuHotResponse(ToolResult):
    """知乎热榜的结构化返回"""
    items: List[HotItem] = Field(default_factory=list, description="热榜条目列表")

    def format_output(self) -> None:
        """把结果格式化成可读的字符串"""
        if self.error:
            return
        
        lines = ["知乎热榜:"]
        for i, item in enumerate(self.items, 1):
            lines.append(f"{i}. {item.title}")
            lines.append(f"   热度: {item.heat}")
            lines.append(f"   链接: {item.url}")
        self.output = "\n".join(lines)


class ZhihuHot(BaseTool):
    """抓取知乎热榜的工具"""
    
    name: str = "zhihu_hot"
    description: str = """获取知乎当前热榜，返回热榜条目的标题、热度和链接。
    当用户想了解知乎热点、想知道最近有什么热门话题时，调用此工具。"""
    parameters: dict = {
        "type": "object",
        "properties": {},
        "required": [],
    }

    async def execute(self) -> ZhihuHotResponse:
        """抓取知乎热榜并返回（使用 uapis.cn 聚合接口）"""
        url = "https://uapis.cn/api/v1/misc/hotboard?type=zhihu"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                          "AppleWebKit/537.36 (KHTML, like Gecko) "
                          "Chrome/120.0.0.0 Safari/537.36"
        }

        try:
            response = await asyncio.get_event_loop().run_in_executor(
                None, lambda: requests.get(url, headers=headers, timeout=10)
            )
            
            if response.status_code != 200:
                return ZhihuHotResponse(
                    error=f"API 返回异常状态码: {response.status_code}"
                )

            data = response.json()
            # Uapis 实际数据结构: {"type": "zhihu", "update_time": "...", "list": [...]}
            hot_list = data.get("list", [])
            items = []
            for entry in hot_list:
                items.append(HotItem(
                    title=entry.get("title", "无标题"),
                    url=entry.get("url", ""),
                    heat=entry.get("hot_value", "热度未知"),
                ))

            result = ZhihuHotResponse(status="success", items=items)
            result.format_output()
            return result

        except Exception as e:
            logger.error(f"知乎热榜抓取失败: {e}")
            return ZhihuHotResponse(error=str(e))


if __name__ == "__main__":
    # 单独测试用
    tool = ZhihuHot()
    resp = asyncio.run(tool.execute())
    print(resp.output)
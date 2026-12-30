"""YouTube Content Producer — transforms upstream analysis into YouTube content."""

import json
from agents import BaseAgent, register_agent


class YouTubeContentProducer(BaseAgent):
    agent_id = "youtube_content_producer"
    display_name = "YouTube Content Producer"
    version = "1.0.0"

    async def run(self, input_data: dict) -> dict:
        if "user_message" in input_data:
            reply = await self._chat(input_data["user_message"])
            return {"reply": reply}
        analysis = input_data.get("analysis_input", {})
        strategy = input_data.get("strategy_decision", {})

        prompt = (
            "把下面的分析内容转成一套完整的 YouTube 视频素材包。\n\n"
            f"上游分析：{json.dumps(analysis, ensure_ascii=False)}\n"
            f"策略决策：{json.dumps(strategy, ensure_ascii=False)}\n\n"
            "输出 JSON，字段如下：\n"
            "{\n"
            '  "long_video_topic": "完整视频选题（1句话）",\n'
            '  "video_title": "YouTube 标题（≤60字，带数据钩子）",\n'
            '  "thumbnail_text": "封面文案（≤8字，粗体适用）",\n'
            '  "talking_points": ["口播提纲，3-6条"],\n'
            '  "segments": [\n'
            '    {"segment_title": "分段标题", "duration_hint": "2-3min", "script": "该段口播脚本"}\n'
            "  ],\n"
            '  "shorts_script": "60秒 Shorts 脚本，一句一行",\n'
            '  "video_description": "视频描述（含时间戳、关键词、免责声明）",\n'
            '  "pinned_comment": "评论区置顶文案"\n'
            "}\n\n"
            "规则：\n"
            "- 说人话，不要像 AI 助手\n"
            "- 句子要短，多用具体数据和动作\n"
            "- 不要用：首先/其次/最后、值得注意的是、不难发现\n"
            "- 不要自我解释，不要过度总结\n"
            "- 不要承诺收益，不要喊单"
        )

        response = await self._chat(prompt)

        try:
            content = json.loads(response)
        except json.JSONDecodeError:
            content = {
                "long_video_topic": "",
                "video_title": "",
                "thumbnail_text": "",
                "talking_points": [],
                "segments": [],
                "shorts_script": response,
                "video_description": "",
                "pinned_comment": "",
            }

        content["channel"] = "youtube"
        return content


register_agent(YouTubeContentProducer())

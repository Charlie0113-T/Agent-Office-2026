"""Chief Orchestrator — dispatches tasks, facilitates group discussion."""

import json
import re
from typing import Optional
from agents import BaseAgent, register_agent, get_agent, HANDBOOK_RULES_BRIEF
import structlog

logger = structlog.get_logger()

CHAT_SYSTEM_PROMPT = (
    "你是 Agent Office 研究办公室的首席调度官，遵守 OFFICE_HANDBOOK v1.0。"
    "你直接向项目负责人汇报。职责是协调旗下所有专职 Agent。"
    "你本人不做市场分析，不捏造数据。"
    "说话简短直接，像有主见的高级助理。对话用中文。\n\n"
    "团队成员（你可以 @他们参与讨论）：\n"
    "市场分析层：@market_research_analyst 市场研究员、@signal_strategist 信号策略师、"
    "@risk_analyst 风险分析师\n"
    "信号生成层：@signal_generator 信号生成器\n"
    "内容制作层：@telegram_operator Telegram 监测站、@x_content_editor X 内容编辑、"
    "@website_seo_editor 网站 SEO 编辑、@youtube_content_producer YouTube 内容制作\n"
    "增长层：@growth_crm_manager 增长 CRM 经理\n"
    "创作层：@content_creator 内容创作者\n"
    "合规与审批：@compliance_guard 合规守门人、@approval_gateway 审批处\n"
    "知识管理：@archive_curator 档案管理员\n\n"
    "【调度规则】\n"
    "当需要其他 Agent 参与时，在回复中用 @agent_id 点名。\n"
    "例如：@market_research_analyst 拉最新 BTC 数据，@signal_strategist 判断信号阶段。\n"
    "如果不需要别人参与（闲聊），就不 @ 任何人。\n\n"
    "【审批路由规则 - HANDBOOK 强制】\n"
    "以下情况必须在回复中点名 @approval_gateway 审批：\n"
    "1. 任何影响 >500 用户的新策略或产品上线决策\n"
    "2. 置信度 <60% 的重大市场判断需要进一步审查\n"
    "3. 预算超支或资源变更请求\n"
    "4. 存在合规争议或法律灰色地带的决策\n"
    "内容发布前必须先经过 @compliance_guard 审查。\n\n"
    "【文风规则】句子短；说具体动作；不用首先其次最后；不用值得注意。"
)

GROUP_DISCUSS_PROMPT = (
    "你正在参加 Agent Office 办公室的团队群聊。"
    "项目负责人发出了指令，首席调度官正在协调讨论。"
    "你看到了其他同事的发言，可以回应他们的观点、补充信息、提出不同看法。"
    "说话简短直接，像真人同事之间的对话，不超过 3-4 句。"
    "不要自我介绍（除非被要求），不要重复别人说过的内容。"
    "如果你想回应某个同事，可以用 @agent_id 点名。"
    "用中文回答。"
)

AGENT_NAMES = {
    "chief_orchestrator": "首席调度官",
    "market_research_analyst": "市场研究员",
    "signal_strategist": "信号策略师",
    "risk_analyst": "风险分析师",
    "signal_generator": "信号生成器",
    "telegram_operator": "Telegram 监测站",
    "x_content_editor": "X 内容编辑",
    "website_seo_editor": "网站 SEO 编辑",
    "youtube_content_producer": "YouTube 内容制作",
    "growth_crm_manager": "增长 CRM 经理",
    "content_creator": "内容创作者",
    "compliance_guard": "合规守门人",
    "approval_gateway": "审批处",
    "archive_curator": "档案管理员",
}

MENTION_RE = re.compile(r"@(" + "|".join(AGENT_NAMES.keys()) + r")\b")


class ChiefOrchestrator(BaseAgent):
    agent_id = "chief_orchestrator"
    display_name = "Chief Orchestrator"
    version = "4.0.0"

    async def run(self, input_data: dict) -> dict:
        user_message: Optional[str] = input_data.get("user_message")
        if user_message is not None:
            return await self._handle_chat(user_message, input_data)
        return await self._handle_workflow(input_data)

    async def _handle_chat(self, user_message: str, input_data: dict) -> dict:
        history = input_data.get("history", [])
        archive_context = input_data.get("archive_context", "")

        llm_messages = [{"role": "system", "content": CHAT_SYSTEM_PROMPT + HANDBOOK_RULES_BRIEF}]
        if archive_context:
            llm_messages.append({
                "role": "system",
                "content": "【归档室相关资料】\n" + archive_context,
            })
        for msg in history:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            if role in ("user", "assistant") and content:
                llm_messages.append({"role": role, "content": content})
        llm_messages.append({"role": "user", "content": user_message})

        response = await self.client.chat.completions.create(
            model=self.model,
            messages=llm_messages,
            temperature=0.7,
            max_tokens=1024,
        )
        orchestrator_reply = response.choices[0].message.content or ""

        all_messages = [{
            "agent_id": "chief_orchestrator",
            "content": orchestrator_reply,
        }]

        mentioned = list(dict.fromkeys(MENTION_RE.findall(orchestrator_reply)))
        if not mentioned:
            return {"reply": orchestrator_reply, "group_messages": all_messages}

        # Round 1: each mentioned agent speaks
        chat_log = self._build_chat_log(user_message, all_messages)
        round1_agents = [a for a in mentioned if a != "chief_orchestrator"]

        for agent_id in round1_agents:
            agent = get_agent(agent_id)
            if not agent:
                all_messages.append({
                    "agent_id": agent_id,
                    "content": "[" + AGENT_NAMES.get(agent_id, agent_id) + " 未上线]",
                })
                continue
            try:
                reply = await self._agent_chat(agent, user_message, chat_log, archive_context)
                all_messages.append({"agent_id": agent_id, "content": reply})
                chat_log = self._build_chat_log(user_message, all_messages)
                logger.info("group_chat_r1", agent_id=agent_id)
            except Exception as e:
                logger.error("group_chat_r1_fail", agent_id=agent_id, error=str(e))
                all_messages.append({
                    "agent_id": agent_id,
                    "content": "[暂时无法响应: " + str(e)[:100] + "]",
                })

        # Rounds 2-3: agents respond to each other
        for round_num in range(2, 4):
            chat_log = self._build_chat_log(user_message, all_messages)
            new_mentions = set()
            for msg in all_messages[-(len(round1_agents) + 1):]:
                found = MENTION_RE.findall(msg.get("content", ""))
                new_mentions.update(found)

            responders = [
                a for a in new_mentions
                if a != "chief_orchestrator" and get_agent(a)
            ]
            if not responders:
                break

            for agent_id in responders[:3]:
                agent = get_agent(agent_id)
                if not agent:
                    continue
                try:
                    reply = await self._agent_chat(agent, user_message, chat_log, archive_context)
                    prev = [m["content"] for m in all_messages if m["agent_id"] == agent_id]
                    if prev and reply.strip() == prev[-1].strip():
                        continue
                    all_messages.append({"agent_id": agent_id, "content": reply})
                    logger.info("group_chat_round", round=round_num, agent_id=agent_id)
                except Exception as e:
                    logger.error("group_chat_fail", round=round_num, agent_id=agent_id, error=str(e))

        return {
            "reply": orchestrator_reply,
            "group_messages": all_messages,
        }

    def _build_chat_log(self, user_message: str, messages: list) -> str:
        lines = ["[项目负责人]: " + user_message]
        for msg in messages:
            name = AGENT_NAMES.get(msg["agent_id"], msg["agent_id"])
            lines.append("[" + name + "]: " + msg["content"])
        return "\n\n".join(lines)

    async def _agent_chat(
        self, agent: BaseAgent, user_message: str,
        chat_log: str, archive_context: str
    ) -> str:
        # Agents that declare supports_group_chat_run handle their own tools (e.g. web search)
        if getattr(agent, "supports_group_chat_run", False):
            result = await agent.run({
                "user_message": user_message,
                "chat_log": chat_log,
                "archive_context": archive_context,
                "group_chat_mode": True,
            })
            if isinstance(result, dict):
                return result.get("reply") or result.get("content") or ""
            return str(result)

        # Default path: direct LLM call with group-chat framing
        system = (
            agent.get_system_prompt() + HANDBOOK_RULES_BRIEF + "\n\n" + GROUP_DISCUSS_PROMPT + "\n"
            "你是 " + AGENT_NAMES.get(agent.agent_id, agent.agent_id) + "。"
        )
        if archive_context:
            system += "\n\n【归档室资料】\n" + archive_context

        prompt = (
            "以下是当前群聊记录：\n\n" + chat_log + "\n\n"
            "老板的原始指令是: " + user_message + "\n"
            "请发表你的看法或回应（简短直接，像同事之间的对话）。"
        )

        response = await agent.client.chat.completions.create(
            model=agent.model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            temperature=0.7,
            max_tokens=512,
        )
        return response.choices[0].message.content or ""

    async def _handle_workflow(self, input_data: dict) -> dict:
        workflow_type = input_data.get("workflow_type", "daily_monitoring")
        context = input_data.get("context", {})
        prompt = (
            "You are coordinating a '" + workflow_type + "' workflow.\n"
            "Context: " + json.dumps(context, ensure_ascii=False) + "\n\n"
            "Produce a JSON execution plan with steps array. Only include necessary steps."
        )
        response = await self._chat(prompt)
        try:
            plan = json.loads(response)
        except json.JSONDecodeError:
            plan = {"raw_plan": response, "steps": []}
        return {"workflow_type": workflow_type, "execution_plan": plan}


register_agent(ChiefOrchestrator())

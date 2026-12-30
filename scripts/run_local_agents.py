#!/usr/bin/env python3
"""
Agent Office — 本地最小启动入口

一条命令跑通:
  python scripts/run_local_agents.py

做什么:
  1. 从 .env / .env.local 加载环境变量
  2. 用 RobotDataAccess 读取真实机器人数据
  3. 依次调用 3 个核心 agent (MRA, SS, TelegramOperator)
  4. 打印每个 agent 的真实输出

不需要: Docker, FastAPI, Redis, Postgres, DigitalOcean
"""

import sys
import os
import asyncio
from pathlib import Path

# ── 路径设置 ──────────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

# ── 加载环境变量 ──────────────────────────────────────────────
from dotenv import load_dotenv

# .env.local 优先, 回退到 .env
for env_file in [PROJECT_ROOT / ".env.local", PROJECT_ROOT / ".env"]:
    if env_file.exists():
        load_dotenv(env_file, override=True)
        print(f"Loaded: {env_file.name}")
        break

# ── 验证 LLM 配置 ────────────────────────────────────────────
# backend/config.py Settings 自动从 .env 读取 QWEN_API_KEY 等
# dashscope_* 是 @property 别名, 指向 qwen_*
from config import settings

api_key = settings.dashscope_api_key
base_url = settings.dashscope_base_url
model = settings.dashscope_model

if not api_key:
    print("❌ 没有找到 LLM API Key")
    print("  请在 .env 中设置 QWEN_API_KEY")
    sys.exit(1)

print(f"LLM: {base_url} / {model}")
print(f"ROBOT_PROJECT_ROOT: {os.getenv('ROBOT_PROJECT_ROOT', 'NOT SET')}")
print()

# ── 验证 shared_core 真实数据 ────────────────────────────────
robot_root = os.getenv("ROBOT_PROJECT_ROOT", "")
if not robot_root or not Path(robot_root).exists():
    print("⚠️  ROBOT_PROJECT_ROOT 未设置或不存在, 将使用 demo 数据")
    print(f"  当前值: {robot_root!r}")
    print()

from shared_core import RobotDataAccess, RobotDataAccessError

if robot_root and Path(robot_root).exists():
    try:
        rda = RobotDataAccess(robot_root)
        snap = rda.get_market_snapshot()
        ctx = rda.get_indicator_context()
        dec = rda.get_decision_payload()
        print(f"真实数据已加载:")
        print(f"  BTC ${snap.btc_price:,.2f} | as_of={snap.as_of}")
        print(f"  Regime: {ctx.regime} | Bottom Conf: {ctx.bottom_conf}/{ctx.bottom_conf_model_total}")
        print(f"  Position Band: {dec.position_band}")
        print()
    except RobotDataAccessError as e:
        print(f"❌ RobotDataAccess 读取失败: {e}")
        sys.exit(1)

# ── 调用 3 个核心 Agent ──────────────────────────────────────


async def run_agents():
    from backend.agents.market_research_analyst import MarketResearchAnalyst
    from backend.agents.signal_strategist import SignalStrategist
    from backend.agents.telegram_operator import TelegramOperator

    agents = [
        ("MarketResearchAnalyst", MarketResearchAnalyst(), "当前市场状况如何？给出关键数据和判断。"),
        ("SignalStrategist", SignalStrategist(), "当前的信号判断和仓位建议是什么？"),
        ("TelegramOperator", TelegramOperator(), "请为 Premium 用户写一段今日市场速报。"),
    ]

    for name, agent, question in agents:
        print("=" * 70)
        print(f"🤖 {name}")
        print(f"   问题: {question}")
        print("-" * 70)

        try:
            result = await agent.run({"user_message": question, "chat_log": ""})
            reply = result.get("reply", str(result))
            print(reply)
        except Exception as e:
            print(f"❌ 错误: {type(e).__name__}: {e}")

        print()

    print("=" * 70)
    print("✅ 本地最小链路运行完成")
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(run_agents())

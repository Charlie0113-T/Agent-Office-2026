#!/usr/bin/env python3
"""
Smoke test for shared_core adapter and agent integration.

This test validates that:
1. shared_core adapter can load demo data
2. All three agents (MRA, SS, TO) import without error
3. agents instantiate with config loaded
4. Data flows from adapter to agents correctly

Usage:
    python tests/test_shared_core_smoke.py
"""

import sys
import os
from pathlib import Path

# Setup path
REPO_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(REPO_ROOT))


def test_adapter():
    """Test shared_core adapter loads demo or real robot data.
    
    Phase 1: Without ROBOT_PROJECT_ROOT → uses demo data
    Phase 2: With ROBOT_PROJECT_ROOT → reads real robot CSVs
    """
    import os
    from shared_core.adapters import robot_data_access as rda
    from shared_core.models import MarketSnapshot, DecisionPayload

    has_robot_root = bool(os.getenv("ROBOT_PROJECT_ROOT"))
    
    # Test get_market_snapshot (still uses demo JSON)
    snapshot = rda.get_market_snapshot()
    assert isinstance(snapshot, MarketSnapshot), "snapshot must be MarketSnapshot"
    if not has_robot_root:
        # Phase 1: demo data expectations
        assert snapshot.btc_price == 83200.0, f"Expected demo btc_price=83200, got {snapshot.btc_price}"
        assert snapshot.freshness_ok is True, "demo freshness_ok must be True"

    # Test get_indicator_context (now reads real CSV if available)
    context = rda.get_indicator_context()
    assert len(context.raw) > 0, "context must have raw data"
    
    if has_robot_root:
        # Phase 2: real robot data expectations
        assert context.bottom_stage is not None or context.top_stage is not None, \
            "Real data must have stage labels"
        assert context.regime is not None, "Real data must have regime label"
        assert "Phase 2" in context.notes[0], "Should note it's using Phase 2 real data"
    else:
        # Phase 1: demo data
        assert "Phase 1" in context.notes[0] or "demo" in context.notes[0], \
            "Demo data should be noted"

    # Test get_decision_payload
    decision = rda.get_decision_payload()
    assert isinstance(decision, DecisionPayload), "decision must be DecisionPayload"
    
    if has_robot_root:
        # Phase 2: real robot data
        assert decision.regime is not None, "Real data must populate regime"
        assert decision.position_band is not None, "Real data must populate position_band"
        assert "Phase 2" in decision.position_reason, "Should note Phase 2 real outputs"
    else:
        # Phase 1: demo expectations
        assert decision.regime == "range", f"Expected demo regime='range', got {decision.regime}"
        assert decision.position_band == "conservative", f"Expected demo band='conservative', got {decision.position_band}"

    # Test get_archive_case_matches (now supports real robot data via ROBOT_PROJECT_ROOT)
    cases = rda.get_archive_case_matches()
    assert isinstance(cases, list), "cases must be list"
    assert len(cases) >= 1, f"must have at least 1 case, got {len(cases)}"
    
    # Verify case structure
    for case in cases[:1]:  # Check first case
        assert hasattr(case, 'case_id'), "Case must have case_id"
        assert hasattr(case, 'title'), "Case must have title"
    
    if has_robot_root:
        # Phase 2: verify we're reading from real robot project
        real_cases = rda.get_archive_case_matches()
        assert len(real_cases) > 0, "Real robot project should have archive cases"

    # Test get_signal_history_slice (Phase 2.3: real SQLite data or demo)
    signals = rda.get_signal_history_slice(limit=5)
    assert isinstance(signals, list), "signals must be list"
    assert len(signals) >= 1, f"must have at least 1 signal record, got {len(signals)}"
    
    # Verify signal structure
    for signal in signals[:1]:  # Check first signal
        assert hasattr(signal, 'date'), "Signal must have date"
        assert signal.date is not None and signal.date != "", "Signal date must not be empty"
    
    if has_robot_root:
        # Phase 2.3: verify we're reading from real SQLite database
        real_signals = rda.get_signal_history_slice(limit=10)
        assert len(real_signals) > 0, "Real robot project should have historical signals"
        
        # Verify we got real data from SQLite
        first_signal = real_signals[0]
        assert first_signal.score is not None, "Real signal must have score from SQLite"
        assert first_signal.zone is not None, "Real signal must have zone from SQLite"
        # At least one outcome_* field should be populated
        outcomes = [first_signal.outcome_7d, first_signal.outcome_30d, 
                   first_signal.outcome_90d, first_signal.outcome_180d]
        assert any(o is not None for o in outcomes), "Real signal must have at least one outcome_*d field"

    return True


def test_agent_imports():
    """Test all three agents import without error."""
    from backend.agents.market_research_analyst import MarketResearchAnalyst
    from backend.agents.signal_strategist import SignalStrategist
    from backend.agents.telegram_operator import TelegramOperator

    assert MarketResearchAnalyst is not None
    assert SignalStrategist is not None
    assert TelegramOperator is not None

    return True


def test_agent_instantiation():
    """Test all three agents instantiate correctly."""
    from backend.agents.market_research_analyst import MarketResearchAnalyst
    from backend.agents.signal_strategist import SignalStrategist
    from backend.agents.telegram_operator import TelegramOperator

    mra = MarketResearchAnalyst()
    assert mra.agent_id == "market_research_analyst"
    assert mra.display_name == "Market Research Analyst"
    assert mra.version == "2.0.0"

    ss = SignalStrategist()
    assert ss.agent_id == "signal_strategist"
    assert ss.display_name == "Signal Strategist"
    assert ss.version == "1.0.0"

    to = TelegramOperator()
    assert to.agent_id == "telegram_operator"
    assert to.display_name == "Telegram Monitor"
    assert to.version == "2.0.0"

    return True


def test_telegram_operator_uses_adapter():
    """Test that Telegram Operator can fetch DecisionPayload from adapter.
    
    Phase 1: Demo expectations
    Phase 2: Real robot data expectations
    """
    import os
    from backend.agents.telegram_operator import TelegramOperator
    from shared_core.adapters import robot_data_access as rda
    import asyncio

    has_robot_root = bool(os.getenv("ROBOT_PROJECT_ROOT"))
    to = TelegramOperator()
    
    # Simulate _render_strategy call with adapter fallback
    decision_payload = rda.get_decision_payload()
    decision_dict = decision_payload.model_dump()
    
    # Verify decision contains expected fields from adapter
    assert decision_dict.get("regime") is not None, "Decision must have regime"
    assert decision_dict.get("position_band") is not None, "Decision must have position_band"
    
    if not has_robot_root:
        # Phase 1: demo expectations
        assert decision_dict.get("regime") == "range_bound", f"Demo regime must be 'range_bound', got {decision_dict.get('regime')}"
        assert decision_dict.get("position_band") == "moderate_accumulate", f"Demo band must be 'moderate_accumulate', got {decision_dict.get('position_band')}"
    else:
        # Phase 2: real robot data expectations
        assert decision_dict.get("position_reason") is not None, "Position reason should be populated from real data"
        assert "Phase 2" in decision_dict.get("position_reason", ""), "Should reference Phase 2 real data"

    return True


def main():
    """Run all smoke tests."""
    tests = [
        ("Adapter", test_adapter),
        ("Agent Imports", test_agent_imports),
        ("Agent Instantiation", test_agent_instantiation),
        ("Telegram Operator Adapter Integration", test_telegram_operator_uses_adapter),
    ]

    print("=" * 70)
    print("SHARED_CORE SMOKE TEST SUITE")
    print("=" * 70)

    passed = 0
    failed = 0

    for name, test_fn in tests:
        try:
            test_fn()
            print(f"✓ {name}")
            passed += 1
        except Exception as e:
            print(f"✗ {name}: {e}")
            import traceback
            traceback.print_exc()
            failed += 1

    print("\n" + "=" * 70)
    if failed == 0:
        print(f"✅ ALL TESTS PASSED ({passed}/{len(tests)})")
        print("=" * 70)
        return 0
    else:
        print(f"❌ TESTS FAILED ({failed} failed, {passed} passed)")
        print("=" * 70)
        return 1


if __name__ == "__main__":
    sys.exit(main())

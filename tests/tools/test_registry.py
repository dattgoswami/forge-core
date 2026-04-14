"""Tests for forge_core.tools.registry — ToolRegistry and forge_tool decorator."""
import pytest

from forge_core.tools.registry import ForgeTool, ToolRegistry, forge_tool


@pytest.fixture(autouse=True)
def isolated_registry():
    """Each test gets a clean registry snapshot, restored after."""
    snapshot = dict(ToolRegistry._tools)
    yield
    ToolRegistry._tools.clear()
    ToolRegistry._tools.update(snapshot)


class TestForgeTool:
    def test_valid_risks(self) -> None:
        for risk in ("low", "medium", "high"):
            t = ForgeTool(name="fn", fn=lambda: None, risk=risk, description="d", category="data")
            assert t.risk == risk

    def test_invalid_risk_raises(self) -> None:
        with pytest.raises(ValueError, match="risk must be one of"):
            ForgeTool(name="fn", fn=lambda: None, risk="critical", description="d", category="data")

    def test_callable_passthrough(self) -> None:
        def my_fn(x: int) -> int:
            return x * 2

        entry = ForgeTool(name="my_fn", fn=my_fn, risk="low", description="d", category="data")
        assert entry(3) == 6


class TestToolRegistry:
    def test_register_and_get(self) -> None:
        async def my_tool(x: str) -> str:
            return x

        entry = ForgeTool(name="my_tool", fn=my_tool, risk="low", description="Test tool", category="data")
        ToolRegistry.register(entry)
        assert ToolRegistry.get("my_tool") is entry

    def test_get_missing_returns_none(self) -> None:
        assert ToolRegistry.get("nonexistent_tool_xyz") is None

    def test_by_risk_filter(self) -> None:
        for name, risk in [("tl1", "low"), ("tl2", "medium"), ("tl3", "high")]:
            ToolRegistry.register(
                ForgeTool(name=name, fn=lambda: None, risk=risk, description="d", category="test")
            )
        low_only = ToolRegistry.by_risk(("low",))
        assert all(t.risk == "low" for t in low_only)
        assert any(t.name == "tl1" for t in low_only)

    def test_by_risk_multiple(self) -> None:
        for name, risk in [("tm1", "low"), ("tm2", "medium"), ("tm3", "high")]:
            ToolRegistry.register(
                ForgeTool(name=name, fn=lambda: None, risk=risk, description="d", category="test")
            )
        tools = ToolRegistry.by_risk(("low", "medium"))
        risks = {t.risk for t in tools}
        assert "high" not in risks
        assert "low" in risks
        assert "medium" in risks

    def test_by_category(self) -> None:
        ToolRegistry.register(
            ForgeTool(name="cat_data", fn=lambda: None, risk="low", description="d", category="data")
        )
        ToolRegistry.register(
            ForgeTool(name="cat_exec", fn=lambda: None, risk="low", description="d", category="execution")
        )
        data_tools = ToolRegistry.by_category("data")
        assert any(t.name == "cat_data" for t in data_tools)
        assert all(t.category == "data" for t in data_tools)

    def test_overwrite_existing_name(self) -> None:
        fn1 = lambda: "v1"  # noqa: E731
        fn2 = lambda: "v2"  # noqa: E731
        ToolRegistry.register(ForgeTool(name="dup", fn=fn1, risk="low", description="v1", category="data"))
        ToolRegistry.register(ForgeTool(name="dup", fn=fn2, risk="low", description="v2", category="data"))
        entry = ToolRegistry.get("dup")
        assert entry is not None
        assert entry.fn() == "v2"

    def test_names(self) -> None:
        ToolRegistry.register(
            ForgeTool(name="name_test", fn=lambda: None, risk="low", description="d", category="data")
        )
        assert "name_test" in ToolRegistry.names()

    def test_all(self) -> None:
        initial_count = len(ToolRegistry.all())
        ToolRegistry.register(
            ForgeTool(name="all_test", fn=lambda: None, risk="low", description="d", category="data")
        )
        assert len(ToolRegistry.all()) == initial_count + 1


class TestForgeToolDecorator:
    def test_decorator_registers_and_returns_fn(self) -> None:
        @forge_tool(risk="low", description="A test tool.", category="data")
        async def sample_tool(x: str) -> str:
            return x.upper()

        # Function remains directly callable
        import asyncio
        result = asyncio.run(sample_tool("hello"))
        assert result == "HELLO"

        # Registered in registry
        entry = ToolRegistry.get("sample_tool")
        assert entry is not None
        assert entry.risk == "low"
        assert entry.description == "A test tool."
        assert entry.category == "data"

    def test_decorator_preserves_function_identity(self) -> None:
        original_id = id

        @forge_tool(risk="medium", description="d", category="action")
        async def another_tool() -> None:
            pass

        # The decorator returns the original function, not a wrapper
        assert another_tool.__name__ == "another_tool"

    def test_high_risk_registration(self) -> None:
        @forge_tool(risk="high", description="Dangerous op.", category="action")
        async def dangerous_tool(patch: str) -> None:
            pass

        entry = ToolRegistry.get("dangerous_tool")
        assert entry is not None
        assert entry.risk == "high"

    def test_forge_tool_not_in_by_risk_when_excluded(self) -> None:
        @forge_tool(risk="high", description="High risk.", category="action")
        async def high_risk_tool() -> None:
            pass

        low_medium = ToolRegistry.by_risk(("low", "medium"))
        names = [t.name for t in low_medium]
        assert "high_risk_tool" not in names

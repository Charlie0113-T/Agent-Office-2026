"""Minimal prompts module shim for smoke testing.

In production, this would load system prompts from a registry / database.
For smoke tests, we provide empty defaults so agent initialization doesn't fail.
"""


class PromptRegistry:
    """Simple registry for agent system prompts."""

    def __init__(self):
        self.prompts = {
            # Agent IDs mapped to {role -> prompt}
        }

    def get(self, agent_id: str, role: str = "system") -> str:
        """Return a prompt for the given agent and role.
        
        Returns empty string if not found (safe fallback).
        """
        return self.prompts.get(agent_id, {}).get(role, "")

    def set(self, agent_id: str, role: str, prompt: str):
        """Register a prompt."""
        if agent_id not in self.prompts:
            self.prompts[agent_id] = {}
        self.prompts[agent_id][role] = prompt


# Global registry instance
prompt_registry = PromptRegistry()

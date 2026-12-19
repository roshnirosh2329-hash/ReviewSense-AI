from pathlib import Path
import streamlit.components.v1 as components

_FRONTEND_DIR = Path(__file__).parent / "frontend"

_aira_component = components.declare_component(
    "aira_chat_input",
    path=str(_FRONTEND_DIR)
)


def aira_chat_input(language="English", key="aira_chat"):
    return _aira_component(
        language=language,
        key=key,
        default=None
    )
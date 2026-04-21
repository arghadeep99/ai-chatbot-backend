import logging

from openai import OpenAI

from app.config import OPENAI_API_KEY

logger = logging.getLogger(__name__)


def get_openai_client() -> OpenAI:
    if not OPENAI_API_KEY:
        logger.error("OPENAI_API_KEY is not configured")
        raise RuntimeError("OPENAI_API_KEY is not configured")
    return OpenAI(api_key=OPENAI_API_KEY)

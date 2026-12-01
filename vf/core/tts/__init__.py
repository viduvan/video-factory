from .base import TTSProvider, TTSRequest, register, get_provider, available
from .service import TTSService, Line, Rendered
from . import providers  # noqa: F401  (registers built-ins)

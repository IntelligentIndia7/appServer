from slowapi import Limiter
from slowapi.util import get_remote_address

# Per-route limits (e.g. chat) use @limiter.limit(...). Health/metrics stay unrestricted.
limiter = Limiter(key_func=get_remote_address)

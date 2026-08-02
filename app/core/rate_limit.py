from slowapi import Limiter
from slowapi.util import get_remote_address

# Keyed by IP rather than user id -- keeps the limiter dependency-free (no JWT
# decode needed here) and still stops the abuse cases that matter: scripted
# hammering of AI-calling/upload endpoints. default_limits gives every route a
# generous blanket ceiling even without an explicit decorator; the hot,
# cost-driving endpoints (screenshot upload, insight generation, chat) get
# tighter per-route limits where they're wired up.
limiter = Limiter(key_func=get_remote_address, default_limits=["200/minute"])

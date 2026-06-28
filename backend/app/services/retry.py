import random


def retry_delay_seconds(retry_count: int, base_delay: int = 10, cap: int = 300) -> int:
    delay = min(cap, base_delay * (2**retry_count))
    return delay + random.randint(0, 5)

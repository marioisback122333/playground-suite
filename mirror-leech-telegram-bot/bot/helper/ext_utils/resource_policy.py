"""Small, dependency-free resource policy shared by task admission."""

def queue_is_full(downloads, uploads, state, all_limit, state_limit):
    current = downloads if state == 'dl' else uploads
    return bool((all_limit and downloads + uploads >= all_limit)
                or (state_limit and current >= state_limit))


def required_free_gb(reserve_gb, size_bytes=0):
    """Keep a reserve in addition to the advertised download size."""
    reserve = max(0.0, float(reserve_gb or 0))
    size = max(0, int(size_bytes or 0))
    return reserve + size / (1024 ** 3)

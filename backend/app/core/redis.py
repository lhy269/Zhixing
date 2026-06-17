"""
Redis 客户端

统一 Redis 连接管理，支持连接池和降级。
"""

import logging
from typing import Optional

import redis

logger = logging.getLogger(__name__)

REDIS_URL = "redis://localhost:6379/0"
_redis_client: Optional[redis.Redis] = None


def get_redis() -> Optional[redis.Redis]:
    """获取 Redis 客户端（单例）。连接失败时返回 None。"""
    global _redis_client
    if _redis_client is not None:
        return _redis_client

    try:
        _redis_client = redis.Redis.from_url(REDIS_URL, decode_responses=True)
        _redis_client.ping()
        logger.info("Redis connected: %s", REDIS_URL)
    except Exception as e:
        logger.warning("Redis unavailable: %s, falling back to no-cache mode", e)
        _redis_client = None

    return _redis_client


def cache_get(key: str) -> Optional[str]:
    """缓存读取。"""
    r = get_redis()
    if r is None:
        return None
    try:
        return r.get(key)
    except Exception:
        return None


def cache_set(key: str, value: str, ttl: int = 3600) -> bool:
    """缓存写入，带 TTL。"""
    r = get_redis()
    if r is None:
        return False
    try:
        r.setex(key, ttl, value)
        return True
    except Exception:
        return False


def cache_delete(key: str) -> bool:
    r = get_redis()
    if r is None:
        return False
    try:
        r.delete(key)
        return True
    except Exception:
        return False

import os
from dataclasses import dataclass, fields
from pathlib import Path
from typing import get_args

from dotenv import load_dotenv
from functools import lru_cache


@dataclass
class Paths:
    BASE = Path(__file__).resolve().parent
    DATA = BASE / "data"
    PROXIES = DATA / "proxies.txt"


@dataclass
class Config:
    # 必须指定类型
    HOST: str = "127.0.0.1"
    PORT: int = 8000

    BITBROWSER_API: str = "http://127.0.0.1:54345"

    IPROCKET_USERNAME: str | None = None
    IPROCKET_PASSWORD: str | None = None

    def __post_init__(self):
        load_dotenv(Paths.BASE / ".env")
        for f in fields(self):
            if val := os.getenv(f.name):
                t = f.type
                args = get_args(t)
                if args:
                    for arg in args:
                        if arg is not type(None):
                            t = arg
                            break
                setattr(self, f.name, t(val))  # ty: ignore


@lru_cache
def get_config() -> Config:
    return Config()


conf = get_config()

"""
项目全局配置
"""
from pathlib import Path

# 项目根目录
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# 数据目录
DATA_DIR = PROJECT_ROOT / "data"
LOG_DIR = PROJECT_ROOT / "logs"
CONFIG_DIR = PROJECT_ROOT / "configs"

# 数据库
DB_PATH = DATA_DIR / "qtrade.db"

# 确保目录存在
for d in [DATA_DIR, LOG_DIR, CONFIG_DIR]:
    d.mkdir(exist_ok=True)

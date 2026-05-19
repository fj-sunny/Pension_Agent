"""数据库与 API 配置（从环境变量读取，请勿在仓库中填写真实密钥）。"""
import os

# MySQL
DB_HOST = os.getenv("TASK2_DB_HOST", "")
DB_PORT = int(os.getenv("TASK2_DB_PORT", "3306") or "3306")
DB_USER = os.getenv("TASK2_DB_USER", "")
DB_PASSWORD = os.getenv("TASK2_DB_PASSWORD", "")
DB_NAME = os.getenv("TASK2_DB_NAME", "")
BASE_TABLE = os.getenv("TASK2_BASE_TABLE", "train_base_table")
ACTION_TABLE = os.getenv("TASK2_ACTION_TABLE", "train_action_table")

# One API（大模型）
ONE_API_URL = os.getenv("ONE_API_URL", "")
ONE_API_KEY = os.getenv("ONE_API_KEY", "")
ONE_API_MODEL = os.getenv("ONE_API_MODEL", "qwen3.6-flash")

# 会话记忆文件（并行评测时请使用带 PID/UUID 的唯一路径）
MEMORY_PATH = os.getenv("PENSION_MEMORY_PATH", "")

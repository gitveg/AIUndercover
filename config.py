import os
import secrets
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), '..', '.env'))

DEEPSEEK_API_KEY = os.getenv('DEEPSEEK_API_KEY', '')
DEEPSEEK_API_URL = os.getenv('DEEPSEEK_API_URL', 'https://api.deepseek.com')
DEEPSEEK_MODEL = os.getenv('DEEPSEEK_MODEL', 'deepseek-chat')

SECRET_KEY = os.getenv('SECRET_KEY', secrets.token_hex(32))

GAME_CONFIG = {
    'MIN_PLAYERS': 3,
    'DISCUSSION_TIME': 90,
    'ABILITY_PHASE_TIME': 10,
    'VOTE_PHASE_TIME': 30,
    'DESCRIPTION_MAX_LENGTH': 100,
    'CHAT_MAX_LENGTH': 300,
}

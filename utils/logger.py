import logging
from pathlib import Path

log_dir = Path('logs')
log_dir.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[
        logging.FileHandler(log_dir / 'test.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)

def get_logger(name=None):
    return logging.getLogger(name)

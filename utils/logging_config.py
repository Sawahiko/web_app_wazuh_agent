# utils/logging_config.py
import logging
import logging.handlers
import os

def setup_logging():
    """Setup all loggers for the application"""
    
    log_dir = 'logs'
    os.makedirs(log_dir, exist_ok=True)

    # Shared formatter
    fmt_detail = logging.Formatter(
        '[%(asctime)s] %(levelname)s [%(name)s] - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    fmt_simple = logging.Formatter(
        '[%(asctime)s] %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

    def make_handler(filename, level=logging.INFO, formatter=fmt_detail):
        h = logging.handlers.RotatingFileHandler(
            os.path.join(log_dir, filename),
            maxBytes=10 * 1024 * 1024,  # 10MB
            backupCount=5,
            encoding='utf-8'
        )
        h.setLevel(level)
        h.setFormatter(formatter)
        return h

    # Define all loggers
    loggers = {
        'app':        ('app.log',        logging.INFO),
        'prediction': ('prediction.log', logging.INFO),
        'security':   ('security.log',   logging.WARNING),
        'audit':      ('audit.log',      logging.INFO),
        'alert':      ('alert.log',      logging.WARNING),
    }

    for name, (filename, level) in loggers.items():
        logger = logging.getLogger(name)
        if not logger.handlers:   # Prevent duplicate handlers on Streamlit rerun
            logger.setLevel(logging.DEBUG)
            logger.addHandler(make_handler(filename, level))
            # Also log WARNING+ to console
            if level <= logging.WARNING:
                console = logging.StreamHandler()
                console.setLevel(logging.WARNING)
                console.setFormatter(fmt_simple)
                logger.addHandler(console)
            logger.propagate = False

    # errors.log gets ERROR from everything
    error_handler = make_handler('errors.log', logging.ERROR)
    for name in loggers:
        logging.getLogger(name).addHandler(error_handler)

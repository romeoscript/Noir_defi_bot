import os
import sys
import logging

# Add the parent directory to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))  
from src.bot.bot import setup_bot
from src.config.config import Config
from src.utils.logger import setup_logger

# Create necessary directories
os.makedirs('logs', exist_ok=True)
os.makedirs('data', exist_ok=True)

# Setup logger
logger = setup_logger(__name__)

def main():
    """Start the bot."""
    try:
        # Setup the bot
        logger.info("Starting DeFi Yield Finder Bot...")
        application = setup_bot(request_timeout=30)
        
        # Log startup information
        logger.info("Bot configured successfully")
        logger.info("Press Ctrl+C to stop the bot")
        
        # Run the bot - this handles initialization, polling, and shutdown automatically
        application.run_polling(drop_pending_updates=True)
    except Exception as e:
        logger.exception(f"Error in main: {e}")
        sys.exit(1)

if __name__ == "__main__":
    try:
        # Check if required environment variables are set
        if not Config.TELEGRAM_BOT_TOKEN:
            logger.error("TELEGRAM_BOT_TOKEN is not set in environment variables")
            sys.exit(1)
        
        # Run the bot
        main()
    except KeyboardInterrupt:
        logger.info("Bot stopped by user")
    except Exception as e:
        logger.exception(f"Unhandled exception: {e}")
        sys.exit(1)
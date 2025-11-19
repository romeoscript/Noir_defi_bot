import asyncio
import sys
import os.path
import re
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters, CallbackQueryHandler, ContextTypes

# Add the parent directory to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))
from src.config.config import Config
from src.utils.logger import setup_logger
from src.utils.helpers import is_valid_url, format_message, clean_text
from src.services.yield_service import (
    get_top_yields, get_yield_by_protocol, get_yield_by_chain,
    get_yield_comparison, get_yield_recommendations
)
from src.services.trading_service import (
    get_token_price, get_market_sentiment, get_token_sentiment,
    get_trading_signals, get_yield_entry_recommendation
)
from src.services.ai_service import (
    analyze_yield_opportunity, generate_trading_insight,
    explain_yield_comparison, summarize_market_sentiment,
    explain_yield_entry_recommendation
)

# Setup logger
logger = setup_logger(__name__)

# Command descriptions
COMMAND_DESCRIPTIONS = {
    "start": "Start the bot and get welcome message",
    "help": "Show available commands and their descriptions",
    "top_yields": "Get top yield opportunities (e.g., /top_yields 10)",
    "yield_by_protocol": "Get yields for a specific protocol (e.g., /yield_by_protocol aave)",
    "yield_by_chain": "Get yields for a specific blockchain (e.g., /yield_by_chain ethereum)",
    "compare_yields": "Compare yields between protocols (e.g., /compare_yields aave,compound)",
    "recommend_yields": "Get personalized yield recommendations (e.g., /recommend_yields stable)",
    "token_price": "Get current price of a token (e.g., /token_price bitcoin or /token_price 0x1234...)",
    "market_sentiment": "Get overall market sentiment",
    "token_sentiment": "Get sentiment analysis for a token (e.g., /token_sentiment ethereum or /token_sentiment 0x1234...)",
    "trading_signals": "Get trading signals for a token (e.g., /trading_signals bitcoin or /trading_signals 0x1234...)",
    "yield_entry": "Check if it's a good time to enter a yield position (e.g., /yield_entry ethereum or /yield_entry 0x1234...)"
}

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Send a welcome message when the command /start is issued."""
    logger.info(f"start_command called by user {update.effective_user.id if update.effective_user else 'unknown'}")
    try:
        user = update.effective_user
        if not user:
            logger.error("No user found in update")
            return
        
        user_name = user.first_name if user.first_name else "there"
        welcome_message = (
            f"👋 Hello {user_name}! Welcome to the DeFi Yield Finder Bot.\n\n"
            f"I can help you find the best yield opportunities in DeFi and provide market insights.\n\n"
            f"Choose an option below to get started:"
        )
        
        # Create keyboard with common commands
        keyboard = [
            [InlineKeyboardButton("🔝 Top Yields", callback_data="cmd_top_yields"),
             InlineKeyboardButton("💰 Token Price", callback_data="cmd_token_price")],
            [InlineKeyboardButton("📊 Market Sentiment", callback_data="cmd_market_sentiment"),
             InlineKeyboardButton("📈 Trading Signals", callback_data="cmd_trading_signals")],
            [InlineKeyboardButton("🎯 Yield Recommendations", callback_data="cmd_recommend_yields"),
             InlineKeyboardButton("🌾 Yield Entry", callback_data="cmd_yield_entry")],
            [InlineKeyboardButton("🦊 Meme Tokens", callback_data="meme_tokens_menu")],
            [InlineKeyboardButton("📋 All Commands", callback_data="cmd_help")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        logger.info(f"Sending welcome message to user {user.id}")
        await update.message.reply_text(welcome_message, reply_markup=reply_markup)
        logger.info(f"User {user.id} started the bot successfully")
    except Exception as e:
        logger.exception(f"Error in start_command: {e}")
        try:
            await update.message.reply_text("👋 Welcome to the DeFi Yield Finder Bot! Use /help to see all available commands.")
        except Exception as e2:
            logger.exception(f"Error sending fallback message: {e2}")

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Send a message with all available commands when the command /help is issued."""
    help_text = "🤖 Available Commands:\n\n"
    
    for command, description in COMMAND_DESCRIPTIONS.items():
        help_text += f"/{command} - {description}\n"
    
    # Create keyboard with quick action buttons
    keyboard = [
        [InlineKeyboardButton("🔝 Top Yields", callback_data="cmd_top_yields"),
         InlineKeyboardButton("💰 Token Price", callback_data="cmd_token_price")],
        [InlineKeyboardButton("📊 Market Sentiment", callback_data="cmd_market_sentiment"),
         InlineKeyboardButton("📈 Trading Signals", callback_data="cmd_trading_signals")],
        [InlineKeyboardButton("🎯 Yield Recommendations", callback_data="cmd_recommend_yields"),
         InlineKeyboardButton("🌾 Yield Entry", callback_data="cmd_yield_entry")],
        [InlineKeyboardButton("⛓️ By Chain", callback_data="cmd_yield_by_chain"),
         InlineKeyboardButton("📦 By Protocol", callback_data="cmd_yield_by_protocol")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    try:
        await update.message.reply_text(help_text, reply_markup=reply_markup)
    except Exception as e:
        logger.error(f"Error sending help message: {e}")
        # Fallback: send without formatting
        await update.message.reply_text(help_text.replace("🤖", ""), reply_markup=reply_markup)
    
    logger.info(f"User {update.effective_user.id} requested help")

async def top_yields_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Get top yield opportunities."""
    try:
        # Get limit from args or default to 5
        limit = 5
        if context.args and context.args[0].isdigit():
            limit = min(int(context.args[0]), 20)  # Cap at 20 to avoid huge messages
        
        # Send typing action
        await update.message.chat.send_action(action="typing")
        
        # Get top yields
        yields = await get_top_yields(limit)
        
        if not yields or len(yields) == 0:
            await update.message.reply_text("Sorry, I couldn't find any yield opportunities at the moment.")
            return
        
        # Format response
        response = f"🔝 Top {len(yields)} Yield Opportunities\n\n"
        
        for i, yield_data in enumerate(yields, 1):
            response += (
                f"{i}. {yield_data.get('protocol', 'Unknown')} on {yield_data.get('chain', 'Unknown')}\n"
                f"   Pool: {yield_data.get('name', 'Unknown')}\n"
                f"   APY: {yield_data.get('apy', 'N/A')}\n"
                f"   TVL: {yield_data.get('tvl', 'N/A')}\n"
                f"   Risk Score: {yield_data.get('risk_score', 'N/A')}\n\n"
            )
        
        # Add analyze button for the first yield
        keyboard = [
            [InlineKeyboardButton("🔍 Analyze Top Opportunity", callback_data=f"analyze_yield_{0}")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        # Split long messages if needed (Telegram limit is 4096 characters)
        if len(response) > 4000:
            # Send in chunks
            chunks = [response[i:i+4000] for i in range(0, len(response), 4000)]
            for chunk in chunks[:-1]:
                await update.message.reply_text(chunk)
            await update.message.reply_text(chunks[-1], reply_markup=reply_markup)
        else:
            await update.message.reply_text(response, reply_markup=reply_markup)
        logger.info(f"User {update.effective_user.id} requested top {limit} yields")
    except Exception as e:
        logger.exception(f"Error in top_yields_command: {e}")
        await update.message.reply_text(
            "❌ Sorry, I couldn't fetch yield opportunities right now. "
            "This might be due to API issues or network problems. Please try again in a moment."
        )

async def yield_by_protocol_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Get yields for a specific protocol."""
    try:
        if not context.args or not context.args[0]:
            await update.message.reply_text("Please specify a protocol name. Example: /yield_by_protocol aave")
            return
        
        protocol = context.args[0].lower()
        
        # Send typing action
        await update.message.chat.send_action(action="typing")
        
        # Get yields by protocol
        yields = await get_yield_by_protocol(protocol)
        
        if not yields or len(yields) == 0:
            await update.message.reply_text(f"Sorry, I couldn't find any yield opportunities for {protocol}.")
            return
        
        # Format response
        response = f"📊 Yield Opportunities on {protocol.capitalize()}\n\n"
        
        for i, yield_data in enumerate(yields, 1):
            response += (
                f"{i}. {yield_data.get('name', 'Unknown')} on {yield_data.get('chain', 'Unknown')}\n"
                f"   APY: {yield_data.get('apy', 'N/A')}\n"
                f"   TVL: {yield_data.get('tvl', 'N/A')}\n\n"
            )
        
        # Add analyze buttons for the first 3 yields (or fewer if less available)
        keyboard = []
        for i in range(min(3, len(yields))):
            keyboard.append([InlineKeyboardButton(f"🔍 Analyze Option {i+1}", callback_data=f"analyze_yield_{i}")])
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(response, reply_markup=reply_markup)
        logger.info(f"User {update.effective_user.id} requested yields for protocol {protocol}")
    except Exception as e:
        logger.exception(f"Error in yield_by_protocol_command: {e}")
        await update.message.reply_text("Sorry, an error occurred while fetching yield opportunities.")

async def yield_by_chain_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Get yields for a specific blockchain."""
    try:
        if not context.args or not context.args[0]:
            await update.message.reply_text("Please specify a blockchain name. Example: /yield_by_chain ethereum")
            return
        
        chain = context.args[0].lower()
        
        # Send typing action
        await update.message.chat.send_action(action="typing")
        
        # Get yields by chain
        yields = await get_yield_by_chain(chain)
        
        if not yields or len(yields) == 0:
            await update.message.reply_text(f"Sorry, I couldn't find any yield opportunities on {chain}.")
            return
        
        # Format response
        response = f"⛓️ Yield Opportunities on {chain.capitalize()}\n\n"
        
        for i, yield_data in enumerate(yields, 1):
            response += (
                f"{i}. {yield_data.get('protocol', 'Unknown')} - {yield_data.get('name', 'Unknown')}\n"
                f"   APY: {yield_data.get('apy', 'N/A')}\n"
                f"   TVL: {yield_data.get('tvl', 'N/A')}\n\n"
            )
        
        # Add analyze buttons for the first 3 yields (or fewer if less available)
        keyboard = []
        for i in range(min(3, len(yields))):
            keyboard.append([InlineKeyboardButton(f"🔍 Analyze Option {i+1}", callback_data=f"analyze_yield_{i}")])
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(response, reply_markup=reply_markup)
        logger.info(f"User {update.effective_user.id} requested yields for chain {chain}")
    except Exception as e:
        logger.exception(f"Error in yield_by_chain_command: {e}")
        await update.message.reply_text("Sorry, an error occurred while fetching yield opportunities.")

async def compare_yields_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Compare yields between protocols."""
    try:
        if not context.args or not context.args[0]:
            await update.message.reply_text("Please specify protocols to compare. Example: /compare_yields aave,compound")
            return
        
        # Parse protocols from comma-separated list
        protocols = [p.strip().lower() for p in context.args[0].split(',')]
        
        if len(protocols) < 2:
            await update.message.reply_text("Please specify at least two protocols to compare.")
            return
        
        # Send typing action
        await update.message.chat.send_action(action="typing")
        
        # Get yield comparison (only compare first two protocols)
        comparison = await get_yield_comparison(protocols[0], protocols[1])
        
        if not comparison or 'error' in comparison:
            await update.message.reply_text(f"Sorry, I couldn't find comparable yield opportunities for these protocols.")
            return
        
        # Format response
        response = f"🔄 Yield Comparison\n\n"
        response += f"{comparison.get('protocol1', 'Unknown').capitalize()}:\n"
        response += f"   Average APY: {comparison.get('protocol1_avg_apy', 'N/A')}\n"
        response += f"   Pools: {comparison.get('protocol1_pools', 0)}\n\n"
        response += f"{comparison.get('protocol2', 'Unknown').capitalize()}:\n"
        response += f"   Average APY: {comparison.get('protocol2_avg_apy', 'N/A')}\n"
        response += f"   Pools: {comparison.get('protocol2_pools', 0)}\n\n"
        response += f"Difference: {comparison.get('difference', 'N/A')}\n"
        response += f"Winner: {comparison.get('winner', 'N/A').capitalize()}\n"
        
        # Add explain comparison button
        keyboard = [
            [InlineKeyboardButton("🧠 Explain Comparison", callback_data="explain_comparison")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        # Store comparison data in context for callback
        context.user_data['comparison_data'] = comparison
        
        await update.message.reply_text(response, reply_markup=reply_markup)
        logger.info(f"User {update.effective_user.id} compared yields for protocols: {', '.join(protocols)}")
    except Exception as e:
        logger.exception(f"Error in compare_yields_command: {e}")
        await update.message.reply_text("Sorry, an error occurred while comparing yield opportunities.")

async def recommend_yields_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Get personalized yield recommendations."""
    try:
        # Default to 'all' if no preference specified
        preference = 'all'
        if context.args and context.args[0]:
            preference = context.args[0].lower()
        
        # Send typing action
        await update.message.chat.send_action(action="typing")
        
        # Get yield recommendations
        recommendations = await get_yield_recommendations(preference)
        
        if not recommendations or len(recommendations) == 0:
            await update.message.reply_text(f"Sorry, I couldn't find any yield recommendations for '{preference}'.")
            return
        
        # Format response
        response = f"🎯 Recommended Yield Opportunities for '{preference}'\n\n"
        
        for i, yield_data in enumerate(recommendations, 1):
            response += (
                f"{i}. {yield_data.get('protocol', 'Unknown')} on {yield_data.get('chain', 'Unknown')}\n"
                f"   Pool: {yield_data.get('name', 'Unknown')}\n"
                f"   APY: {yield_data.get('apy', 'N/A')}\n"
                f"   TVL: {yield_data.get('tvl', 'N/A')}\n"
                f"   Risk Score: {yield_data.get('risk_score', 'N/A')}\n\n"
            )
        
        # Add analyze buttons for the first 3 recommendations (or fewer if less available)
        keyboard = []
        for i in range(min(3, len(recommendations))):
            keyboard.append([InlineKeyboardButton(f"🔍 Analyze Option {i+1}", callback_data=f"analyze_yield_{i}")])
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        # Store yield data in context for callback
        context.user_data['yield_data'] = recommendations
        
        # Split long messages if needed
        if len(response) > 4000:
            chunks = [response[i:i+4000] for i in range(0, len(response), 4000)]
            for chunk in chunks[:-1]:
                await update.message.reply_text(chunk)
            await update.message.reply_text(chunks[-1], reply_markup=reply_markup)
        else:
            await update.message.reply_text(response, reply_markup=reply_markup)
        logger.info(f"User {update.effective_user.id} requested yield recommendations for '{preference}'")
    except Exception as e:
        logger.exception(f"Error in recommend_yields_command: {e}")
        await update.message.reply_text(
            f"❌ Sorry, I couldn't fetch yield recommendations for '{preference}' right now. "
            "Please try again in a moment or try a different preference (e.g., 'stable', 'high', 'low')."
        )

async def token_price_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Get current price of a token."""
    try:
        if not context.args or not context.args[0]:
            await update.message.reply_text(
                "Please specify a token.\n\n"
                "Examples:\n"
                "• /token_price bitcoin\n"
                "• /token_price 0x1234... (contract address)\n"
                "• /token_price 0x1234... ethereum (with chain)"
            )
            return
        
        token_id = context.args[0].lower()
        chain = context.args[1].lower() if len(context.args) > 1 else None
        
        # Send typing action
        await update.message.chat.send_action(action="typing")
        
        # Get token price (supports both token IDs and contract addresses)
        price_data = await get_token_price(token_id, chain)
        
        if not price_data:
            # Check if it looks like a contract address
            if token_id.startswith('0x') or (len(token_id) >= 32 and len(token_id) <= 44):
                await update.message.reply_text(
                    f"❌ Sorry, I couldn't find price data for contract address {token_id[:10]}...\n\n"
                    "This might be because:\n"
                    "• The contract is not listed on CoinGecko\n"
                    "• You need to specify the chain (e.g., /token_price 0x123... ethereum)\n"
                    "• The contract address is incorrect"
                )
            else:
                await update.message.reply_text(
                    f"❌ Sorry, I couldn't find price data for {token_id}.\n\n"
                    "Try:\n"
                    "• Using the CoinGecko token ID (e.g., 'bitcoin', 'ethereum')\n"
                    "• Using a contract address (e.g., '0x1234...')\n"
                    "• Checking the token name spelling"
                )
            return
        
        # Format response
        token_name = price_data.get('name', token_id.capitalize())
        token_symbol = price_data.get('symbol', '')
        if token_symbol:
            response = f"💰 {token_name} ({token_symbol}) Price\n\n"
        else:
            response = f"💰 {token_name} Price\n\n"
        response += f"Current Price: {price_data['price']}\n"
        response += f"24h Change: {price_data['change_24h']}\n"
        
        # Add sentiment analysis button
        keyboard = [
            [InlineKeyboardButton("🧠 Get Sentiment Analysis", callback_data=f"token_sentiment_{token_id}")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(response, reply_markup=reply_markup)
        logger.info(f"User {update.effective_user.id} requested price for {token_id}")
    except Exception as e:
        logger.exception(f"Error in token_price_command: {e}")
        await update.message.reply_text(
            f"❌ Sorry, I couldn't fetch the price for {token_id}. "
            "Please check the token name and try again. Example: /token_price bitcoin"
        )

async def market_sentiment_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Get overall market sentiment."""
    try:
        # Send typing action
        await update.message.chat.send_action(action="typing")
        
        # Get market sentiment
        sentiment_data = await get_market_sentiment()
        
        if not sentiment_data:
            await update.message.reply_text("Sorry, I couldn't fetch market sentiment data at the moment.")
            return
        
        # Format response
        response = f"📊 Market Sentiment\n\n"
        response += f"Overall: {sentiment_data['sentiment'].capitalize()}\n"
        response += f"24h Average Change: {sentiment_data['avg_change_24h']}\n\n"
        
        # Add top gainers
        response += "Top Gainers:\n"
        for coin in sentiment_data['top_gainers']:
            response += f"- {coin['name']} ({coin['symbol']}): {coin['change_24h']}\n"
        
        response += "\nTop Losers:\n"
        for coin in sentiment_data['top_losers']:
            response += f"- {coin['name']} ({coin['symbol']}): {coin['change_24h']}\n"
        
        # Add AI analysis button
        keyboard = [
            [InlineKeyboardButton("🧠 Get AI Analysis", callback_data="analyze_market_sentiment")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        # Store sentiment data in context for callback
        context.user_data['market_sentiment'] = sentiment_data
        
        await update.message.reply_text(response, reply_markup=reply_markup)
        logger.info(f"User {update.effective_user.id} requested market sentiment")
    except Exception as e:
        logger.exception(f"Error in market_sentiment_command: {e}")
        await update.message.reply_text("Sorry, an error occurred while fetching market sentiment.")

async def token_sentiment_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Get sentiment analysis for a token."""
    try:
        if not context.args or not context.args[0]:
            await update.message.reply_text(
                "Please specify a token.\n\n"
                "Examples:\n"
                "• /token_sentiment ethereum\n"
                "• /token_sentiment 0x1234... (contract address)\n"
                "• /token_sentiment 0x1234... ethereum (with chain)"
            )
            return
        
        token_id = context.args[0].lower()
        chain = context.args[1].lower() if len(context.args) > 1 else None
        
        # Send typing action
        await update.message.chat.send_action(action="typing")
        
        # Get token sentiment (supports both token IDs and contract addresses)
        sentiment_data = await get_token_sentiment(token_id, chain)
        
        if not sentiment_data:
            await update.message.reply_text(f"Sorry, I couldn't find sentiment data for {token_id}.")
            return
        
        # Format response
        response = f"🔍 {sentiment_data['name']} ({sentiment_data['symbol']}) Sentiment\n\n"
        response += f"Current Price: {sentiment_data['price']}\n"
        response += f"Sentiment: {sentiment_data['sentiment'].capitalize()}\n\n"
        
        response += "Price Changes:\n"
        response += f"24h: {sentiment_data['change_24h']}\n"
        response += f"7d: {sentiment_data['change_7d']}\n"
        response += f"30d: {sentiment_data['change_30d']}\n\n"
        
        response += f"Market Cap: {sentiment_data['market_cap']}\n"
        response += f"24h Volume: {sentiment_data['volume_24h']}\n"
        
        # Add trading signals and AI analysis buttons
        keyboard = [
            [InlineKeyboardButton("📈 Trading Signals", callback_data=f"trading_signals_{token_id}")],
            [InlineKeyboardButton("🧠 AI Analysis", callback_data=f"analyze_token_{token_id}")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        # Store sentiment data in context for callback
        context.user_data['token_sentiment'] = sentiment_data
        
        await update.message.reply_text(response, reply_markup=reply_markup)
        logger.info(f"User {update.effective_user.id} requested sentiment for {token_id}")
    except Exception as e:
        logger.exception(f"Error in token_sentiment_command: {e}")
        await update.message.reply_text(
            f"❌ Sorry, I couldn't fetch sentiment for {token_id}. "
            "Please check the token name and try again. Example: /token_sentiment ethereum"
        )

async def trading_signals_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Get trading signals for a token."""
    try:
        if not context.args or not context.args[0]:
            await update.message.reply_text("Please specify a token. Example: /trading_signals bitcoin")
            return
        
        token_id = context.args[0].lower()
        
        # Send typing action
        await update.message.chat.send_action(action="typing")
        
        # Get trading signals
        signals_data = await get_trading_signals(token_id)
        
        if not signals_data:
            await update.message.reply_text(f"Sorry, I couldn't find trading signals for {token_id}.")
            return
        
        # Format response
        response = f"📈 {signals_data['name']} ({signals_data['symbol']}) Trading Signals\n\n"
        response += f"Current Price: {signals_data['price']}\n\n"
        
        response += "Signals:\n"
        for signal in signals_data['signals']:
            signal_emoji = "🟢" if signal['signal'] in ['strong_buy', 'buy', 'buy_dip'] else \
                          "🔴" if signal['signal'] in ['strong_sell', 'sell', 'sell_rally'] else "⚪️"
            
            signal_text = signal['signal'].replace('_', ' ').capitalize()
            response += f"{signal_emoji} {signal['type'].capitalize()}: {signal_text}\n"
            response += f"   Reason: {signal['reason']}\n\n"
        
        # Add yield entry recommendation button
        keyboard = [
            [InlineKeyboardButton("🌾 Yield Entry Recommendation", callback_data=f"yield_entry_{token_id}")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(response, reply_markup=reply_markup)
        logger.info(f"User {update.effective_user.id} requested trading signals for {token_id}")
    except Exception as e:
        logger.exception(f"Error in trading_signals_command: {e}")
        await update.message.reply_text(
            f"❌ Sorry, I couldn't fetch trading signals for {token_id}. "
            "Please check the token name and try again. Example: /trading_signals bitcoin"
        )

async def yield_entry_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Check if it's a good time to enter a yield position."""
    try:
        if not context.args or not context.args[0]:
            await update.message.reply_text(
                "Please specify a token.\n\n"
                "Examples:\n"
                "• /yield_entry ethereum\n"
                "• /yield_entry 0x1234... (contract address)\n"
                "• /yield_entry 0x1234... ethereum (with chain)"
            )
            return
        
        token_id = context.args[0].lower()
        chain = context.args[1].lower() if len(context.args) > 1 else None
        
        # Send typing action
        await update.message.chat.send_action(action="typing")
        
        # Get yield entry recommendation (supports contract addresses via get_trading_signals)
        recommendation = await get_yield_entry_recommendation(token_id, chain)
        
        if not recommendation:
            await update.message.reply_text(f"Sorry, I couldn't generate a yield entry recommendation for {token_id}.")
            return
        
        # Format response
        response = f"🌾 {recommendation['name']} ({recommendation['symbol']}) Yield Entry Recommendation\n\n"
        response += f"Current Price: {recommendation['price']}\n"
        response += f"Recommendation: {'✅ Enter now' if recommendation['enter_now'] else '⏳ Wait'}\n"
        response += f"Confidence: {recommendation['confidence'].capitalize()}\n\n"
        
        response += "Reasoning:\n"
        for reason in recommendation['reasoning']:
            response += f"- {reason}\n"
        
        # Add AI explanation button
        keyboard = [
            [InlineKeyboardButton("🧠 Get Detailed Explanation", callback_data=f"explain_yield_entry")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        # Store recommendation data in context for callback
        context.user_data['yield_entry_recommendation'] = recommendation
        
        await update.message.reply_text(response, reply_markup=reply_markup)
        logger.info(f"User {update.effective_user.id} requested yield entry recommendation for {token_id}")
    except Exception as e:
        logger.exception(f"Error in yield_entry_command: {e}")
        await update.message.reply_text(
            f"❌ Sorry, I couldn't generate a yield entry recommendation for {token_id}. "
            "Please check the token name and try again. Example: /yield_entry ethereum"
        )

async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle button callbacks."""
    query = update.callback_query
    await query.answer()
    
    try:
        callback_data = query.data
        
        # Handle command buttons (cmd_*)
        if callback_data.startswith("cmd_"):
            command = callback_data.replace("cmd_", "")
            
            # Send typing action
            await query.message.chat.send_action(action="typing")
            
            # Route to appropriate command handler
            if command == "top_yields":
                # Create a fake update with command
                fake_update = Update(
                    update_id=update.update_id,
                    message=query.message,
                    callback_query=None
                )
                await top_yields_command(fake_update, context)
            elif command == "help":
                fake_update = Update(
                    update_id=update.update_id,
                    message=query.message,
                    callback_query=None
                )
                await help_command(fake_update, context)
            elif command == "market_sentiment":
                fake_update = Update(
                    update_id=update.update_id,
                    message=query.message,
                    callback_query=None
                )
                await market_sentiment_command(fake_update, context)
            elif command == "recommend_yields":
                fake_update = Update(
                    update_id=update.update_id,
                    message=query.message,
                    callback_query=None
                )
                await recommend_yields_command(fake_update, context)
            elif command == "token_price":
                # For commands that need parameters, ask user
                await query.message.reply_text(
                    "💰 Please enter the token name.\n\n"
                    "Example: /token_price bitcoin\n\n"
                    "Or use quick buttons:",
                    reply_markup=InlineKeyboardMarkup([
                        [InlineKeyboardButton("Bitcoin", callback_data="token_price_btc"),
                         InlineKeyboardButton("Ethereum", callback_data="token_price_eth")],
                        [InlineKeyboardButton("Solana", callback_data="token_price_sol"),
                         InlineKeyboardButton("BNB", callback_data="token_price_bnb")],
                        [InlineKeyboardButton("🦊 Meme Tokens", callback_data="meme_tokens_menu")]
                    ])
                )
            elif command == "trading_signals":
                await query.message.reply_text(
                    "📈 Please enter the token name.\n\n"
                    "Example: /trading_signals bitcoin\n\n"
                    "Or use quick buttons:",
                    reply_markup=InlineKeyboardMarkup([
                        [InlineKeyboardButton("Bitcoin", callback_data="trading_signals_btc"),
                         InlineKeyboardButton("Ethereum", callback_data="trading_signals_eth")],
                        [InlineKeyboardButton("Solana", callback_data="trading_signals_sol"),
                         InlineKeyboardButton("BNB", callback_data="trading_signals_bnb")],
                        [InlineKeyboardButton("🦊 Meme Tokens", callback_data="meme_signals_menu")]
                    ])
                )
            elif command == "yield_entry":
                await query.message.reply_text(
                    "🌾 Please enter the token name.\n\n"
                    "Example: /yield_entry ethereum\n\n"
                    "Or use quick buttons:",
                    reply_markup=InlineKeyboardMarkup([
                        [InlineKeyboardButton("Bitcoin", callback_data="yield_entry_btc"),
                         InlineKeyboardButton("Ethereum", callback_data="yield_entry_eth")],
                        [InlineKeyboardButton("Solana", callback_data="yield_entry_sol"),
                         InlineKeyboardButton("BNB", callback_data="yield_entry_bnb")]
                    ])
                )
            elif command == "yield_by_chain":
                await query.message.reply_text(
                    "⛓️ Please enter the chain name.\n\n"
                    "Example: /yield_by_chain ethereum\n\n"
                    "Or use quick buttons:",
                    reply_markup=InlineKeyboardMarkup([
                        [InlineKeyboardButton("Ethereum", callback_data="yield_chain_ethereum"),
                         InlineKeyboardButton("Solana", callback_data="yield_chain_solana")],
                        [InlineKeyboardButton("BSC", callback_data="yield_chain_bsc"),
                         InlineKeyboardButton("Polygon", callback_data="yield_chain_polygon")]
                    ])
                )
            elif command == "yield_by_protocol":
                await query.message.reply_text(
                    "📦 Please enter the protocol name.\n\n"
                    "Example: /yield_by_protocol aave\n\n"
                    "Or use quick buttons:",
                    reply_markup=InlineKeyboardMarkup([
                        [InlineKeyboardButton("Aave", callback_data="yield_protocol_aave"),
                         InlineKeyboardButton("Compound", callback_data="yield_protocol_compound")],
                        [InlineKeyboardButton("Uniswap", callback_data="yield_protocol_uniswap"),
                         InlineKeyboardButton("Curve", callback_data="yield_protocol_curve")]
                    ])
                )
            return
        
        # Handle meme tokens menu
        if callback_data == "meme_tokens_menu":
            await query.message.reply_text(
                "🦊 Popular Meme Tokens:\n\n"
                "Select a meme token to get its price:",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("🐕 Dogecoin", callback_data="token_price_dogecoin"),
                     InlineKeyboardButton("🐕 Shiba Inu", callback_data="token_price_shiba-inu")],
                    [InlineKeyboardButton("🐸 Pepe", callback_data="token_price_pepe"),
                     InlineKeyboardButton("🐶 Floki", callback_data="token_price_floki")],
                    [InlineKeyboardButton("🎩 Bonk", callback_data="token_price_bonk"),
                     InlineKeyboardButton("🐱 Popcat", callback_data="token_price_popcat")],
                    [InlineKeyboardButton("🔙 Back", callback_data="cmd_token_price")]
                ])
            )
            return
        
        if callback_data == "meme_signals_menu":
            await query.message.reply_text(
                "🦊 Meme Token Trading Signals:\n\n"
                "Select a meme token:",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("🐕 Dogecoin", callback_data="trading_signals_dogecoin"),
                     InlineKeyboardButton("🐕 Shiba Inu", callback_data="trading_signals_shiba-inu")],
                    [InlineKeyboardButton("🐸 Pepe", callback_data="trading_signals_pepe"),
                     InlineKeyboardButton("🐶 Floki", callback_data="trading_signals_floki")],
                    [InlineKeyboardButton("🎩 Bonk", callback_data="trading_signals_bonk"),
                     InlineKeyboardButton("🐱 Popcat", callback_data="trading_signals_popcat")],
                    [InlineKeyboardButton("🔙 Back", callback_data="cmd_trading_signals")]
                ])
            )
            return
        
        # Handle token price quick buttons
        if callback_data.startswith("token_price_"):
            token = callback_data.replace("token_price_", "")
            token_map = {
                "btc": "bitcoin", 
                "eth": "ethereum", 
                "sol": "solana", 
                "bnb": "binancecoin",
                "dogecoin": "dogecoin",
                "shiba-inu": "shiba-inu",
                "pepe": "pepe",
                "floki": "floki",
                "bonk": "bonk",
                "popcat": "popcat"
            }
            token_id = token_map.get(token, token)
            fake_update = Update(
                update_id=update.update_id,
                message=query.message,
                callback_query=None
            )
            # Create fake context with args
            context.args = [token_id]
            await token_price_command(fake_update, context)
            return
        
        # Handle trading signals quick buttons
        if callback_data.startswith("trading_signals_"):
            token = callback_data.replace("trading_signals_", "")
            token_map = {
                "btc": "bitcoin", 
                "eth": "ethereum", 
                "sol": "solana", 
                "bnb": "binancecoin",
                "dogecoin": "dogecoin",
                "shiba-inu": "shiba-inu",
                "pepe": "pepe",
                "floki": "floki",
                "bonk": "bonk",
                "popcat": "popcat"
            }
            token_id = token_map.get(token, token)
            fake_update = Update(
                update_id=update.update_id,
                message=query.message,
                callback_query=None
            )
            context.args = [token_id]
            await trading_signals_command(fake_update, context)
            return
        
        # Handle yield entry quick buttons
        if callback_data.startswith("yield_entry_"):
            token = callback_data.replace("yield_entry_", "")
            token_map = {"btc": "bitcoin", "eth": "ethereum", "sol": "solana", "bnb": "binancecoin"}
            token_id = token_map.get(token, token)
            fake_update = Update(
                update_id=update.update_id,
                message=query.message,
                callback_query=None
            )
            context.args = [token_id]
            await yield_entry_command(fake_update, context)
            return
        
        # Handle yield by chain quick buttons
        if callback_data.startswith("yield_chain_"):
            chain = callback_data.replace("yield_chain_", "")
            fake_update = Update(
                update_id=update.update_id,
                message=query.message,
                callback_query=None
            )
            context.args = [chain]
            await yield_by_chain_command(fake_update, context)
            return
        
        # Handle yield by protocol quick buttons
        if callback_data.startswith("yield_protocol_"):
            protocol = callback_data.replace("yield_protocol_", "")
            fake_update = Update(
                update_id=update.update_id,
                message=query.message,
                callback_query=None
            )
            context.args = [protocol]
            await yield_by_protocol_command(fake_update, context)
            return
        
        # Send typing action
        await query.message.chat.send_action(action="typing")
        
        if callback_data.startswith("analyze_yield_"):
            # Extract yield index
            index = int(callback_data.split("_")[-1])
            
            # Get yield data from context
            yield_data = context.user_data.get('yield_data', [])
            if not yield_data or index >= len(yield_data):
                await query.message.reply_text("Sorry, I couldn't find the yield data to analyze.")
                return
            
            # Analyze yield opportunity
            analysis = await analyze_yield_opportunity(yield_data[index])
            
            await query.message.reply_text(f"🧠 AI Analysis\n\n{analysis}", )
        
        elif callback_data == "explain_comparison":
            # Get comparison data from context
            comparison_data = context.user_data.get('comparison_data', [])
            if not comparison_data:
                await query.message.reply_text("Sorry, I couldn't find the comparison data to explain.")
                return
            
            # Explain yield comparison
            explanation = await explain_yield_comparison(comparison_data)
            
            await query.message.reply_text(f"🧠 Comparison Explanation\n\n{explanation}", )
        
        elif callback_data.startswith("token_sentiment_"):
            # Extract token id
            token_id = callback_data.split("_")[-1]
            
            # Get token sentiment
            sentiment_data = await get_token_sentiment(token_id)
            if not sentiment_data:
                await query.message.reply_text(f"Sorry, I couldn't find sentiment data for {token_id}.")
                return
            
            # Format response
            response = f"🔍 {sentiment_data['name']} ({sentiment_data['symbol']}) Sentiment\n\n"
            response += f"Current Price: {sentiment_data['price']}\n"
            response += f"Sentiment: {sentiment_data['sentiment'].capitalize()}\n\n"
            
            response += "Price Changes:\n"
            response += f"24h: {sentiment_data['change_24h']}\n"
            response += f"7d: {sentiment_data['change_7d']}\n"
            response += f"30d: {sentiment_data['change_30d']}\n\n"
            
            response += f"Market Cap: {sentiment_data['market_cap']}\n"
            response += f"24h Volume: {sentiment_data['volume_24h']}\n"
            
            await query.message.reply_text(response, )
        
        elif callback_data == "analyze_market_sentiment":
            # Get market sentiment data from context
            sentiment_data = context.user_data.get('market_sentiment', None)
            if not sentiment_data:
                await query.message.reply_text("Sorry, I couldn't find the market sentiment data to analyze.")
                return
            
            # Summarize market sentiment
            summary = await summarize_market_sentiment(sentiment_data)
            
            await query.message.reply_text(f"🧠 Market Analysis\n\n{summary}", )
        
        elif callback_data.startswith("analyze_token_"):
            # Extract token id
            token_id = callback_data.split("_")[-1]
            
            # Get token sentiment
            token_data = await get_token_sentiment(token_id)
            if not token_data:
                await query.message.reply_text(f"Sorry, I couldn't find data for {token_id}.")
                return
            
            # Get market sentiment for context
            market_sentiment = await get_market_sentiment()
            
            # Generate trading insight
            insight = await generate_trading_insight(token_data, market_sentiment)
            
            await query.message.reply_text(f"🧠 Trading Insights\n\n{insight}", )
        
        # Note: trading_signals_ and yield_entry_ handlers are now above in the quick button section
        # This handles other yield_entry_ callbacks (from other buttons, not quick buttons)
        elif callback_data.startswith("yield_entry_"):
            # Extract token id (everything after "yield_entry_")
            token_id = callback_data.replace("yield_entry_", "")
            
            # Skip if it's a quick button code (btc, eth, sol, bnb) - already handled above
            if token_id in ["btc", "eth", "sol", "bnb"]:
                return
            
            # Get yield entry recommendation
            recommendation = await get_yield_entry_recommendation(token_id)
            if not recommendation:
                await query.message.reply_text(f"Sorry, I couldn't generate a yield entry recommendation for {token_id}.")
                return
            
            # Format response
            response = f"🌾 {recommendation['name']} ({recommendation['symbol']}) Yield Entry Recommendation\n\n"
            response += f"Current Price: {recommendation['price']}\n"
            response += f"Recommendation: {'✅ Enter now' if recommendation['enter_now'] else '⏳ Wait'}\n"
            response += f"Confidence: {recommendation['confidence'].capitalize()}\n\n"
            
            response += "Reasoning:\n"
            for reason in recommendation['reasoning']:
                response += f"- {reason}\n"
            
            # Store recommendation data in context for callback
            context.user_data['yield_entry_recommendation'] = recommendation
            
            # Add AI explanation button
            keyboard = [
                [InlineKeyboardButton("🧠 Get Detailed Explanation", callback_data="explain_yield_entry")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await query.message.reply_text(response, reply_markup=reply_markup)
        
        elif callback_data == "explain_yield_entry":
            # Get yield entry recommendation from context
            recommendation = context.user_data.get('yield_entry_recommendation', None)
            if not recommendation:
                await query.message.reply_text("Sorry, I couldn't find the yield entry recommendation to explain.")
                return
            
            # Explain yield entry recommendation
            explanation = await explain_yield_entry_recommendation(recommendation)
            
            await query.message.reply_text(f"🧠 Detailed Explanation\n\n{explanation}", )
        
        else:
            await query.message.reply_text("Sorry, I couldn't process that request.")
        
        logger.info(f"User {update.effective_user.id} clicked button: {callback_data}")
    except Exception as e:
        logger.exception(f"Error in button_callback: {e}")
        await query.message.reply_text("Sorry, an error occurred while processing your request.")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle non-command messages."""
    message_text = update.message.text
    user_id = update.effective_user.id
    
    # Log the message with more details for debugging
    logger.info(f"Received message from user {user_id}: {message_text}")
    logger.info(f"Full update object: {update}")
    
    # For now, just provide help message for non-command messages
    await update.message.reply_text(
        "I can help you find the best yield opportunities in DeFi and provide market insights. "
        "Use /help to see all available commands."
    )

def setup_bot(request_timeout=None):
    """Setup and return the bot application."""
    # Create the Application with timeout settings
    # In python-telegram-bot v22+, use connect_timeout, read_timeout, write_timeout, and pool_timeout
    builder = Application.builder().token(Config.TELEGRAM_BOT_TOKEN)
    
    if request_timeout:
        # Set all timeout values to the specified timeout
        builder = builder.connect_timeout(request_timeout)
        builder = builder.read_timeout(request_timeout)
        builder = builder.write_timeout(request_timeout)
        builder = builder.pool_timeout(request_timeout)
    
    application = builder.build()
    
    # Add command handlers - start command registered first
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("top_yields", top_yields_command))
    application.add_handler(CommandHandler("yield_by_protocol", yield_by_protocol_command))
    application.add_handler(CommandHandler("yield_by_chain", yield_by_chain_command))
    application.add_handler(CommandHandler("compare_yields", compare_yields_command))
    application.add_handler(CommandHandler("recommend_yields", recommend_yields_command))
    application.add_handler(CommandHandler("token_price", token_price_command))
    application.add_handler(CommandHandler("market_sentiment", market_sentiment_command))
    application.add_handler(CommandHandler("token_sentiment", token_sentiment_command))
    application.add_handler(CommandHandler("trading_signals", trading_signals_command))
    application.add_handler(CommandHandler("yield_entry", yield_entry_command))
    
    # Add callback query handler for buttons
    application.add_handler(CallbackQueryHandler(button_callback))
    
    # Add message handler for non-command messages
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    return application
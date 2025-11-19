# Railway Deployment Guide

This guide will help you deploy the DeFi Yield Finder Bot on Railway.

## Prerequisites

1. A Railway account (sign up at [railway.app](https://railway.app))
2. A GitHub account (or GitLab/Bitbucket)
3. Your Telegram Bot Token from [@BotFather](https://t.me/BotFather)
4. Your Fireworks AI API Key (optional but recommended)

## Step 1: Prepare Your Repository

1. Make sure your code is committed to a Git repository (GitHub, GitLab, or Bitbucket)
2. Ensure you have a `.gitignore` file that excludes:
   - `venv/`
   - `.env`
   - `__pycache__/`
   - `*.pyc`
   - `logs/` (optional, or commit empty logs directory)

## Step 2: Deploy on Railway

### Option A: Deploy from GitHub

1. **Go to Railway Dashboard**
   - Visit [railway.app](https://railway.app)
   - Sign in with your GitHub account

2. **Create a New Project**
   - Click "New Project"
   - Select "Deploy from GitHub repo"
   - Choose your repository

3. **Configure the Project**
   - Railway will automatically detect it's a Python project
   - It will use the `Procfile` to know how to run the bot

### Option B: Deploy via Railway CLI

1. **Install Railway CLI**
   ```bash
   npm i -g @railway/cli
   ```

2. **Login to Railway**
   ```bash
   railway login
   ```

3. **Initialize Railway in your project**
   ```bash
   railway init
   ```

4. **Deploy**
   ```bash
   railway up
   ```

## Step 3: Configure Environment Variables

1. **In Railway Dashboard:**
   - Go to your project
   - Click on your service
   - Go to the "Variables" tab
   - Add the following environment variables:

   ```
   TELEGRAM_BOT_TOKEN=your_telegram_bot_token_here
   FIREWORKS_API_KEY=your_fireworks_api_key_here
   BOT_NAME=Dex Defi Bot
   LOG_LEVEL=INFO
   ```

2. **Required Variables:**
   - `TELEGRAM_BOT_TOKEN` - **REQUIRED** - Get from @BotFather on Telegram
   - `FIREWORKS_API_KEY` - Optional but recommended for AI features

3. **Optional Variables:**
   - `BOT_NAME` - Bot name (defaults to "Dex Defi Bot")
   - `LOG_LEVEL` - Logging level (defaults to "INFO")

## Step 4: Deploy

1. Railway will automatically:
   - Install Python dependencies from `requirements.txt`
   - Run the bot using the `Procfile` command: `python -m src.main`

2. **Check Logs:**
   - Go to the "Deployments" tab
   - Click on the latest deployment
   - View logs to see if the bot started successfully

3. **Monitor:**
   - The bot will start automatically
   - Check logs for: "Bot configured successfully"
   - The bot should be running and responding to commands

## Step 5: Verify Deployment

1. **Test the Bot:**
   - Open Telegram
   - Find your bot
   - Send `/start` command
   - The bot should respond

2. **Check Logs:**
   - If the bot doesn't respond, check Railway logs
   - Look for any error messages
   - Common issues:
     - Missing `TELEGRAM_BOT_TOKEN`
     - Network connectivity issues
     - API rate limits

## Troubleshooting

### Bot Not Starting

1. **Check Environment Variables:**
   - Ensure `TELEGRAM_BOT_TOKEN` is set correctly
   - Verify there are no extra spaces or quotes

2. **Check Logs:**
   - Railway logs will show the exact error
   - Common errors:
     - `TELEGRAM_BOT_TOKEN is not set` - Add the token in Variables
     - Import errors - Check `requirements.txt` is complete

3. **Verify Procfile:**
   - Should contain: `web: python -m src.main`
   - No extra spaces or characters

### Bot Crashes After Starting

1. **Check API Keys:**
   - Fireworks API key might be invalid
   - This won't prevent startup but some features won't work

2. **Check Memory:**
   - Railway free tier has memory limits
   - If you hit limits, upgrade your plan

3. **Check Logs:**
   - Look for specific error messages
   - Common issues:
     - Timeout errors (increase timeout in code)
     - API rate limits

## Railway-Specific Notes

- **No Port Required:** Telegram bots use webhooks or polling, no HTTP port needed
- **Always Running:** Railway keeps the process running 24/7
- **Auto-Deploy:** Railway can auto-deploy on git push (enable in settings)
- **Logs:** All logs are available in Railway dashboard
- **Scaling:** Railway can scale your bot if needed

## Cost

- Railway offers a free tier with $5 credit
- After free tier, pricing is based on usage
- A simple Telegram bot typically costs very little

## Updating the Bot

1. **Push to GitHub:**
   ```bash
   git add .
   git commit -m "Update bot"
   git push
   ```

2. **Railway will automatically:**
   - Detect the new commit
   - Rebuild and redeploy
   - Restart the bot with new code

## Support

If you encounter issues:
1. Check Railway logs
2. Verify environment variables
3. Test locally first
4. Check Railway status page


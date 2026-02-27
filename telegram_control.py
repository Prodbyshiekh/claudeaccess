from telegram.ext import Updater, CommandHandler
from trading_api import execute_trade
from config import TELEGRAM_TOKEN, TELEGRAM_AUTH_USERS

AUTO_MODE = {"enabled": True}

def start(update, context):
    update.message.reply_text("🟢 Trading Bot is online.")

def enable_auto(update, context):
    AUTO_MODE["enabled"] = True
    update.message.reply_text("✅ Auto trading ENABLED.")

def disable_auto(update, context):
    AUTO_MODE["enabled"] = False
    update.message.reply_text("🛑 Auto trading DISABLED.")

def status(update, context):
    update.message.reply_text(f"🔎 Auto mode is {'ENABLED' if AUTO_MODE['enabled'] else 'DISABLED'}.")

def trade(update, context):
    try:
        user_id = update.effective_user.id
        if user_id not in TELEGRAM_AUTH_USERS:
            update.message.reply_text("❌ Unauthorized.")
            return

        if len(context.args) < 3:
            update.message.reply_text("⚠️ Usage: /trade BUY|SELL <token> <amount>")
            return

        cmd, token, amount = context.args[0], context.args[1], float(context.args[2])
        if cmd.upper() not in ["BUY", "SELL"]:
            update.message.reply_text("⚠️ Invalid command. Use BUY or SELL")
            return

        result = execute_trade(token, cmd.lower(), amount)
        update.message.reply_text(f"✅ {cmd.upper()} order sent.\nResponse: {result}")

    except Exception as e:
        update.message.reply_text(f"⚠️ Error: {e}")

def run_telegram_bot():
    try:
        updater = Updater(token=TELEGRAM_TOKEN, use_context=True)
        dp = updater.dispatcher

        dp.add_handler(CommandHandler("start", start))
        dp.add_handler(CommandHandler("enable_auto", enable_auto))
        dp.add_handler(CommandHandler("disable_auto", disable_auto))
        dp.add_handler(CommandHandler("status", status))
        dp.add_handler(CommandHandler("trade", trade))

        print("🚀 Telegram bot is now listening...")
        updater.start_polling()
    except Exception as e:
        print(f"[ERROR] Failed to start Telegram bot: {e}")

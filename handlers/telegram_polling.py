import asyncio
import time
import traceback
import threading
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters

from settings import TelegramBotSettings
from telegram_bot.routers.telegram_router import bot_event_router
from background_workers import BackgroundWorkers

# Импортируем все игры, чтобы они добавились в GAMES_MODEL
from games.cups import CupsGameModel
from games.dice import DiceGameModel
from games.wheel import WheelGameModel
from games.double import DoubleGameModel
from games.aviator import AviatorGameModel
from games.mega_dice import MegaDiceGameModel
from games.black_time import BlackTimeGameModel
from games.lucky_coins import LuckyCoinsGameModel
from games.under_7_over import Under7OverGameModel
from games.dream_catcher import DreamCatcherGameModel


async def telegram_polling() -> None:
    """Обработка запросов через polling"""

    print("Starting Telegram bot polling...", flush=True)
    application = Application.builder().token(TelegramBotSettings.BOT_TOKEN).build()

    # Обработчик всех сообщений (включая команды и текстовые сообщения)
    async def message_handler(update: Update, context):
        print(f"[MESSAGE HANDLER] ===== MESSAGE HANDLER CALLED =====", flush=True)
        print(f"[MESSAGE HANDLER] Update ID: {update.update_id}", flush=True)
        print(f"[MESSAGE HANDLER] Has message: {update.message is not None}", flush=True)
        print(f"[MESSAGE HANDLER] Has callback_query: {update.callback_query is not None}", flush=True)
        
        # КРИТИЧНО: Пропускаем callback_query - они обрабатываются отдельным обработчиком
        if update.callback_query:
            print(f"[MESSAGE HANDLER] WARNING: Received callback_query in message_handler, skipping", flush=True)
            return
        
        if update.message:
            message_text = update.message.text[:50] if update.message.text else None
            print(f"[MESSAGE HANDLER] Message received: update_id={update.update_id}, chat_id={update.message.chat.id}, text={message_text}", flush=True)
        try:
                await bot_event_router(update, from_polling=True)
                print(f"[MESSAGE HANDLER] ✓ Message processed successfully", flush=True)
        except Exception as e:
            print(f"[MESSAGE HANDLER ERROR] {e}", flush=True)
            import traceback
            traceback.print_exc()
        else:
            print(f"[MESSAGE HANDLER] WARNING: update.message is None!", flush=True)

    # Обработчик callback query (нажатия на кнопки)
    async def callback_query_handler(update: Update, context):
        callback_received_time = time.time()
        print(f"[CALLBACK HANDLER] ===== CALLBACK QUERY RECEIVED =====", flush=True)
        print(f"[CALLBACK HANDLER] Update object: update_id={update.update_id}, has_callback_query={update.callback_query is not None}", flush=True)
        print(f"[CALLBACK HANDLER] Update type: {type(update)}, update dict keys: {dir(update)}", flush=True)
        try:
            if not update.callback_query:
                print(f"[CALLBACK HANDLER] WARNING: update.callback_query is None!", flush=True)
                # Проверяем все атрибуты update
                print(f"[CALLBACK HANDLER] Update attributes: message={update.message is not None}, callback_query={update.callback_query is not None}", flush=True)
                return
            
            callback_query = update.callback_query
            print(f"[CALLBACK HANDLER] Callback query id: {callback_query.id}, data: {callback_query.data[:100] if callback_query.data else None}", flush=True)
            
            # КРИТИЧНО: Отвечаем на callback query СРАЗУ, ДО ВСЕЙ ОБРАБОТКИ
            try:
                await callback_query.answer()
                print(f"[CALLBACK HANDLER] ✓ Answered successfully", flush=True)
            except Exception as e:
                print(f"[CALLBACK HANDLER ERROR] Failed to answer: {type(e).__name__}: {e}", flush=True)
                import traceback
                traceback.print_exc()
            
            await bot_event_router(update, from_polling=True)
            
            total_time = time.time() - callback_received_time
            print(f"[CALLBACK HANDLER] ✓ Callback query processed successfully, total_time={total_time:.3f}s", flush=True)
        except Exception as e:
            print(f"[CALLBACK HANDLER ERROR] Exception: {type(e).__name__}: {e}", flush=True)
            import traceback
            traceback.print_exc()
            try:
                if update.callback_query:
                    await update.callback_query.answer("Произошла ошибка", show_alert=True)
            except:
                pass

    # Добавляем обработчик ошибок
    async def error_handler(update: Update | None, context) -> None:
        """Обработчик ошибок"""
        print(f"[ERROR HANDLER] Exception while handling an update: {context.error}", flush=True)
        import traceback
        traceback.print_exc()
    
    # Добавляем общий обработчик для логирования всех updates
    async def debug_handler(update: Update, context):
        """Логирует все входящие updates для отладки"""
        print(f"[DEBUG] ===== DEBUG HANDLER CALLED ===== update_id={update.update_id}", flush=True)
        print(f"[DEBUG] Update has message: {update.message is not None}", flush=True)
        print(f"[DEBUG] Update has callback_query: {update.callback_query is not None}", flush=True)
        if update.callback_query:
            print(f"[DEBUG] *** CALLBACK QUERY IN DEBUG HANDLER *** data: {update.callback_query.data[:100] if update.callback_query.data else None}", flush=True)
        if update.message:
            print(f"[DEBUG] Message text: {update.message.text[:50] if update.message.text else None}", flush=True)
    
    application.add_error_handler(error_handler)
    print("[INIT] Error handler registered", flush=True)

    # КРИТИЧНО: CallbackQueryHandler должен быть ПЕРЕД MessageHandler
    # Регистрируем в group=-1 чтобы он был первым
    print("[INIT] Registering CallbackQueryHandler...", flush=True)
    # ВАЖНО: Используем filters.ALL для CallbackQueryHandler, чтобы он ловил ВСЕ callback queries
    application.add_handler(CallbackQueryHandler(callback_query_handler, block=False), group=-1)
    print("[INIT] CallbackQueryHandler registered in group=-1 (block=False)", flush=True)
    
    # Регистрируем debug handler в самом низком приоритете для логирования
    print("[INIT] Registering debug handler...", flush=True)
    application.add_handler(MessageHandler(filters.ALL, debug_handler), group=2)
    application.add_handler(CallbackQueryHandler(debug_handler), group=2)
    print("[INIT] Debug handler registered", flush=True)
    
    # Обрабатываем все текстовые сообщения (включая команды)
    print("[INIT] Registering MessageHandler for TEXT and COMMAND...", flush=True)
    application.add_handler(MessageHandler(filters.TEXT | filters.COMMAND, message_handler))
    
    # Обрабатываем все остальные сообщения (фото, стикеры и т.д.) для групп
    # ВАЖНО: НЕ включаем callback_query в фильтр - они обрабатываются отдельным обработчиком
    print("[INIT] Registering MessageHandler for other messages...", flush=True)
    application.add_handler(MessageHandler(
        filters.ALL & ~filters.TEXT & ~filters.COMMAND & ~filters.StatusUpdate.ALL,
        message_handler
    ), group=1)

    # Запуск polling
    print("[INIT] Initializing application...", flush=True)
    await application.initialize()
    print("[INIT] Starting application...", flush=True)
    await application.start()
    # Выводим информацию о всех зарегистрированных handlers
    print(f"[INIT] Registered handlers:", flush=True)
    for group_id in sorted(application.handlers.keys()):
        handlers_count = len(application.handlers[group_id])
        print(f"[INIT] Group {group_id}: {handlers_count} handlers", flush=True)
        for i, handler in enumerate(application.handlers[group_id]):
            print(f"[INIT]   Handler {i}: {type(handler).__name__}", flush=True)
    
    # Получаем информацию о боте
    print("[INIT] Getting bot info...", flush=True)
    try:
        bot_info = await application.bot.get_me()
        print(f"[INIT] Bot username: {bot_info.username}, id: {bot_info.id}", flush=True)
    except Exception as e:
        print(f"[INIT] Failed to get bot info: {e}", flush=True)
        import traceback
        traceback.print_exc()
    
    print("[INIT] Starting polling...", flush=True)
    # Запускаем workers в фоне перед polling
    print("[INIT] Starting background workers...", flush=True)
    worker_task = asyncio.create_task(BackgroundWorkers.run_workers())
    print("[INIT] ✓ Background workers started", flush=True)
    
    # Используем start_polling() и затем ждем в простом цикле
    await application.updater.start_polling(
        drop_pending_updates=True,
        allowed_updates=["message", "callback_query", "edited_message", "channel_post", "edited_channel_post"]
    )
    print("[INIT] ✓ Polling started successfully", flush=True)
    print("[INIT] Bot is running and waiting for messages...", flush=True)
    
    # Простой цикл ожидания - не блокируем event loop
    print("[INIT] Entering main loop...", flush=True)
    loop_count = 0
    try:
        while True:
            # Проверяем, что polling все еще работает
            if not application.updater.running:
                print(f"[INIT] WARNING: Polling stopped! (loop_count={loop_count})", flush=True)
                break
            await asyncio.sleep(1)
            loop_count += 1
            if loop_count % 60 == 0:  # Каждую минуту
                print(f"[INIT] Bot is still running... (loop_count={loop_count})", flush=True)
    except KeyboardInterrupt:
        print("Stopping bot (KeyboardInterrupt)...", flush=True)
    except Exception as e:
        print(f"[INIT] Exception in main loop: {e}", flush=True)
        import traceback
        traceback.print_exc()
    finally:
        print("[INIT] Shutting down...", flush=True)
        try:
            if application.updater.running:
                await application.updater.stop()
        except:
            pass
        try:
            await application.stop()
        except:
            pass
        try:
            await application.shutdown()
        except:
            pass


if __name__ == "__main__":
    asyncio.run(telegram_polling())

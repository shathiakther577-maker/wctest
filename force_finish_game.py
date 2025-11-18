#!/usr/bin/env python3
"""Скрипт для принудительного завершения зависших игр"""

import asyncio
import sys
from databases.postgresql import get_postgresql_connection
from games.base import BaseGameModel
from schemas.games import Games

async def force_finish_game(game_id: int = None, chat_id: int = None):
    """Принудительно завершает игру"""
    
    psql_connect, psql_cursor = get_postgresql_connection()
    
    try:
        if game_id:
            # Завершаем конкретную игру по game_id
            psql_cursor.execute("""
                SELECT game_id, chat_id, game_mode, is_active, income, end_datetime,
                       EXTRACT(EPOCH FROM (NOW() - end_datetime)) as seconds_past
                FROM games
                WHERE game_id = %(game_id)s
            """, {"game_id": game_id})
        elif chat_id:
            # Завершаем активную игру в чате
            psql_cursor.execute("""
                SELECT game_id, chat_id, game_mode, is_active, income, end_datetime,
                       EXTRACT(EPOCH FROM (NOW() - end_datetime)) as seconds_past
                FROM games
                WHERE chat_id = %(chat_id)s AND is_active = TRUE
                ORDER BY game_id DESC
                LIMIT 1
            """, {"chat_id": chat_id})
        else:
            # Находим все зависшие игры
            psql_cursor.execute("""
                SELECT game_id, chat_id, game_mode, is_active, income, end_datetime,
                       EXTRACT(EPOCH FROM (NOW() - end_datetime)) as seconds_past
                FROM games
                WHERE (
                    (is_active = TRUE AND end_datetime IS NOT NULL AND end_datetime < NOW())
                    OR
                    (is_active = FALSE AND (income IS NULL OR income = 0 OR income = -1) AND end_datetime IS NOT NULL AND end_datetime < NOW())
                )
                ORDER BY end_datetime ASC
                LIMIT 10
            """)
        
        games = psql_cursor.fetchall()
        
        if not games:
            print("Нет игр для завершения", flush=True)
            return
        
        print(f"Найдено {len(games)} игр для завершения", flush=True)
        
        for game in games:
            game_id = game["game_id"]
            game_mode_str = game["game_mode"]
            is_active = game["is_active"]
            income = game["income"]
            seconds_past = game["seconds_past"] or 0
            
            print(f"\n[FORCE] Игра {game_id}:", flush=True)
            print(f"  - chat_id: {game['chat_id']}", flush=True)
            print(f"  - game_mode: {game_mode_str}", flush=True)
            print(f"  - is_active: {is_active}", flush=True)
            print(f"  - income: {income}", flush=True)
            print(f"  - секунд прошло: {seconds_past:.1f}", flush=True)
            
            try:
                game_mode = Games(game_mode_str)
            except (KeyError, ValueError) as e:
                print(f"[FORCE ERROR] Невалидный режим игры: {e}", flush=True)
                # Помечаем как неактивную
                psql_cursor.execute("""
                    UPDATE games SET is_active = FALSE WHERE game_id = %(game_id)s
                """, {"game_id": game_id})
                psql_connect.commit()
                continue
            
            if game_mode not in BaseGameModel.GAMES_MODEL:
                print(f"[FORCE ERROR] Игра {game_mode_str} не найдена в GAMES_MODEL", flush=True)
                psql_cursor.execute("""
                    UPDATE games SET is_active = FALSE WHERE game_id = %(game_id)s
                """, {"game_id": game_id})
                psql_connect.commit()
                continue
            
            game_model = BaseGameModel.GAMES_MODEL[game_mode]
            
            # Проверяем что игра не обрабатывается
            with BaseGameModel._processing_games_lock:
                if game_id in BaseGameModel._processing_games:
                    print(f"[FORCE] Игра {game_id} уже обрабатывается, пропускаем", flush=True)
                    continue
                BaseGameModel._processing_games.add(game_id)
            
            try:
                print(f"[FORCE] Завершаем игру {game_id}...", flush=True)
                # Завершаем с time_left=0 (немедленно)
                await game_model.submit_results(game_id, 0)
                print(f"[FORCE] Игра {game_id} успешно завершена", flush=True)
            except Exception as e:
                print(f"[FORCE ERROR] Ошибка при завершении игры {game_id}: {e}", flush=True)
                import traceback
                traceback.print_exc()
                
                # Помечаем как неактивную при ошибке
                try:
                    psql_cursor.execute("""
                        UPDATE games SET is_active = FALSE WHERE game_id = %(game_id)s
                    """, {"game_id": game_id})
                    psql_connect.commit()
                except:
                    pass
            finally:
                # Удаляем из списка обрабатываемых
                with BaseGameModel._processing_games_lock:
                    BaseGameModel._processing_games.discard(game_id)
        
        psql_connect.commit()
        
    finally:
        psql_cursor.close()
        psql_connect.close()

if __name__ == "__main__":
    # Импортируем все игры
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
    
    game_id = None
    chat_id = None
    
    if len(sys.argv) > 1:
        if sys.argv[1].startswith("-"):
            chat_id = int(sys.argv[1][1:])
        else:
            game_id = int(sys.argv[1])
    
    if len(sys.argv) > 2:
        chat_id = int(sys.argv[2])
    
    asyncio.run(force_finish_game(game_id, chat_id))


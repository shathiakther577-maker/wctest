#!/usr/bin/env python3
"""Скрипт для удаления забаганной игры"""

import sys
from databases.postgresql import get_postgresql_connection

def delete_game(game_id: int = None, chat_id: int = None):
    """Удаляет игру и связанные ставки"""
    
    psql_connect, psql_cursor = get_postgresql_connection()
    
    try:
        if game_id:
            # Удаляем конкретную игру
            print(f"Удаляем игру {game_id}...", flush=True)
            
            # Сначала удаляем ставки
            psql_cursor.execute("""
                DELETE FROM rates WHERE game_id = %(game_id)s
            """, {"game_id": game_id})
            rates_deleted = psql_cursor.rowcount
            print(f"  Удалено ставок: {rates_deleted}", flush=True)
            
            # Затем удаляем игру
            psql_cursor.execute("""
                DELETE FROM games WHERE game_id = %(game_id)s
            """, {"game_id": game_id})
            games_deleted = psql_cursor.rowcount
            print(f"  Удалено игр: {games_deleted}", flush=True)
            
            psql_connect.commit()
            print(f"Игра {game_id} успешно удалена", flush=True)
            
        elif chat_id:
            # Удаляем активную игру в чате
            # Поддерживаем как положительные, так и отрицательные chat_id
            print(f"Ищем активную игру в чате {chat_id}...", flush=True)
            
            # Пробуем сначала с переданным chat_id, потом с отрицательным
            psql_cursor.execute("""
                SELECT game_id FROM games
                WHERE (chat_id = %(chat_id)s OR chat_id = %(chat_id_neg)s) AND is_active = TRUE
                ORDER BY game_id DESC
                LIMIT 1
            """, {"chat_id": chat_id, "chat_id_neg": -abs(chat_id)})
            game = psql_cursor.fetchone()
            
            if game:
                game_id = game["game_id"]
                print(f"Найдена активная игра {game_id}, удаляем...", flush=True)
                
                # Удаляем ставки
                psql_cursor.execute("""
                    DELETE FROM rates WHERE game_id = %(game_id)s
                """, {"game_id": game_id})
                rates_deleted = psql_cursor.rowcount
                print(f"  Удалено ставок: {rates_deleted}", flush=True)
                
                # Удаляем игру
                psql_cursor.execute("""
                    DELETE FROM games WHERE game_id = %(game_id)s
                """, {"game_id": game_id})
                games_deleted = psql_cursor.rowcount
                print(f"  Удалено игр: {games_deleted}", flush=True)
                
                psql_connect.commit()
                print(f"Игра {game_id} успешно удалена", flush=True)
            else:
                print(f"Активная игра в чате {chat_id} не найдена", flush=True)
        else:
            print("Укажите game_id или chat_id", flush=True)
            return
        
    except Exception as e:
        print(f"Ошибка при удалении игры: {e}", flush=True)
        import traceback
        traceback.print_exc()
        psql_connect.rollback()
    finally:
        psql_cursor.close()
        psql_connect.close()

if __name__ == "__main__":
    game_id = None
    chat_id = None
    
    if len(sys.argv) > 1:
        arg = sys.argv[1]
        # Проверяем, это число или отрицательное число
        if arg.startswith("-") and arg[1:].isdigit():
            # Отрицательный chat_id
            chat_id = int(arg)
        elif arg.isdigit() or (arg.startswith("-") and arg[1:].isdigit()):
            # Положительное или отрицательное число - может быть game_id или chat_id
            num = int(arg)
            if abs(num) < 1000000:
                # Маленькое число - скорее всего game_id
                game_id = num
            else:
                # Большое число - скорее всего chat_id
                chat_id = num
        else:
            print(f"Неверный аргумент: {arg}", flush=True)
            sys.exit(1)
    
    if len(sys.argv) > 2:
        chat_id = int(sys.argv[2])
    
    delete_game(game_id, chat_id)


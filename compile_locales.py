#!/usr/bin/env python3
# # ЛОКАЛИЗАЦИЯ: скрипт для компиляции .po файлов в .mo формат (для gettext)
"""
Этот скрипт компилирует все .po файлы переводов в бинарный формат .mo,
который используется gettext для быстрого доступа к переводам.

Использование:
    python compile_locales.py

Требование:
    pip install polib
"""

import os
import sys
from pathlib import Path


def main():
    """Компилирует все .po файлы в .mo"""
    
    # # ЛОКАЛИЗАЦИЯ: проверяем наличие polib
    try:
        import polib
    except ImportError:
        print('❌ Ошибка: пакет polib не установлен')
        print('Установи его командой: pip install polib')
        sys.exit(1)
    
    # # ЛОКАЛИЗАЦИЯ: директория с локалями
    locales_dir = Path('bot/locales')
    
    # # ЛОКАЛИЗАЦИЯ: проверяем, что директория существует
    if not locales_dir.exists():
        print(f'❌ Ошибка: директория {locales_dir} не найдена')
        print('Убедись, что запускаешь скрипт из корня проекта')
        sys.exit(1)
    
    compiled_count = 0
    errors = []
    
    # # ЛОКАЛИЗАЦИЯ: перебираем все языковые директории
    for lang_dir in locales_dir.iterdir():
        if not lang_dir.is_dir() or lang_dir.name == '__pycache__':
            continue
        
        # # ЛОКАЛИЗАЦИЯ: путь к .po файлу
        po_file = lang_dir / 'LC_MESSAGES' / 'bot.po'
        # # ЛОКАЛИЗАЦИЯ: путь к .mo файлу (результат компиляции)
        mo_file = lang_dir / 'LC_MESSAGES' / 'bot.mo'
        
        # # ЛОКАЛИЗАЦИЯ: если .po файл существует, компилируем его
        if po_file.exists():
            try:
                # # ЛОКАЛИЗАЦИЯ: загружаем .po файл
                po = polib.pofile(str(po_file))
                # # ЛОКАЛИЗАЦИЯ: сохраняем как .mo файл
                po.save_as_mofile(str(mo_file))
                print(f'✓ Скомпилирован: {po_file} → {mo_file}')
                compiled_count += 1
            except Exception as e:
                error_msg = f'✗ Ошибка при компиляции {po_file}: {e}'
                print(error_msg)
                errors.append(error_msg)
    
    # # ЛОКАЛИЗАЦИЯ: вывод результата
    print()
    if compiled_count > 0:
        print(f'✅ Успешно скомпилировано: {compiled_count} язык(ов)')
        if errors:
            print(f'⚠️  С ошибками: {len(errors)}')
            for error in errors:
                print(f'  {error}')
        return 0
    else:
        print('❌ Ошибка: не найдено ни одного .po файла')
        print(f'Проверь структуру папок в {locales_dir}')
        return 1


if __name__ == '__main__':
    sys.exit(main())

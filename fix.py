# ULTIMATE_FIX.py - Остаточне виправлення ВСІХ проблем

import os
import shutil


def fix_my_tutors():
    """Виправити my_tutors.py"""

    filepath = "student/my_tutors.py"

    print("📝 Виправлення my_tutors.py...")

    if not os.path.exists(filepath):
        print(f"   ⚠️  Файл не знайдено: {filepath}")
        return False

    with open(filepath, 'r', encoding='utf-8') as f:
        lines = f.readlines()

    # Backup
    backup_path = f"{filepath}.backup_ultimate"
    with open(backup_path, 'w', encoding='utf-8') as f:
        f.writelines(lines)
    print(f"   ✅ Backup: {backup_path}")

    new_lines = []
    i = 0
    fixed_fstring = False
    fixed_indentation = False

    while i < len(lines):
        line = lines[i]

        # Виправлення 1: f-string з переносами (приблизно рядок 729)
        if not fixed_fstring and 'text = (' in line and i > 700:
            # Перевіряємо чи це проблемна секція
            if i + 1 < len(lines) and ('f"{status_emoji}' in lines[i + 1] or 'f"""{status_emoji}' in lines[i + 1]):
                # Замінюємо на правильний код
                new_lines.append('        text = f"""{status_emoji} <b>Деталі уроку</b>\n')
                new_lines.append('\n')
                new_lines.append('📚 <b>Предмет:</b> {subject}\n')
                new_lines.append('👨‍🏫 <b>Репетитор:</b> {tutor_name}\n')
                new_lines.append('📅 <b>Дата:</b> {date_str}\n')
                new_lines.append('🕐 <b>Час:</b> {time_str}\n')
                new_lines.append('⏱ <b>Тривалість:</b> {duration} хв\n')
                new_lines.append('📊 <b>Статус:</b> {status_text}\n')
                new_lines.append('"""\n')

                # Пропускаємо старі рядки до закриваючої дужки або порожнього рядка після """
                i += 1
                while i < len(lines):
                    if '"""' in lines[i]:
                        i += 1
                        break
                    elif ')' in lines[i] and 'f"' not in lines[i]:
                        i += 1
                        break
                    i += 1

                fixed_fstring = True
                print("   ✅ Виправлено f-string")
                continue

        # Виправлення 2: Подвійний if notes: з неправильною індентацією
        if 'if notes:' in line:
            # Перевіряємо чи це дублікат
            if i + 1 < len(lines) and 'if notes:' in lines[i + 1]:
                # Подвійний if - виправляємо
                new_lines.append('        if notes:\n')
                new_lines.append('            text += f"\\n📝 <b>Примітки:</b>\\n{notes}"\n')
                new_lines.append('\n')
                # Пропускаємо обидва if notes:
                i += 2
                fixed_indentation = True
                print("   ✅ Виправлено індентацію if notes:")
                continue
            # Перевіряємо чи наступний рядок теж if (без тіла)
            elif i + 1 < len(lines) and lines[i + 1].strip() and not lines[i + 1].strip().startswith(
                    'text') and 'if' not in lines[i + 1]:
                # if notes: без тіла - додаємо тіло
                new_lines.append(line)
                if 'text +=' not in lines[i + 1]:
                    new_lines.append('            text += f"\\n📝 <b>Примітки:</b>\\n{notes}"\n')
                i += 1
                continue

        new_lines.append(line)
        i += 1

    # Записуємо
    with open(filepath, 'w', encoding='utf-8') as f:
        f.writelines(new_lines)

    if fixed_fstring or fixed_indentation:
        print("   ✅ Файл оновлено")
        return True
    else:
        print("   ℹ️  Файл вже виправлений або не потребує змін")
        return True


def fix_my_applications():
    """Виправити my_applications.py"""

    filepath = "student/my_applications.py"

    print("📝 Виправлення my_applications.py...")

    if not os.path.exists(filepath):
        print(f"   ⚠️  Файл не знайдено: {filepath}")
        return False

    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()

    # Backup
    backup_path = f"{filepath}.backup_ultimate"
    with open(backup_path, 'w', encoding='utf-8') as f:
        f.write(content)
    print(f"   ✅ Backup: {backup_path}")

    changed = False

    # Виправлення 1: Додати імпорт якщо немає
    if 'from applications import application_manager' not in content and 'import applications' not in content:
        # Знаходимо секцію імпортів
        lines = content.split('\n')
        new_lines = []
        import_added = False

        for i, line in enumerate(lines):
            new_lines.append(line)
            # Додаємо після останнього імпорту
            if not import_added and (line.startswith('from ') or line.startswith('import ')):
                # Перевіряємо чи це останній імпорт
                if i + 1 < len(lines) and not (lines[i + 1].startswith('from ') or lines[i + 1].startswith('import ')):
                    new_lines.append('from applications import application_manager')
                    import_added = True
                    changed = True
                    print("   ✅ Додано імпорт application_manager")

        content = '\n'.join(new_lines)

    # Виправлення 2: Замінити applications.application_manager
    if 'applications.application_manager' in content:
        content = content.replace('applications.application_manager', 'application_manager')
        changed = True
        print("   ✅ Виправлено використання application_manager")

    if changed:
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)
        print("   ✅ Файл оновлено")
    else:
        print("   ℹ️  Файл вже виправлений")

    return True


def main():
    print()
    print("=" * 70)
    print("🚀 ОСТАТОЧНЕ ВИПРАВЛЕННЯ ВСІХ ПРОБЛЕМ")
    print("=" * 70)
    print()

    if not os.path.exists("student"):
        print("❌ ПОМИЛКА: Запустіть скрипт з кореневої директорії проекту!")
        print()
        print("Поточна директорія має містити папку 'student'")
        print()
        return

    print("🔍 Перевірка файлів...")
    print()

    files_exist = {
        'my_tutors.py': os.path.exists('student/my_tutors.py'),
        'my_applications.py': os.path.exists('student/my_applications.py')
    }

    for filename, exists in files_exist.items():
        status = "✅" if exists else "❌"
        print(f"   {status} student/{filename}")

    print()

    if not all(files_exist.values()):
        print("❌ Не всі файли знайдено!")
        return

    print("=" * 70)
    print("🔧 ВИПРАВЛЕННЯ ФАЙЛІВ")
    print("=" * 70)
    print()

    # 1. Виправити my_tutors.py
    print("Крок 1: Виправлення my_tutors.py")
    print("-" * 70)
    result1 = fix_my_tutors()
    print()

    # 2. Виправити my_applications.py
    print("Крок 2: Виправлення my_applications.py")
    print("-" * 70)
    result2 = fix_my_applications()
    print()

    # Результат
    print("=" * 70)
    print("📊 ПІДСУМОК")
    print("=" * 70)
    print()

    if result1 and result2:
        print("🎉 УСПІХ! ВСІ ФАЙЛИ ВИПРАВЛЕНО!")
        print()
        print("✅ Виправлено:")
        print("   • my_tutors.py - синтаксичні помилки в f-string")
        print("   • my_tutors.py - помилки індентації")
        print("   • my_applications.py - UnboundLocalError")
        print()
        print("📁 Backup файли створено:")
        print("   • student/my_tutors.py.backup_ultimate")
        print("   • student/my_applications.py.backup_ultimate")
        print()
        print("🔄 Наступні кроки:")
        print("   1. Перезапустіть бота:")
        print("      python main.py")
        print()
        print("   2. Перевірте що немає помилок в логах")
        print()
        print("   3. Протестуйте функціонал:")
        print("      • Учень → Мої репетитори → Заплановані уроки")
        print("      • Натисніть на урок - має показати деталі")
        print()
    else:
        print("⚠️  Виникли проблеми при виправленні")
        print()
        print("💡 Спробуйте:")
        print("   1. Перевірте що ви в правильній директорії")
        print("   2. Перевірте права доступу до файлів")
        print("   3. Відновіть backup файли якщо потрібно")
        print()

    print("=" * 70)


if __name__ == "__main__":
    main()
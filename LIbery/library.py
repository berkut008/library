import sqlite3
import os
from datetime import datetime, timedelta

DB_NAME = 'library.db'

def get_db_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS books (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        author TEXT NOT NULL,
        year INTEGER,
        isbn TEXT UNIQUE,
        genre TEXT,
        total_copies INTEGER DEFAULT 1,
        available_copies INTEGER DEFAULT 1
    )
    ''')
    
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS readers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        full_name TEXT NOT NULL,
        ticket_number TEXT UNIQUE NOT NULL,
        phone TEXT,
        reg_date TEXT DEFAULT (date('now'))
    )
    ''')
    
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS loans (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        book_id INTEGER NOT NULL,
        reader_id INTEGER NOT NULL,
        loan_date TEXT NOT NULL,
        due_date TEXT NOT NULL,
        return_date TEXT,
        FOREIGN KEY(book_id) REFERENCES books(id),
        FOREIGN KEY(reader_id) REFERENCES readers(id)
    )
    ''')
    
    conn.commit()
    conn.close()

def add_book():
    title = input("Название: ").strip()
    author = input("Автор: ").strip()
    year = input("Год: ").strip()
    isbn = input("ISBN: ").strip()
    genre = input("Жанр: ").strip()
    total = input("Всего экземпляров: ").strip()
    
    conn = get_db_connection()
    try:
        conn.execute(
            "INSERT INTO books (title, author, year, isbn, genre, total_copies, available_copies) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (title, author, year, isbn, genre, total, total)
        )
        conn.commit()
        print(f"✅ Книга добавлена. Доступно: {total}")
    except sqlite3.IntegrityError:
        print("❌ Книга с таким ISBN уже существует.")
    finally:
        conn.close()

def list_books():
    conn = get_db_connection()
    rows = conn.execute("SELECT * FROM books").fetchall()
    conn.close()
    if not rows:
        print("Каталог книг пуст.")
        return
    print("\n--- Книги ---")
    for b in rows:
        print(f"{b['id']}. {b['title']} ({b['author']}), {b['year']} г. | ISBN: {b['isbn']} | Доступно: {b['available_copies']}/{b['total_copies']}")

def search_books():
    keyword = input("Введите слово для поиска (название/автор): ").strip()
    conn = get_db_connection()
    rows = conn.execute(
        "SELECT * FROM books WHERE title LIKE ? OR author LIKE ?",
        (f'%{keyword}%', f'%{keyword}%')
    ).fetchall()
    conn.close()
    if not rows:
        print("Ничего не найдено.")
        return
    print("\n--- Результаты поиска ---")
    for b in rows:
        print(f"{b['id']}. {b['title']} — {b['author']} (доступно: {b['available_copies']})")

def add_reader():
    name = input("ФИО: ").strip()
    ticket = input("Номер читательского билета: ").strip()
    phone = input("Телефон: ").strip()
    conn = get_db_connection()
    try:
        conn.execute("INSERT INTO readers (full_name, ticket_number, phone) VALUES (?, ?, ?)",
                     (name, ticket, phone))
        conn.commit()
        print("✅ Читатель добавлен.")
    except sqlite3.IntegrityError:
        print("❌ Читатель с таким номером билета уже существует.")
    finally:
        conn.close()

def list_readers():
    conn = get_db_connection()
    rows = conn.execute("SELECT * FROM readers").fetchall()
    conn.close()
    if not rows:
        print("Список читателей пуст.")
        return
    print("\n--- Читатели ---")
    for r in rows:
        print(f"{r['id']}. {r['full_name']} | Билет: {r['ticket_number']} | Тел: {r['phone']}")

def issue_book():
    list_readers()
    reader_id = input("ID читателя: ").strip()
    list_books()
    book_id = input("ID книги: ").strip()
    days = input("Срок выдачи (дней, по умолч. 14): ").strip() or "14"
    loan_date = datetime.now().strftime("%Y-%m-%d")
    due_date = (datetime.now() + timedelta(days=int(days))).strftime("%Y-%m-%d")
    
    conn = get_db_connection()
    # проверка доступности
    book = conn.execute("SELECT available_copies FROM books WHERE id = ?", (book_id,)).fetchone()
    if not book or book['available_copies'] <= 0:
        print("❌ Нет свободных экземпляров.")
        conn.close()
        return
    try:
        conn.execute("UPDATE books SET available_copies = available_copies - 1 WHERE id = ?", (book_id,))
        conn.execute(
            "INSERT INTO loans (book_id, reader_id, loan_date, due_date) VALUES (?, ?, ?, ?)",
            (book_id, reader_id, loan_date, due_date)
        )
        conn.commit()
        print(f"✅ Книга выдана. Вернуть до {due_date}")
    except Exception as e:
        print(f"❌ Ошибка: {e}")
    finally:
        conn.close()

def return_book():
    ticket = input("Введите номер читательского билета: ").strip()
    conn = get_db_connection()
    reader = conn.execute("SELECT id FROM readers WHERE ticket_number = ?", (ticket,)).fetchone()
    if not reader:
        print("❌ Читатель не найден.")
        conn.close()
        return
    active_loans = conn.execute(
        "SELECT l.id, b.title FROM loans l JOIN books b ON l.book_id = b.id WHERE l.reader_id = ? AND l.return_date IS NULL",
        (reader['id'],)
    ).fetchall()
    if not active_loans:
        print("У этого читателя нет выданных книг.")
        conn.close()
        return
    print("\n--- Выданные книги ---")
    for loan in active_loans:
        print(f"{loan['id']}. {loan['title']}")
    loan_id = input("ID записи выдачи для возврата: ").strip()
    try:
        # получить book_id
        loan = conn.execute("SELECT book_id FROM loans WHERE id = ?", (loan_id,)).fetchone()
        if loan:
            conn.execute("UPDATE books SET available_copies = available_copies + 1 WHERE id = ?", (loan['book_id'],))
            conn.execute("UPDATE loans SET return_date = ? WHERE id = ?", (datetime.now().strftime("%Y-%m-%d"), loan_id))
            conn.commit()
            print("✅ Книга возвращена.")
        else:
            print("❌ Запись не найдена.")
    except Exception as e:
        print(f"Ошибка: {e}")
    finally:
        conn.close()

def list_debtors():
    conn = get_db_connection()
    today = datetime.now().strftime("%Y-%m-%d")
    rows = conn.execute('''
        SELECT r.full_name, r.ticket_number, b.title, l.due_date
        FROM loans l
        JOIN readers r ON l.reader_id = r.id
        JOIN books b ON l.book_id = b.id
        WHERE l.return_date IS NULL AND date(l.due_date) < date(?)
        ORDER BY l.due_date
    ''', (today,)).fetchall()
    conn.close()
    if not rows:
        print("Должников нет.")
        return
    print("\n--- Список должников ---")
    for row in rows:
        print(f"{row['full_name']} (билет {row['ticket_number']}) — книга: {row['title']}, срок: {row['due_date']}")

def main_menu():
    while True:
        print("\n" + "="*50)
        print("БИБЛИОТЕКА - ГЛАВНОЕ МЕНЮ")
        print("="*50)
        print("1. Книги")
        print("2. Читатели")
        print("3. Выдача/возврат")
        print("4. Поиск книг")
        print("5. Список должников")
        print("0. Выход")
        choice = input("Выберите: ").strip()
        if choice == '1':
            books_menu()
        elif choice == '2':
            readers_menu()
        elif choice == '3':
            circulation_menu()
        elif choice == '4':
            search_books()
        elif choice == '5':
            list_debtors()
        elif choice == '0':
            print("Выход из программы.")
            break
        else:
            print("Неверный ввод.")

def books_menu():
    while True:
        print("\n--- Управление книгами ---")
        print("1. Добавить книгу")
        print("2. Показать все книги")
        print("3. Назад")
        sub = input("Выберите: ")
        if sub == '1':
            add_book()
        elif sub == '2':
            list_books()
        elif sub == '3':
            break
        else:
            print("Неверный ввод.")

def readers_menu():
    while True:
        print("\n--- Управление читателями ---")
        print("1. Добавить читателя")
        print("2. Показать всех читателей")
        print("3. Назад")
        sub = input("Выберите: ")
        if sub == '1':
            add_reader()
        elif sub == '2':
            list_readers()
        elif sub == '3':
            break
        else:
            print("Неверный ввод.")

def circulation_menu():
    while True:
        print("\n--- Выдача и возврат ---")
        print("1. Выдать книгу")
        print("2. Вернуть книгу")
        print("3. Назад")
        sub = input("Выберите: ")
        if sub == '1':
            issue_book()
        elif sub == '2':
            return_book()
        elif sub == '3':
            break
        else:
            print("Неверный ввод.")

if __name__ == '__main__':
    if not os.path.exists(DB_NAME):
        init_db()
        print("База данных создана.")
    main_menu()
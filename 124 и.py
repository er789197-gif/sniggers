import sqlite3
import telebot
from telebot import types
TOKEN = "8760470391:AAG12ZJBa6u49yc2rb39u8NwLj0Gm36yXY8"
bot = telebot.TeleBot(TOKEN)
conn = sqlite3.connect("shop.db", check_same_thread=False)
cur = conn.cursor()
cur.executescript("""
CREATE TABLE IF NOT EXISTS products (id INTEGER PRIMARY KEY, name TEXT, price INTEGER);
CREATE TABLE IF NOT EXISTS cart (user_id INTEGER, product_id INTEGER, qty INTEGER, UNIQUE(user_id, product_id));
""")
if not cur.execute("SELECT 1 FROM products LIMIT 1").fetchone():
    cur.executemany(
        "INSERT INTO products (name, price) VALUES (?,?)",
        [("Футболка", 1500), ("Кружка", 500), ("Стикерпак", 200)],
    )
conn.commit()
def main_kb():
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True)
    kb.add("Корзина", "Магазин")
    kb.add("Помощь")
    return kb
def catalog_kb():
    kb = types.InlineKeyboardMarkup(row_width=1)
    for pid, name, price in cur.execute("SELECT id, name, price FROM products"):
        kb.add(types.InlineKeyboardButton(f"{name} за {price}р", callback_data=f"add_{pid}"))
    return kb
def cart_kb(uid):
    kb = types.InlineKeyboardMarkup(row_width=3)
    rows = cur.execute(
        "SELECT p.id, p.name, c.qty FROM cart c JOIN products p ON p.id=c.product_id WHERE c.user_id=?",
        (uid,),
    ).fetchall()
    for pid, name, qty in rows:
        kb.add(
            types.InlineKeyboardButton("−", callback_data=f"dec_{pid}"),
            types.InlineKeyboardButton(f"{name} ×{qty}", callback_data="noop"),
            types.InlineKeyboardButton("+", callback_data=f"inc_{pid}"),
            types.InlineKeyboardButton("выкинуть", callback_data=f"del_{pid}"),
        )
    if rows:
        kb.add(types.InlineKeyboardButton("оформить", callback_data="checkout"))
        kb.add(types.InlineKeyboardButton("стереть", callback_data="clear"))
    return kb
def cart_text(uid):
    rows = cur.execute(
        "SELECT p.name, p.price, c.qty FROM cart c JOIN products p ON p.id=c.product_id WHERE c.user_id=?",
        (uid,),
    ).fetchall()
    if not rows:
        return "В корзине пусто"
    total = sum(price * qty for _, price, qty in rows)
    lines = "\n".join(f"{name} ×{qty} = {price * qty}р" for name, price, qty in rows)
    return f"{lines}\n\nК оплате: {total}р."
@bot.message_handler(commands=["start"])
def start(message):
    bot.send_message(
        message.chat.id,
        f"Здорово, {message.from_user.first_name}. Я бот-магазин, "
        f"торгую воздухом, буквально.",
        reply_markup=main_kb(),
    )
@bot.message_handler(commands=["help"])
@bot.message_handler(func=lambda m: m.text == "Помощь")
def help_cmd(message):
    bot.send_message(
        message.chat.id,
        "Корзина — открыть корзину\n"
        "Магазин — открыть магазин, прикинь\n"
        "Плюс и минус меняют количество, выкинуть удаляет товар\n"
        "Оформить заказ — ну хз даже, очистить — очистить",
    )
@bot.message_handler(commands=["magazin"])
@bot.message_handler(func=lambda m: m.text == "Магазин")
def magazin(message):
    bot.send_message(
        message.chat.id,
        "каталог",
        reply_markup=catalog_kb(),
    )
@bot.message_handler(commands=["cart"])
@bot.message_handler(func=lambda m: m.text == "Корзина")
def open_cart(message):
    bot.send_message(
        message.chat.id,
        cart_text(message.from_user.id),
        reply_markup=cart_kb(message.from_user.id),
    )
@bot.callback_query_handler(func=lambda c: c.data == "noop")
def noop(call):
    bot.answer_callback_query(call.id)
@bot.callback_query_handler(func=lambda c: c.data.startswith("add_"))
def add_to_cart(call):
    pid = int(call.data.split("_")[1])
    uid = call.from_user.id
    cur.execute(
        """INSERT INTO cart (user_id, product_id, qty) VALUES (?,?,1)
           ON CONFLICT(user_id, product_id) DO UPDATE SET qty = qty + 1""",
        (uid, pid),
    )
    conn.commit()
    bot.answer_callback_query(call.id, "В корзине")
def refresh(call):
    try:
        bot.edit_message_text(
            cart_text(call.from_user.id),
            call.message.chat.id,
            call.message.message_id,
            reply_markup=cart_kb(call.from_user.id),
        )
    except Exception:
        pass
    bot.answer_callback_query(call.id)
@bot.callback_query_handler(func=lambda c: c.data.split("_")[0] in ("inc", "dec", "del"))
def modify_cart(call):
    action, pid = call.data.split("_")
    pid, uid = int(pid), call.from_user.id
    if action == "inc":
        cur.execute("UPDATE cart SET qty=qty+1 WHERE user_id=? AND product_id=?", (uid, pid))
    elif action == "dec":
        cur.execute("UPDATE cart SET qty=qty-1 WHERE user_id=? AND product_id=?", (uid, pid))
        cur.execute("DELETE FROM cart WHERE user_id=? AND product_id=? AND qty<=0", (uid, pid))
    else:
        cur.execute("DELETE FROM cart WHERE user_id=? AND product_id=?", (uid, pid))

    conn.commit()
    refresh(call)
@bot.callback_query_handler(func=lambda c: c.data == "clear")
def clear(call):
    cur.execute("DELETE FROM cart WHERE user_id=?", (call.from_user.id,))
    conn.commit()
    refresh(call)
@bot.callback_query_handler(func=lambda c: c.data == "checkout")
def checkout(call):
    cur.execute("DELETE FROM cart WHERE user_id=?", (call.from_user.id,))
    conn.commit()
    bot.edit_message_text(
        "Заказ оформлен",
        call.message.chat.id,
        call.message.message_id,
    )
    bot.answer_callback_query(call.id)
bot.infinity_polling()

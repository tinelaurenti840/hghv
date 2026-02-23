import telebot
import mysql.connector
from telebot import types
import re
import threading
import uuid
import time
from datetime import datetime

def safe_send(user_id, text, reply_markup=None, parse_mode=None):
    """নিরাপদভাবে মেসেজ পাঠান"""
    try:
        return bot.send_message(user_id, text, reply_markup=reply_markup, parse_mode=parse_mode)
    except Exception as e:
        print(f"❌ Safe Send Error: {e}")
        return None

def user_dashboard(chat_id):
    """ইউজার ড্যাশবোর্ড দেখান"""
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    markup.add('🛒 Buy Proxy', '💰 Balance')
    markup.add('💳 Deposit', '💸 Withdrawal')
    markup.add('👥 Referral', '🎧 Support')
    
    conn = get_db()
    if conn:
        cursor = conn.cursor()
        cursor.execute("SELECT 1 FROM admins WHERE user_id = %s", (chat_id,))
        if cursor.fetchone() or chat_id == OWNER_ID:
            markup.add('⚙️ Admin Panel')
        cursor.close()
        conn.close()
        
    bot.send_message(chat_id, "🏠 **Main Menu**", reply_markup=markup, parse_mode="Markdown")

def admin_dashboard(chat_id):
    """অ্যাডমিন প্যানেল দেখান"""
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    markup.add('➕ Add Proxy', '➖ Remove Proxy')
    markup.add('🔙 Back to User Panel')
    bot.send_message(chat_id, "⚙️ **Admin Panel**", reply_markup=markup, parse_mode="Markdown")

def is_admin(user_id):
    """ইউজার এডমিন কিনা চেক করুন"""
    if user_id == OWNER_ID:
        return True
    conn = get_db()
    if not conn:
        return False
    cursor = conn.cursor()
    cursor.execute("SELECT 1 FROM admins WHERE user_id = %s", (user_id,))
    res = cursor.fetchone()
    cursor.close()
    conn.close()
    return True if res else False

def is_subscribed(user_id):
    """চ্যানেলে সাবস্ক্রাইব করা আছে কিনা চেক করুন"""
    try:
        member = bot.get_chat_member(CHANNEL_ID, user_id)
        return member.status in ['member', 'administrator', 'creator']
    except:
        return True # Fallback if channel check fails

# --- [১] কনফিগারেশন ---
TOKEN = '8291153593:AAGVDMf0fLia-CY6n7VkwlB5b9srMim44m0'
CHANNEL_ID = '@Awm_Proxy_Store' 
OWNER_ID = 8589946469 

db_config = {
    'host': '127.0.0.1',
    'user': 'proxy_admin',
    'password': 'Proxy@999',
    'database': 'proxy_bot'
}

bot = telebot.TeleBot(TOKEN)

# --- [DATABASE FUNCTIONS] ---
def get_db():
    """ডাটাবেজ কানেকশন পান"""
    import os
    try:
        db_url = os.environ.get('DATABASE_URL')
        if db_url:
            import psycopg2
            conn = psycopg2.connect(db_url)
            return conn
        # Fallback to mysql if no DATABASE_URL (for local/legacy)
        conn = mysql.connector.connect(**db_config)
        return conn
    except Exception as e:
        print(f"❌ DB Connection Error: {e}")
        return None

def setup_database():
    """ডাটাবেজ এবং টেবিল সেটআপ করুন"""
    import os
    try:
        db_url = os.environ.get('DATABASE_URL')
        if db_url:
            import psycopg2
            conn = psycopg2.connect(db_url)
            cursor = conn.cursor()
            
            # Users টেবিল
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    user_id BIGINT PRIMARY KEY,
                    username VARCHAR(255),
                    balance DECIMAL(10,2) DEFAULT 0.00,
                    referred_by BIGINT,
                    cancel_flag INT DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Admins টেবিল
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS admins (
                    user_id BIGINT PRIMARY KEY
                )
            """)
            
            # Proxy List টেবিল
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS proxy_list (
                    id SERIAL PRIMARY KEY,
                    proxy_name VARCHAR(255) UNIQUE,
                    proxy_format TEXT
                )
            """)
            
            # Packages টেবিল
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS packages (
                    id SERIAL PRIMARY KEY,
                    provider_id INT,
                    pkg_name VARCHAR(255),
                    price DECIMAL(10,2)
                )
            """)
            
            # Proxies টেবিল
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS proxies (
                    id SERIAL PRIMARY KEY,
                    provider_id INT,
                    pkg_id INT,
                    proxy_data TEXT,
                    is_sold BOOLEAN DEFAULT FALSE
                )
            """)
            
            # Deposits টেবিল
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS deposits (
                    deposit_id VARCHAR(100) PRIMARY KEY,
                    user_id BIGINT NOT NULL,
                    amount DECIMAL(10,2),
                    method VARCHAR(50),
                    txid VARCHAR(100),
                    status VARCHAR(20) DEFAULT 'pending',
                    processed_by BIGINT DEFAULT NULL,
                    photo_file_id VARCHAR(500),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
                )
            """)
            
            conn.commit()
            cursor.close()
            conn.close()
            print("✅ PostgreSQL Database তৈরি হয়েছে")
            return

        # Fallback to MySQL
        conn = mysql.connector.connect(
            host=db_config['host'], 
            user=db_config['user'], 
            password=db_config['password']
        )
        cursor = conn.cursor()
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS {db_config['database']}")
        cursor.close()
        conn.close()
        # ... (Rest of MySQL setup)

    except Exception as e:
        print(f"❌ DB Setup Error: {e}")
        import traceback
        traceback.print_exc()

# সবার শুরুতে এটা চালান
setup_database()

# এই ফাংশনটি setup_database() এর পরে যোগ করুন

def taka_to_usd(taka_amount):
    """টাকা থেকে USD এ রূপান্তর করুন"""
    if not taka_amount:
        return 0.00
    exchange_rate = 1 / 125  # ✅ 1 USD = 125 TAKA
    result = round(float(taka_amount) / 125, 2)
    return result

def usd_to_taka(usd_amount):
    """USD থেকে টাকায় রূপান্তর করুন"""
    if not usd_amount:
        return 0.00
    exchange_rate = 125  # ১ USD = ১२৫ টাকা
    result = round(float(usd_amount) * 125, 2)
    return result

def generate_deposit_id():
    """ইউনিক ডিপোজিট ID তৈরি করুন"""
    return f"DEP_{int(time.time())}_{uuid.uuid4().hex[:8]}"
# --- [WITHDRAWAL SYSTEM] ---

# ✅ এখানে যোগ করুন (সাথে সাথে নিচে)
def check_cancel_flag(user_id):
    """চেক করুন user cancel করেছে কিনা"""
    try:
        conn = get_db()
        if not conn:
            return False

        cursor = conn.cursor()
        cursor.execute("SELECT cancel_flag FROM users WHERE user_id = %s", (user_id,))
        result = cursor.fetchone()
        cursor.close()
        conn.close()

        if result and result[0] == 1:
            return True
        return False
    except:
        return False

def reset_cancel_flag(user_id):
    """Cancel flag রিসেট করুন"""
    try:
        conn = get_db()
        if not conn:
            return

        cursor = conn.cursor()
        cursor.execute("UPDATE users SET cancel_flag = 0 WHERE user_id = %s", (user_id,))
        conn.commit()
        cursor.close()
        conn.close()
    except Exception as e:
        print(f"❌ Reset Flag Error: {e}")

def set_cancel_flag(user_id):
    """Cancel flag সেট করুন"""
    try:
        conn = get_db()
        if not conn:
            return

        cursor = conn.cursor()
        cursor.execute("UPDATE users SET cancel_flag = 1 WHERE user_id = %s", (user_id,))
        conn.commit()
        cursor.close()
        conn.close()
    except Exception as e:
        print(f"❌ Set Flag Error: {e}")

@bot.message_handler(func=lambda m: m.text == '💸 Withdrawal')
def withdrawal_init(message):
    """উইথড্রয়াল শুরু করুন"""
    try:
        user_id = message.from_user.id
        conn = get_db()
        if not conn:
            return bot.send_message(message.chat.id, "❌ ডাটাবেজ সংযোগ ব্যর্থ!")

        cursor = conn.cursor()
        cursor.execute("SELECT balance FROM users WHERE user_id = %s", (user_id,))
        res = cursor.fetchone()
        cursor.close()
        conn.close()

        balance = float(res[0]) if res else 0.00
        MIN_WITHDRAWAL = 30.00

        if balance < MIN_WITHDRAWAL:
            return bot.send_message(
                message.chat.id, 
                f"❌ You need at least TK {MIN_WITHDRAWAL:.2f} to withdraw.\n\n💵 Your Balance: TK {balance:.2f}"
            )

        # মেথড সিলেক্ট করুন
        markup = types.InlineKeyboardMarkup(row_width=2)
        markup.add(
            types.InlineKeyboardButton("💸 Bkash", callback_data="wd_bkash"),
            types.InlineKeyboardButton("💰 Nagad", callback_data="wd_nagad"),
            types.InlineKeyboardButton("🚀 Rocket", callback_data="wd_rocket"),
            types.InlineKeyboardButton("🟡 Binance", callback_data="wd_binance")
        )

        bot.send_message(
            message.chat.id,
            f"💸 **Withdrawal**\n\n💵 Your Balance: TK {balance:.2f}\n\n**মেথড বেছে নিন:**",
            reply_markup=markup,
            parse_mode="Markdown"
        )
    except Exception as e:
        print(f"❌ Withdrawal Init Error: {e}")
        bot.send_message(message.chat.id, f"❌ এরর: {str(e)}")

# --- [WITHDRAWAL CALLBACK] ---
def handle_withdrawal_method(call, chat_id, data):
    """উইথড্রয়াল মেথড হ্যান্ডেল করুন"""
    try:
        method = data.replace("wd_", "").capitalize()

        user_id = call.from_user.id
        conn = get_db()
        if not conn:
            return bot.answer_callback_query(call.id, "❌ DB Error!", show_alert=True)

        cursor = conn.cursor()
        cursor.execute("SELECT balance FROM users WHERE user_id = %s", (user_id,))
        res = cursor.fetchone()
        cursor.close()
        conn.close()

        balance = float(res[0]) if res else 0.00
        MIN_WITHDRAWAL = 30.00

        if balance < MIN_WITHDRAWAL:
            return bot.answer_callback_query(call.id, f"❌ You need at least TK {MIN_WITHDRAWAL:.2f}!", show_alert=True)

        msg = bot.send_message(chat_id, f"💰 **{method}**\n\n💵 Your Balance: TK {balance:.2f}\n\n💳 আপনার **{method}** নম্বর দিন:")
        bot.register_next_step_handler(msg, lambda m: process_withdrawal_number(m, method, balance))

    except Exception as e:
        print(f"❌ Withdrawal Method Error: {e}")
        bot.answer_callback_query(call.id, "❌ Error!", show_alert=True)

def process_withdrawal_number(message, method, balance):
    """উইথড্রয়াল নম্বর প্রসেস করুন"""
    try:
        user_id = message.from_user.id
        wd_number = message.text.strip()
        MIN_WITHDRAWAL = 30.00

        msg = bot.send_message(message.chat.id, f"💰 কত টাকা উইথড্রয় করতে চান? (মিনিমাম: TK {MIN_WITHDRAWAL:.2f})")
        bot.register_next_step_handler(msg, lambda m: process_withdrawal_amount(m, method, wd_number, balance))

    except Exception as e:
        print(f"❌ Withdrawal Number Error: {e}")

def process_withdrawal_amount(message, method, wd_number, balance):
    """উইথড্রয়াল পরিমাণ প্রসেস করুন"""
    try:
        user_id = message.from_user.id
        chat_id = message.chat.id
        MIN_WITHDRAWAL = 30.00

        try:
            amount = float(message.text)
        except:
            msg = bot.send_message(chat_id, "❌ শুধু সংখ্যা দিন!")
            bot.register_next_step_handler(msg, lambda m: process_withdrawal_amount(m, method, wd_number, balance))
            return

        if amount < MIN_WITHDRAWAL:
            return bot.send_message(chat_id, f"❌ You need at least TK {MIN_WITHDRAWAL:.2f} to withdraw.\n\nআপনি দিয়েছেন: TK {amount:.2f}")

        if amount > balance:
            return bot.send_message(chat_id, f"❌ Insufficient Balance!\n\nYour Balance: TK {balance:.2f}\nYou requested: TK {amount:.2f}")

        # কনফার্মেশন
        markup = types.InlineKeyboardMarkup(row_width=2)
        markup.add(
            types.InlineKeyboardButton("✅ Confirm", callback_data=f"wd_confirm_{user_id}_{method}_{amount}_{wd_number}"),
            types.InlineKeyboardButton("❌ Cancel", callback_data="wd_cancel")
        )

        confirm_text = (
            f"⚠️ **Confirm Withdrawal**\n\n"
            f"💳 **Method:** {method}\n"
            f"📞 **Number:** `{wd_number}`\n"
            f"💰 **Amount:** TK {amount:.2f}\n\n"
            f"নিশ্চিত?"
        )

        bot.send_message(chat_id, confirm_text, reply_markup=markup, parse_mode="Markdown")

    except Exception as e:
        print(f"❌ Withdrawal Amount Error: {e}")

def handle_withdrawal_confirm(call, chat_id, data):
    """উইথড্রয়াল কনফার্ম করুন"""
    try:
        parts = data.split('_', 4)
        if len(parts) >= 5:
            user_id = parts[2]
            method = parts[3]
            amount = parts[4].split('_')[0]  # Method এর পরের প্রথম অংশ
            wd_number = '_'.join(parts[4].split('_')[1:])  # বাকি অংশ নম্বর

            user_id = int(user_id)
            amount = float(amount)

            # ডাটাবেজ থেকে চেক করুন
            conn = get_db()
            if not conn:
                return bot.answer_callback_query(call.id, "❌ DB Error!", show_alert=True)

            cursor = conn.cursor()
            cursor.execute("SELECT balance FROM users WHERE user_id = %s", (user_id,))
            res = cursor.fetchone()

            if not res or float(res[0]) < amount:
                cursor.close()
                conn.close()
                return bot.answer_callback_query(call.id, "❌ Insufficient Balance!", show_alert=True)

            # উইথড্রয়াল রিকোয়েস্ট তৈরি করুন
            wd_id = generate_deposit_id().replace("DEP_", "WD_")

            cursor.execute("""
                INSERT INTO withdrawals (withdrawal_id, user_id, amount, method, wd_number, status)
                VALUES (%s, %s, %s, %s, %s, 'pending')
            """, (wd_id, user_id, amount, method, wd_number))

            # ইউজারের ব্যালেন্স ফ্রিজ করুন (অপশনাল)
            cursor.execute("""
                UPDATE users SET balance = balance - %s WHERE user_id = %s
            """, (amount, user_id))

            conn.commit()
            cursor.close()
            conn.close()

            # অ্যাডমিনদের কাছে পাঠান
            admin_text = (
                f"💸 **নতুন Withdrawal রিকোয়েস্ট**\n\n"
                f"🆔 WD ID: `{wd_id}`\n"
                f"👤 User ID: `{user_id}`\n"
                f"💳 Method: {method}\n"
                f"📞 Number: `{wd_number}`\n"
                f"💰 Amount: TK {amount:.2f}"
            )

            markup = types.InlineKeyboardMarkup()
            markup.add(
                types.InlineKeyboardButton("✅ Accept", callback_data=f"wd_acc_{wd_id}_{user_id}_{amount}"),
                types.InlineKeyboardButton("❌ Reject", callback_data=f"wd_rej_{wd_id}_{user_id}_{amount}")
            )

            try:
                conn = get_db()
                if conn:
                    cursor = conn.cursor()
                    cursor.execute("SELECT user_id FROM admins")
                    admin_list = cursor.fetchall()

                    if admin_list:
                        for admin in admin_list:
                            try:
                                bot.send_message(admin[0], admin_text, reply_markup=markup, parse_mode="Markdown")
                            except:
                                pass
                    else:
                        bot.send_message(OWNER_ID, admin_text, reply_markup=markup, parse_mode="Markdown")

                    cursor.close()
                    conn.close()
            except Exception as e:
                print(f"❌ Send to Admin Error: {e}")

            bot.send_message(chat_id, f"✅ Withdrawal রিকোয়েস্ট পাঠানো হয়েছে!\n\n🆔 WD ID: `{wd_id}`", parse_mode="Markdown")

    except Exception as e:
        print(f"❌ Withdrawal Confirm Error: {e}")
        bot.answer_callback_query(call.id, "❌ Error!", show_alert=True)

def handle_withdrawal_order(call, chat_id, data):
    """অ্যাডমিন উইথড্রয়াল এক্সেপ্ট/রিজেক্ট করুন"""
    try:
        if data.startswith("wd_acc_"):
            parts = data.replace("wd_acc_", "").rsplit('_', 2)
            if len(parts) >= 3:
                wd_id = parts[0]
                user_id = parts[1]
                amount_str = parts[2]

                try:
                    amount = float(amount_str)
                except:
                    return bot.answer_callback_query(call.id, "❌ Invalid Amount!", show_alert=True)

                try:
                    user_id = int(user_id)
                except:
                    return bot.answer_callback_query(call.id, "❌ Invalid User ID!", show_alert=True)

                admin_id = call.from_user.id

                conn = get_db()
                if conn:
                    cursor = conn.cursor()

                    # চেক করুন রিকোয়েস্ট আছে কিনা
                    cursor.execute("SELECT status FROM withdrawals WHERE withdrawal_id = %s", (wd_id,))
                    result = cursor.fetchone()

                    if not result:
                        cursor.close()
                        conn.close()
                        return bot.answer_callback_query(call.id, "⚠️ WD রিকোয়েস্ট পাওয়া যায়নি!", show_alert=True)

                    if result[0] != 'pending':
                        cursor.close()
                        conn.close()
                        return bot.answer_callback_query(call.id, "⚠️ এই রিকোয়েস্ট ইতিমধ্যে প্রসেসড!", show_alert=True)

                    # এক্সেপ্ট করুন
                    cursor.execute("""
                        UPDATE withdrawals SET status = 'approved', processed_by = %s
                        WHERE withdrawal_id = %s
                    """, (admin_id, wd_id))

                    conn.commit()
                    cursor.close()
                    conn.close()

                    # ইউজারকে জানান
                    msg_text = f"✅ আপনার TK {amount} উইথড্রয়াল সফল হয়েছে!\n\n🆔 WD ID: `{wd_id}`\n\n💳 আপনার ওয়ালেটে টাকা পেতে 24 ঘন্টা সময় লাগতে পারে।"
                    safe_send(user_id, msg_text, parse_mode="Markdown")

                    admin_name = call.from_user.first_name
                    msg = f"✅ APPROVED\n\n✔ By: {admin_name}\n🆔 WD: {wd_id}\n💰 Amount: TK {amount}"
                    bot.send_message(chat_id, msg)
                    bot.answer_callback_query(call.id, "✅ Approved!")

        elif data.startswith("wd_rej_"):
            parts = data.replace("wd_rej_", "").rsplit('_', 2)
            if len(parts) >= 3:
                wd_id = parts[0]
                user_id = parts[1]
                amount_str = parts[2]

                try:
                    amount = float(amount_str)
                except:
                    return bot.answer_callback_query(call.id, "❌ Invalid Amount!", show_alert=True)

                try:
                    user_id = int(user_id)
                except:
                    return bot.answer_callback_query(call.id, "❌ Invalid User ID!", show_alert=True)

                conn = get_db()
                if conn:
                    cursor = conn.cursor()

                    # চেক করুন
                    cursor.execute("SELECT status FROM withdrawals WHERE withdrawal_id = %s", (wd_id,))
                    result = cursor.fetchone()

                    if not result or result[0] != 'pending':
                        cursor.close()
                        conn.close()
                        return bot.answer_callback_query(call.id, "⚠️ এই রিকোয়েস্ট ইতিমধ্যে প্রসেসড!", show_alert=True)

                    # রিজেক্ট করুন
                    cursor.execute("""
                        UPDATE withdrawals SET status = 'rejected'
                        WHERE withdrawal_id = %s
                    """, (wd_id,))

                    # ব্যালেন্স ফেরত দিন
                    cursor.execute("""
                        UPDATE users SET balance = balance + %s WHERE user_id = %s
                    """, (amount, user_id))

                    conn.commit()
                    cursor.close()
                    conn.close()

                    # ইউজারকে জানান
                    msg_text = f"❌ আপনার উইথড্রয়াল রিজেক্ট করা হয়েছে।\n\n🆔 WD ID: `{wd_id}`\n💰 Amount: TK {amount}\n\nটাকা আপনার অ্যাকাউন্টে ফেরত দেওয়া হয়েছে।"
                    safe_send(user_id, msg_text, parse_mode="Markdown")

                    admin_name = call.from_user.first_name
                    msg = f"❌ REJECTED\n\n❌ By: {admin_name}\n🆔 WD: {wd_id}\n💰 Amount: TK {amount}"
                    bot.send_message(chat_id, msg)
                    bot.answer_callback_query(call.id, "❌ Rejected!")

    except Exception as e:
        print(f"❌ Withdrawal Order Error: {e}")
        import traceback
        traceback.print_exc()
        bot.answer_callback_query(call.id, "❌ Error!", show_alert=True)

# --- [CANCEL COMMAND] ---
@bot.message_handler(commands=['cancel'])
def cancel_operation(message):
    """চলমান অপারেশন বন্ধ করুন"""
    try:
        user_id = message.from_user.id
        chat_id = message.chat.id

        # ডাটাবেসে cancel state সেভ করুন
        set_cancel_flag(user_id)

        markup = types.ReplyKeyboardMarkup(row_width=2, resize_keyboard=True)
        markup.add("🛒 Buy Proxy", "💰 Balance")
        markup.add("💳 Deposit", "💸 Withdrawal")
        markup.add("👥 Referral", "🎧 Support")

        # Admin থাকলে Admin Panel দেখান
        if is_admin(user_id):
            markup.add("⚙️ Admin Panel")

        bot.send_message(chat_id, "�� অপারেশন বন্ধ করা হয়েছে।\n\n🏠 মেনুতে ফিরে এসেছেন।", reply_markup=markup)

    except Exception as e:
        print(f"❌ Cancel Error: {e}")

# --- [BROADCAST SYSTEM] ---
@bot.message_handler(func=lambda m: m.text == '📢 Broadcast')
def broadcast_init(message):
    """ব্রডকাস্ট শুরু করুন (শুধু অ্যাডমিন)"""
    try:
        user_id = message.from_user.id

        # চেক করুন অ্যাডমিন কিনা
        conn = get_db()
        if not conn:
            return bot.send_message(message.chat.id, "❌ ডাটাবেজ সংযোগ ব্যর্থ!")

        cursor = conn.cursor()
        cursor.execute("SELECT user_id FROM admins WHERE user_id = %s", (user_id,))
        result = cursor.fetchone()
        cursor.close()
        conn.close()

        if not result and user_id != OWNER_ID:
            return bot.send_message(message.chat.id, "❌ শুধু অ্যাডমিন এই কমান্ড ব্যবহার করতে পারেন!")

        msg = bot.send_message(message.chat.id, "📢 সব মেম্বারদের কাছে কী মেসেজ পাঠাতে চান?\n\n(টেক্সট, ছবি বা ভিডিও পাঠান)")
        bot.register_next_step_handler(msg, process_broadcast_message)

    except Exception as e:
        print(f"❌ Broadcast Init Error: {e}")

def process_broadcast_message(message):
    """ব্রডকাস্ট মেসেজ প্রসেস করুন"""
    try:
        admin_id = message.from_user.id
        chat_id = message.chat.id

        # মেসেজ টাইপ চেক করুন
        msg_type = message.content_type

        if msg_type == 'text':
            content = message.text
            file_id = None
        elif msg_type == 'photo':
            content = message.caption if message.caption else "📸 ছবি"
            file_id = message.photo[-1].file_id
        elif msg_type == 'video':
            content = message.caption if message.caption else "🎥 ভিডিও"
            file_id = message.video.file_id
        else:
            return bot.send_message(chat_id, "❌ শুধু টেক্সট, ছবি বা ভিডিও সাপোর্ট করি!")

        # কনফার্মেশন দিন
        markup = types.InlineKeyboardMarkup()
        markup.add(
            types.InlineKeyboardButton("✅ Send", callback_data=f"bc_send_{msg_type}"),
            types.InlineKeyboardButton("❌ Cancel", callback_data="bc_cancel")
        )

        confirm_msg = f"📢 **Broadcast Preview:**\n\n{content}\n\n**নিশ্চিত?**"

        # Preview মেসেজ সেভ করুন (সাময়িক)
        conn = get_db()
        if conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO broadcast_queue (admin_id, message_type, message_content, file_id, status)
                VALUES (%s, %s, %s, %s, 'pending')
            """, (admin_id, msg_type, content, file_id if file_id else ""))
            conn.commit()
            cursor.close()
            conn.close()

        bot.send_message(chat_id, confirm_msg, reply_markup=markup, parse_mode="Markdown")

    except Exception as e:
        print(f"❌ Broadcast Process Error: {e}")

def handle_broadcast_callback(call, chat_id, data):
    """ব্রডকাস্ট callback হ্যান্ডেল করুন"""
    try:
        admin_id = call.from_user.id

        if data.startswith("bc_send_"):
            msg_type = data.replace("bc_send_", "")

            conn = get_db()
            if conn:
                cursor = conn.cursor()

                # সর্বশেষ ব্রডকাস্ট পান
                cursor.execute("""
                    SELECT message_content, file_id FROM broadcast_queue 
                    WHERE admin_id = %s AND status = 'pending' 
                    ORDER BY id DESC LIMIT 1
                """, (admin_id,))
                bc_res = cursor.fetchone()

                if bc_res:
                    content = bc_res[0]
                    file_id = bc_res[1]

                    # সব ইউজার পান
                    cursor.execute("SELECT user_id FROM users")
                    user_list = cursor.fetchall()

                    if user_list:
                        success_count = 0
                        failed_count = 0

                        for user in user_list:
                            try:
                                if msg_type == 'text':
                                    bot.send_message(user[0], f"📢 **Admin Broadcast:**\n\n{content}", parse_mode="Markdown")
                                elif msg_type == 'photo' and file_id:
                                    bot.send_photo(user[0], file_id, caption=f"📢 **Admin Broadcast:**\n\n{content}", parse_mode="Markdown")
                                elif msg_type == 'video' and file_id:
                                    bot.send_video(user[0], file_id, caption=f"📢 **Admin Broadcast:**\n\n{content}", parse_mode="Markdown")

                                success_count += 1
                            except Exception as e:
                                print(f"Failed to send to {user[0]}: {e}")
                                failed_count += 1

                        # ব্রডকাস্ট স্ট্যাটাস আপডেট করুন
                        cursor.execute("""
                            UPDATE broadcast_queue SET status = 'sent' 
                            WHERE admin_id = %s AND status = 'pending'
                        """, (admin_id,))
                        conn.commit()

                        result_msg = f"✅ ব্রডকাস্ট সম্পন্ন!\n\n✔️ সফল: {success_count}\n❌ ব্যর্থ: {failed_count}"
                        bot.send_message(chat_id, result_msg)

                cursor.close()
                conn.close()

            bot.answer_callback_query(call.id, "✅ Broadcast Sent!")

        elif data == "bc_cancel":
            conn = get_db()
            if conn:
                cursor = conn.cursor()
                cursor.execute("""
                    UPDATE broadcast_queue SET status = 'cancelled' 
                    WHERE admin_id = %s AND status = 'pending'
                """, (admin_id,))
                conn.commit()
                cursor.close()
                conn.close()

            bot.send_message(chat_id, "❌ ব্রডকাস্ট বাতিল করা হয়েছে।")
            bot.answer_callback_query(call.id, "❌ Cancelled!")

    except Exception as e:
        print(f"❌ Broadcast Callback Error: {e}")
        bot.answer_callback_query(call.id, "❌ Error!", show_alert=True)

# --- [HELPER FUNCTIONS] ---
def safe_send(chat_id, text, **kwargs):
    """নিরাপদভাবে মেসেজ পাঠান"""
    try:
        chat_id = int(chat_id)
        if chat_id < 100000:
            print(f"⚠️ Blocked invalid ID: {chat_id}")
            return False
        bot.send_message(chat_id, text, **kwargs)
        return True
    except Exception as e:
        print(f"❌ Safe Send Error to {chat_id}: {e}")
        return False

def is_admin(user_id):
    """অ্যাডমিন চেক করুন"""
    if user_id == OWNER_ID:
        return True
    try:
        conn = get_db()
        if not conn:
            return False
        cursor = conn.cursor()
        cursor.execute("SELECT user_id FROM admins WHERE user_id = %s", (user_id,))
        res = cursor.fetchone()
        cursor.close()
        conn.close()
        return res is not None
    except:
        return False

def is_subscribed(user_id):
    """চ্যানেল সাবস্ক্রিপশন চেক করুন"""
    try:
        status = bot.get_chat_member(CHANNEL_ID, user_id).status
        return status in ['member', 'administrator', 'creator']
    except:
        return False

def give_referral_bonus(buyer_id):
    """রেফারেল বোনাস দিন"""
    try:
        conn = get_db()
        if not conn:
            return

        cursor = conn.cursor()
        # ইউজারের রেফারার কে তা খুঁজে বের করা
        cursor.execute("SELECT referred_by FROM users WHERE user_id = %s", (buyer_id,))
        result = cursor.fetchone()

        if result and result[0]:
            referrer_id = result[0]
            bonus_amount = 6.00  # বোনাস পরিমাণ

            # সমস্যা এখানে ছিল: 'amount' ও 'user_id' এর বদলে 'bonus_amount' ও 'referrer_id' হবে
            # এবং SQLite হলে '?' আর MySQL হলে '%s' ব্যবহার করতে হয়
            cursor.execute("UPDATE users SET balance = balance + %s WHERE user_id = %s", (bonus_amount, referrer_id))
            conn.commit()

            safe_send(referrer_id, f"💰 **রেফারেল বোনাস!**\nআপনার বন্ধু একটি প্রক্সি কিনেছে, তাই আপনি পেয়েছেন `{bonus_amount} BDT`", parse_mode="Markdown")

        cursor.close()
        conn.close()
    except Exception as e:
        print(f"❌ Referral Bonus Error: {e}")

# --- [KEYBOARD MENUS] ---
def user_dashboard(chat_id):
    """ইউজার ড্যাশবোর্ড দেখান - USD এবং BDT উভয়ই"""
    try:
        conn = get_db()
        if not conn:
            return

        cursor = conn.cursor()
        cursor.execute("SELECT balance FROM users WHERE user_id = %s", (chat_id,))
        result = cursor.fetchone()

        if result:
            # balance কে float এ রূপান্তর করুন
            balance_bdt = float(result[0])

            # BDT থেকে USD এ রূপান্তর
            exchange_rate = 0.008  # ১ টাকা = ০.০০৮ USD (অথবা ১ USD = ১২৫ টাকা)
            balance_usd = round(balance_bdt * exchange_rate, 2)

            # Dashboard মেসেজ
            dashboard_msg = (
                f"👤 **আপনার ড্যাশবোর্ড**\n\n"
                f"💵 **ব্যালেন্স (USD):** `${balance_usd}` USD\n"
                f"💰 **ব্যালেন্স (BDT):** `{balance_bdt:.2f}` টাকা\n\n"
                f"━━━━━━━━━━━━━━━━━━\n\n"
                f"নিচে থেকে অপশন বেছে নিন:"
            )

            # কীবোর্ড মার্কআপ
            markup = types.ReplyKeyboardMarkup(row_width=2, resize_keyboard=True)
            markup.add('🛒 Buy Proxy', '💰 Balance')
            markup.add('💳 Deposit', '💸 Withdrawal')
            markup.add('👥 Referral', '🎧 Support')

            # চেক করুন অ্যাডমিন কিনা
            if is_admin(chat_id):
                markup.add('⚙️ Admin Panel')

            bot.send_message(chat_id, dashboard_msg, reply_markup=markup, parse_mode="Markdown")

        cursor.close()
        conn.close()

    except Exception as e:
        print(f"❌ Dashboard Error: {e}")
        bot.send_message(chat_id, "❌ ড্যাশবোর্ড লোড করতে ত্রুটি হয়েছে!")

def admin_dashboard(chat_id):
    """অ্যাডমিন মেনু দেখান"""
    markup = types.ReplyKeyboardMarkup(row_width=2, resize_keyboard=True)
    markup.add('➕ Add Proxy', '📋 Proxy List')
    markup.add('💰 Edit Balance', '📢 Broadcast')
    markup.add('➕ Add Admin', '➖ Remove Admin')
    markup.add('🔙 Back to User Panel')
    bot.send_message(chat_id, "🛠 **Admin Control Panel**", parse_mode="Markdown", reply_markup=markup)

# --- [ADMIN: PROXY MANAGEMENT] ---
@bot.message_handler(func=lambda m: m.text == '➕ Add Proxy')
def admin_add_service(message):
    """নতুন প্রক্সি প্রোভাইডার যোগ করুন"""
    if not is_admin(message.from_user.id):
        return
    msg = bot.send_message(message.chat.id, "🆕 **প্রক্সি প্রোভাইডারের নাম লিখুন:**")
    bot.register_next_step_handler(msg, save_service_name)

def save_service_name(message):
    """সার্ভিস নাম সেভ করুন"""
    try:
        conn = get_db()
        if not conn:
            return bot.send_message(message.chat.id, "❌ ডাটাবেজ সংযোগ ব্যর্থ!")

        cursor = conn.cursor()
        cursor.execute("INSERT INTO proxy_list (proxy_name) VALUES (%s)", (message.text,))
        conn.commit()
        cursor.close()
        conn.close()
        bot.send_message(message.chat.id, f"✅ Service **{message.text}** তৈরি হয়েছে।\nএখন '📋 Proxy List' এ যান।", parse_mode="Markdown")
    except mysql.connector.errors.IntegrityError:
        bot.send_message(message.chat.id, "❌ এই নাম অলরেডি আছে।")
    except Exception as e:
        print(f"❌ Save Service Error: {e}")
        bot.send_message(message.chat.id, f"❌ ভুল: {str(e)}")

@bot.message_handler(func=lambda m: m.text == '📋 Proxy List')
def admin_view_services(message):
    """সকল প্রক্সি সার্ভিস দেখান"""
    if not is_admin(message.from_user.id):
        return

    try:
        conn = get_db()
        if not conn:
            return bot.send_message(message.chat.id, "❌ ডাটাবেজ সংযোগ ব্যর্থ!")

        cursor = conn.cursor()
        cursor.execute("SELECT id, proxy_name FROM proxy_list")
        services = cursor.fetchall()
        cursor.close()
        conn.close()

        if not services:
            return bot.send_message(message.chat.id, "📭 কোনো সার্ভিস নেই।")

        markup = types.InlineKeyboardMarkup(row_width=1)
        for s in services:
            markup.add(types.InlineKeyboardButton(f"⚙️ {s[1]}", callback_data=f"adm_srv_{s[0]}"))

        bot.send_message(message.chat.id, "📂 **সার্ভিস সিলেক্ট করুন:**", reply_markup=markup, parse_mode="Markdown")
    except Exception as e:
        print(f"❌ View Services Error: {e}")
        bot.send_message(message.chat.id, f"❌ ভুল: {str(e)}")

# --- [ADMIN: BALANCE EDIT] ---
@bot.message_handler(func=lambda m: m.text == '💰 Edit Balance')
def admin_edit_balance_init(message):
    """ব্যালেন্স এডিটিং শুরু করুন"""
    if not is_admin(message.from_user.id):
        return
    msg = bot.send_message(message.chat.id, "👤 যার ব্যালেন্স এডিট করতে চান তার **User ID** দিন:")
    bot.register_next_step_handler(msg, admin_edit_balance_options)

def admin_edit_balance_options(message):
    """ব্যালেন্স এডিট অপশন দেখান"""
    try:
        target_id = message.text.strip()
        if not target_id.isdigit():
            return bot.send_message(message.chat.id, "❌ আইডি অবশ্যই সংখ্যা হতে হবে।")

        markup = types.InlineKeyboardMarkup(row_width=1)
        markup.add(
            types.InlineKeyboardButton("➕ Add Money", callback_data=f"bal_add_{target_id}"),
            types.InlineKeyboardButton("🎯 Set Balance", callback_data=f"bal_set_{target_id}"),
            types.InlineKeyboardButton("🔄 Reset to 0", callback_data=f"bal_reset_{target_id}")
        )
        bot.send_message(message.chat.id, f"👤 User: `{target_id}`\n**অ্যাকশন সিলেক্ট কর���ন:**", reply_markup=markup, parse_mode="Markdown")
    except Exception as e:
        print(f"❌ Balance Options Error: {e}")
        bot.send_message(message.chat.id, f"❌ ভুল: {str(e)}")

# --- [ADMIN: ADD/REMOVE ADMIN] ---
@bot.message_handler(func=lambda m: m.text == '➕ Add Admin')
def admin_add_init(message):
    """নতুন অ্যাডমিন যোগ করুন"""
    if not is_admin(message.from_user.id):
        return
    msg = bot.send_message(message.chat.id, "👤 যাকে অ্যাডমিন করতে চান তার **User ID** দিন:")
    bot.register_next_step_handler(msg, process_add_admin)

def process_add_admin(message):
    """অ্যাডমিন প্রসেস করুন"""
    try:
        if not message.text.isdigit():
            return bot.send_message(message.chat.id, "❌ আইডি অবশ্যই সংখ্যা হতে হবে।")

        new_admin = int(message.text)
        conn = get_db()
        if not conn:
            return bot.send_message(message.chat.id, "❌ ডাটাবেজ সংযোগ ব্যর্থ!")

        cursor = conn.cursor()
        cursor.execute("INSERT IGNORE INTO admins (user_id) VALUES (%s)", (new_admin,))
        conn.commit()
        cursor.close()
        conn.close()

        bot.send_message(message.chat.id, f"✅ User `{new_admin}` কে সফলভাবে অ্যাডমিন করা হয়েছে।", parse_mode="Markdown")
    except Exception as e:
        print(f"❌ Add Admin Error: {e}")
        bot.send_message(message.chat.id, f"❌ ভুল: {str(e)}")

@bot.message_handler(func=lambda m: m.text == '➖ Remove Admin')
def admin_rem_init(message):
    """অ্যাডমিন রিমুভ করুন"""
    if not is_admin(message.from_user.id):
        return
    msg = bot.send_message(message.chat.id, "👤 যার অ্যাডমিন পাওয়ার সরাতে চান তার **User ID** দিন:")
    bot.register_next_step_handler(msg, process_rem_admin)

def process_rem_admin(message):
    """অ্যাডমিন রিমুভ প্রসেস করুন"""
    try:
        if not message.text.isdigit():
            return bot.send_message(message.chat.id, "❌ আইডি অবশ্যই সংখ্যা হতে হবে।")

        rem_admin = int(message.text)
        conn = get_db()
        if not conn:
            return bot.send_message(message.chat.id, "❌ ডাটাবেজ সংযোগ ব্যর্থ!")

        cursor = conn.cursor()
        cursor.execute("DELETE FROM admins WHERE user_id = %s", (rem_admin,))
        conn.commit()
        cursor.close()
        conn.close()

        bot.send_message(message.chat.id, f"✅ User `{rem_admin}` কে অ্যাডমিন লিস্ট থেকে সরানো হয়েছে।", parse_mode="Markdown")
    except Exception as e:
        print(f"❌ Remove Admin Error: {e}")
        bot.send_message(message.chat.id, f"❌ ভুল: {str(e)}")

# --- [USER: BUY PROXY] ---
@bot.message_handler(func=lambda m: m.text == '🛒 Buy Proxy')
def user_buy_init(message):
    """প্রক্সি কেনা শুরু করুন"""
    if not is_subscribed(message.from_user.id):
        return bot.send_message(message.chat.id, f"❌ আগে আমাদের চ্যানেলে জয়েন করুন: {CHANNEL_ID}")

    try:
        conn = get_db()
        if not conn:
            return bot.send_message(message.chat.id, "❌ ডাটাবেজ সংযোগ ব্যর্থ!")

        cursor = conn.cursor()
        cursor.execute("""
            SELECT DISTINCT pl.id, pl.proxy_name 
            FROM proxy_list pl 
            JOIN proxies p ON pl.id = p.provider_id 
            WHERE p.is_sold = FALSE
        """)
        services = cursor.fetchall()
        cursor.close()
        conn.close()

        if not services:
            return bot.send_message(message.chat.id, "📭 বর্তমানে কোনো স্টক নেই।")

        markup = types.InlineKeyboardMarkup(row_width=1)
        for s in services:
            markup.add(types.InlineKeyboardButton(f"🌐 {s[1]}", callback_data=f"u_srv_{s[0]}"))

        bot.send_message(message.chat.id, "🛒 **প্রোভাইডার সিলেক্ট করুন:**", reply_markup=markup, parse_mode="Markdown")
    except Exception as e:
        print(f"❌ Buy Init Error: {e}")
        bot.send_message(message.chat.id, f"❌ ভুল: {str(e)}")

# --- [DEPOSIT METHOD] ---
@bot.message_handler(func=lambda m: m.text == '💳 Deposit')
def deposit_method(message):
    """ডিপোজিট মেথড বেছে নিন"""
    markup = types.InlineKeyboardMarkup(row_width=2)

    btn_bkash = types.InlineKeyboardButton("💸 Bkash", callback_data="dep_bkash")
    btn_nagad = types.InlineKeyboardButton("💰 Nagad", callback_data="dep_nagad")
    btn_rocket = types.InlineKeyboardButton("🚀 Rocket", callback_data="dep_rocket")
    btn_binance = types.InlineKeyboardButton("🟡 Binance", callback_data="dep_binance")

    markup.add(btn_bkash, btn_nagad)
    markup.add(btn_rocket, btn_binance)

    bot.send_message(
        message.chat.id, 
        "💳 **পেমেন্ট মেথড বেছে নিন:**", 
        reply_markup=markup, 
        parse_mode="Markdown"
    )

# --- [BALANCE] ---
@bot.message_handler(func=lambda m: m.text == '💰 Balance')
def show_balance(message):
    """ব্যালেন্স দেখান"""
    try:
        conn = get_db()
        if not conn:
            return bot.send_message(message.chat.id, "❌ ডাটাবেজ সংযোগ ব্যর্থ!")

        cursor = conn.cursor()
        cursor.execute("SELECT balance FROM users WHERE user_id = %s", (message.from_user.id,))
        res = cursor.fetchone()
        cursor.close()
        conn.close()

        bal = res[0] if res else 0.00
        balance_text = (
            f"👤 **User:** `{message.from_user.id}`\n"
            f"💵 **আপনার ব্যালেন্স:** `{bal:.2f} BDT`"
        )
        bot.reply_to(message, balance_text, parse_mode="Markdown")
    except Exception as e:
        print(f"❌ Balance Error: {e}")
        bot.send_message(message.chat.id, f"❌ ভুল: {str(e)}")

# --- [REFERRAL] ---
@bot.message_handler(func=lambda m: m.text == '👥 Referral')
def show_referral(message):
    """রেফারেল তথ্য দেখান"""
    try:
        bot_info = bot.get_me()
        refer_link = f"https://t.me/{bot_info.username}?start={message.chat.id}"

        conn = get_db()
        if not conn:
            return bot.send_message(message.chat.id, "❌ ডাটাবেজ সংযোগ ব্যর্থ!")

        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM users WHERE referred_by = %s", (message.chat.id,))
        total_ref = cursor.fetchone()[0]
        cursor.close()
        conn.close()

        ref_text = (
            "<b>👥 রেফারেল প্রোগ্রাম (Unlimited Earnings)</b>\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "আপনার বন্ধুদের আমাদের বটে আমন্ত্রণ জানান এবং আজীবন ইনকাম করুন!\n\n"
            "🎁 <b>অফার:</b> আপনার বন্ধু প্রক্সি বাই করলে পাবেন বোনাস!\n"
            f"👤 <b>আপনার মোট রেফার:</b> {total_ref} জন\n"
            f"🔗 <b>আপনার রেফার লিঙ্ক:</b>\n<code>{refer_link}</code>\n"
            "━━━━━━━━━━━━━━━━━━━━"
        )
        bot.send_message(message.chat.id, ref_text, parse_mode="HTML")
    except Exception as e:
        print(f"❌ Referral Error: {e}")
        bot.send_message(message.chat.id, f"❌ ভুল: {str(e)}")

# --- [SUPPORT] ---
@bot.message_handler(func=lambda m: m.text == '🎧 Support')
def show_support(message):
    """সাপোর্ট তথ্য দেখান"""
    support_text = (
        "<b>🫂 আমাদের বটে আপনার যে কোনো সমস্যা হলে সরাসরি যোগাযোগ করুন:</b>\n\n"
        "👑 <b>Owner:</b> @Awm_Owner\n"
        "🧑‍💻 <b>Admin:</b> @Awm_Admin_1\n"
        "🧑‍💻 <b>Admin:</b> @azmainex3"
    )
    bot.send_message(message.chat.id, support_text, parse_mode="HTML")

# --- [MAIN CALLBACK HANDLER] ---
# --- [MAIN CALLBACK HANDLER] ---
@bot.callback_query_handler(func=lambda call: True)
def handle_all_callbacks(call):
    """সকল callback queries হ্যান্ডেল করুন"""
    try:
        # নিরাপদভাবে chat_id এবং message_id পান
        if call.message:
            chat_id = call.message.chat.id
            message_id = call.message.message_id
        else:
            chat_id = call.from_user.id
            message_id = None

        data = call.data
        print(f"✅ Callback: {data} | Chat: {chat_id}")

        # --- ব্যালেন্স এডিট ---
        if data.startswith('bal_'):
            handle_balance_callback(call, chat_id, message_id, data)

        # --- ডিপোজিট বাতিল ---
        elif data == "cancel_deposit":
            handle_cancel_deposit(call, chat_id, message_id)

        # --- ডিপোজিট এক্সেপ্ট/রিজেক্ট ---
        elif data.startswith("dep_acc_") or data.startswith("dep_rej_"):
            handle_admin_deposit_order(call, chat_id, message_id, data)

        # --- ইউজার সার্ভিস সিলেক্ট ---
        elif data.startswith('u_srv_'):
            handle_user_service(call, chat_id, message_id, data)

        # --- ডিপোজিট মেথড ---
        elif data.startswith("dep_"):
            handle_deposit_method(call, chat_id, message_id, data)

        # --- উইথড্রয়াল মেথড ---
        elif data.startswith("wd_"):
            if data.startswith("wd_bkash") or data.startswith("wd_nagad") or data.startswith("wd_rocket") or data.startswith("wd_binance"):
                handle_withdrawal_method(call, chat_id, data)
            elif data.startswith("wd_confirm_"):
                handle_withdrawal_confirm(call, chat_id, data)
            elif data.startswith("wd_cancel"):
                bot.send_message(chat_id, "❌ উইথড্রয়াল বাতিল করা হয়েছে।")
            elif data.startswith("wd_acc_") or data.startswith("wd_rej_"):
                handle_withdrawal_order(call, chat_id, data)

        # --- প্যাকেজ কনফার্মেশন ---
        elif data.startswith('confirm_buy_'):
            handle_confirm_buy(call, chat_id, message_id, data)

        # --- কেনাকাটা ক্যানসেল ---
        elif data == 'buy_cancel':
            handle_buy_cancel(call, chat_id, message_id)

        # --- চূড়ান্ত কেনাকাটা ---
        elif data.startswith('buy_confirm_'):
            handle_final_purchase(call, chat_id, message_id, data)

        # --- অ্যাডমিন সার্ভিস ---
        elif data.startswith('adm_srv_'):
            handle_admin_service(call, chat_id, message_id, data)

        # --- প্যাকেজ যোগ করুন ---
        elif data.startswith('add_pkg_'):
            handle_add_package(call, chat_id, data)

        # --- স্টক ইনপুট ---
        elif data.startswith('stk_in_'):
            handle_stock_input(call, chat_id, message_id, data)

        # --- বাল্ক ফাইনাল ---
        elif data.startswith('bulk_final_'):
            handle_bulk_final(call, chat_id, data)

        # --- সার্ভিস ডিলিট ---
        elif data.startswith('del_srv_'):
            handle_delete_service(call, chat_id, message_id, data)

        # --- ফরম্যাট সেট ---
        elif data.startswith('set_fmt_'):
            handle_set_format(call, chat_id, data)

                # --- ব্রডকাস্ট ---
        elif data.startswith("bc_"):
            handle_broadcast_callback(call, chat_id, data)
        bot.answer_callback_query(call.id)

    except Exception as e:
        print(f"❌ Callback Error: {e}")
        try:
            bot.answer_callback_query(call.id, "❌ Error!", show_alert=True)
        except:
            pass
def update_balance(message, target_id, action):
    """ব্যালেন্স আপডেট প্রসেস করুন"""
    try:
        if not message.text.replace('.', '', 1).isdigit():
            return bot.send_message(message.chat.id, "❌ শুধু সংখ্যা দিন!")

        amount = float(message.text)
        conn = get_db()
        if not conn:
            return bot.send_message(message.chat.id, "❌ ডাটাবেজ সংযোগ ব্যর্থ!")

        cursor = conn.cursor()
        if action == "set":
            cursor.execute("UPDATE users SET balance = %s WHERE user_id = %s", (amount, target_id))
            msg_text = f"✅ User `{target_id}` এর ব্যালেন্স **{amount:.2f}** সেট করা হয়েছে।"
        elif action == "add":
            cursor.execute("UPDATE users SET balance = balance + %s WHERE user_id = %s", (amount, target_id))
            msg_text = f"✅ User `{target_id}` এর ব্যালেন্স **{amount:.2f}** যোগ করা হয়েছে।"

        conn.commit()
        cursor.close()
        conn.close()

        bot.send_message(message.chat.id, msg_text, parse_mode="Markdown")
        try:
            bot.send_message(target_id, f"💰 আপনার ব্যালেন্স আপডেট করা হয়েছে।\nনতুন লেনদেন: {amount:.2f} BDT", parse_mode="Markdown")
        except:
            pass

    except Exception as e:
        print(f"❌ Update Balance Error: {e}")
        bot.send_message(message.chat.id, f"❌ ভুল: {str(e)}")

def handle_admin_deposit_order(call, chat_id, message_id, data):
    """ডিপোজিট এক্সেপ্ট/রিজেক্ট করুন - সব এডমিনের কাছে আপডেট হবে"""
    try:
        if data.startswith("dep_acc_"):
            parts = data.replace("dep_acc_", "").rsplit('_', 2)

            if len(parts) >= 3:
                deposit_id = parts[0]
                user_id = parts[1]
                amount = parts[2]

                try:
                    user_id = int(user_id)
                    amount = float(amount)
                except:
                    return bot.answer_callback_query(call.id, "❌ Invalid Data!", show_alert=True)

                admin_id = call.from_user.id

                conn = get_db()
                if not conn:
                    return bot.answer_callback_query(call.id, "❌ DB Error!", show_alert=True)

                cursor = conn.cursor()

                # চেক করুন ডিপোজিট আছে কিনা এবং পেন্ডিং আছে কিনা
                cursor.execute("SELECT status FROM deposits WHERE deposit_id = %s", (deposit_id,))
                result = cursor.fetchone()

                if not result:
                    cursor.close()
                    conn.close()
                    return bot.answer_callback_query(call.id, "⚠️ ডিপোজিট পাওয়া যায়নি!", show_alert=True)

                if result[0] != 'pending':
                    cursor.close()
                    conn.close()
                    return bot.answer_callback_query(call.id, "⚠️ এই ডিপোজিট ইতিমধ্যে প্রসেসড!", show_alert=True)

                # ডিপোজিট স্ট্যাটাস আপডেট করুন
                cursor.execute("""
                    UPDATE deposits SET status = 'approved', processed_by = %s
                    WHERE deposit_id = %s
                """, (admin_id, deposit_id))

                # ইউজারে��� ব্যালেন্স যোগ করুন
                usd_amount = taka_to_usd(amount)
                cursor.execute("""
                    UPDATE users SET balance = balance + %s WHERE user_id = %s
                """, (usd_amount, user_id))

                conn.commit()

                # ✅ ইউজারকে মেসেজ পাঠান
                user_message = (
                    f"✅ **আপনার ডিপোজিট এপ্রুভ হয়েছে!**\n\n"
                    f"🆔 Deposit ID: `{deposit_id}`\n"
                    f"💰 Amount: `{amount}` TAKA\n"
                    f"💵 USD: `{usd_amount}` USD\n"
                    f"✅ স্ট্যাটাস: APPROVED\n\n"
                    f"💵 আপনার ব্যালেন্স আপডেট হয়েছে!"
                )

                try:
                    bot.send_message(user_id, user_message, parse_mode="Markdown")
                    print(f"✅ User {user_id} কে মেসেজ পাঠানো হয়েছে")
                except Exception as e:
                    print(f"❌ User Message Error: {e}")

                # ✅ সব এডমিনের কাছে আপডেট করুন
                admin_name = call.from_user.first_name

                # সব এডমিনের message_id পান
                cursor.execute("""
                    SELECT admin_id, message_id FROM admin_notifications 
                    WHERE order_id = %s
                """, (deposit_id,))
                admin_msgs = cursor.fetchall()

                # ✅ APPROVE করার সময় caption তৈরি করুন
                updated_caption = (
                    f"💰 **ডিপোজিট রিকোয়েস্ট**\n\n"
                    f"🆔 ID: `{deposit_id}`\n"
                    f"👤 User: `{user_id}`\n"
                    f"💰 Amount: `{amount}` TAKA\n"
                    f"💵 USD: `{usd_amount}` USD\n"
                    f"💳 Method: `Bkash/Nagad/Rocket`\n\n"
                    f"✅ **স্ট্যাটাস: APPROVED**\n"
                    f"✔️ By: {admin_name}"
                )

                # সব এডমিনের মেসেজ আপডেট করুন
                if admin_msgs:
                    for admin_msg in admin_msgs:
                        admin_id_msg = admin_msg[0]
                        msg_id = admin_msg[1]

                        try:
                            # Caption update করুন
                            bot.edit_message_caption(
                                chat_id=admin_id_msg,
                                message_id=msg_id,
                                caption=updated_caption,
                                parse_mode="Markdown"
                            )
                            print(f"✅ Admin {admin_id_msg} এর মেসেজ আপডেট হয়েছে")
                        except Exception as e:
                            print(f"❌ Edit message error for admin {admin_id_msg}: {e}")

                cursor.close()
                conn.close()

                # Current admin কে ফিডব্যাক দিন
                bot.answer_callback_query(call.id, "✅ ডিপোজিট এপ্রুভ হয়েছে!")

        elif data.startswith("dep_rej_"):
            parts = data.replace("dep_rej_", "").rsplit('_', 1)

            if len(parts) >= 2:
                deposit_id = parts[0]
                user_id = parts[1]

                try:
                    user_id = int(user_id)
                except:
                    return bot.answer_callback_query(call.id, "❌ Invalid User ID!", show_alert=True)

                conn = get_db()
                if not conn:
                    return bot.answer_callback_query(call.id, "❌ DB Error!", show_alert=True)

                cursor = conn.cursor()

                # স্ট্যাটাস চেক করুন এবং amount পান
                cursor.execute("SELECT status, amount FROM deposits WHERE deposit_id = %s", (deposit_id,))
                result = cursor.fetchone()

                if not result:
                    cursor.close()
                    conn.close()
                    return bot.answer_callback_query(call.id, "⚠️ ডিপোজিট পাওয়া যায়নি!", show_alert=True)

                if result[0] != 'pending':
                    cursor.close()
                    conn.close()
                    return bot.answer_callback_query(call.id, "⚠️ এই ডিপোজিট ইতিমধ্যে প্রসেসড!", show_alert=True)

                amount = float(result[1]) if result[1] else 0

                # ডিপোজিট রিজেক্ট করুন
                cursor.execute("""
                    UPDATE deposits SET status = 'rejected', processed_by = %s
                    WHERE deposit_id = %s
                """, (call.from_user.id, deposit_id))

                conn.commit()

                # ✅ ইউজারকে মেসেজ পাঠান
                user_message = (
                    f"❌ **আপনার ডিপোজিট রিজেক্ট করা হয়েছে**\n\n"
                    f"🆔 Deposit ID: `{deposit_id}`\n"
                    f"💰 Amount: `{amount}` TAKA\n"
                    f"❌ স্ট্যাটাস: REJECTED\n\n"
                    f"📝 কারণ: অ্যাডমিন দ্বারা রিজেক্ট করা হয়েছে\n\n"
                    f"🔄 আবার চেষ্টা করুন"
                )

                try:
                    bot.send_message(user_id, user_message, parse_mode="Markdown")
                    print(f"✅ User {user_id} কে রিজেক্ট মেসেজ পাঠানো হয়েছে")
                except Exception as e:
                    print(f"❌ User Message Error: {e}")

                # ✅ সব এডমিনের কাছে আপডেট করুন
                admin_name = call.from_user.first_name

                # সব এডমিনের message_id পান
                cursor.execute("""
                    SELECT admin_id, message_id FROM admin_notifications 
                    WHERE order_id = %s
                """, (deposit_id,))
                admin_msgs = cursor.fetchall()

                # ✅ REJECT করার সময় caption তৈরি করুন
                updated_caption = (
                    f"💰 **ডিপোজিট রিকোয়েস্ট**\n\n"
                    f"🆔 ID: `{deposit_id}`\n"
                    f"👤 User: `{user_id}`\n"
                    f"💰 Amount: `{amount}` TAKA\n"
                    f"💳 Method: `Bkash/Nagad/Rocket`\n\n"
                    f"❌ **স্ট্যাটাস: REJECTED**\n"
                    f"❌ By: {admin_name}"
                )

                # সব এডমিনের মেসেজ আপডেট করুন
                if admin_msgs:
                    for admin_msg in admin_msgs:
                        admin_id_msg = admin_msg[0]
                        msg_id = admin_msg[1]

                        try:
                            # Caption update করুন
                            bot.edit_message_caption(
                                chat_id=admin_id_msg,
                                message_id=msg_id,
                                caption=updated_caption,
                                parse_mode="Markdown"
                            )
                            print(f"✅ Admin {admin_id_msg} এর মেসেজ আপডেট হয়েছে")
                        except Exception as e:
                            print(f"❌ Edit message error for admin {admin_id_msg}: {e}")

                cursor.close()
                conn.close()

                # Current admin কে ফিডব্যাক দিন
                bot.answer_callback_query(call.id, "❌ ডিপোজিট রিজেক্ট হয়েছে!")

    except Exception as e:
        print(f"❌ Admin Deposit Order Error: {e}")
        import traceback
        traceback.print_exc()
        try:
            bot.answer_callback_query(call.id, "❌ Error!", show_alert=True)
        except:
            pass

# --- [CALLBACK HANDLERS] ---
def handle_balance_callback(call, chat_id, message_id, data):
    """ব্যালেন্স callback হ্যান্ডল করুন"""
    try:
        parts = data.split('_')
        action = parts[1]
        target_id = parts[2]

        conn = get_db()
        if not conn:
            return

        cursor = conn.cursor()

        if action == "reset":
            cursor.execute("UPDATE users SET balance = 0.00 WHERE user_id = %s", (target_id,))
            conn.commit()
            msg_text = f"✅ User `{target_id}` এর ব্যালেন্স **0.00** করা হয়েছে।"

        elif action == "set":
            msg = bot.send_message(chat_id, f"🎯 নতুন ব্যালেন্স লিখুন:")
            bot.register_next_step_handler(msg, lambda m: update_balance(m, target_id, "set"))
            cursor.close()
            conn.close()
            return

        elif action == "add":
            msg = bot.send_message(chat_id, f"➕ কত টাকা যোগ করতে চান:")
            bot.register_next_step_handler(msg, lambda m: update_balance(m, target_id, "add"))
            cursor.close()
            conn.close()
            return

        else:
            cursor.close()
            conn.close()
            return

        conn.commit()
        cursor.close()
        conn.close()

        if message_id:
            try:
                bot.edit_message_text(msg_text, chat_id, message_id, parse_mode="Markdown")
            except:
                bot.send_message(chat_id, msg_text, parse_mode="Markdown")
        else:
            bot.send_message(chat_id, msg_text, parse_mode="Markdown")

    except Exception as e:
        print(f"❌ Balance Callback Error: {e}")

def handle_cancel_deposit(call, chat_id, message_id):
    """ডিপোজিট ক্যানসেল করুন"""
    try:
        if message_id:
            try:
                bot.delete_message(chat_id, message_id)
            except:
                pass
        bot.send_message(chat_id, "❌ পেমেন্�� রিকোয়েস্ট বাতিল করা হয়েছে।")
    except Exception as e:
        print(f"❌ Cancel Deposit Error: {e}")

def handle_admin_order(call, chat_id, message_id, data):
    """অ্যাডমিন অর্ডার হ্যান্ডল করুন"""
    try:
        if data.startswith("adm_acc_"):
            parts = data.split('_')
            if len(parts) >= 4:
                user_id = parts[2]
                amount = parts[3]

                conn = get_db()
                if conn:
                    cursor = conn.cursor()
                    cursor.execute("UPDATE users SET balance = balance + %s WHERE user_id = %s", (float(amount), user_id))
                    conn.commit()
                    cursor.close()
                    conn.close()

                    safe_send(user_id, f"✅ আপনার {amount} টাকার ডিপোজিট সফল হয়েছে!")
                    if message_id:
                        try:
                            bot.delete_message(chat_id, message_id)
                        except:
                            pass

        elif data.startswith("adm_rej_"):
            parts = data.split('_')
            if len(parts) >= 3:
                user_id = parts[2]
                safe_send(user_id, "❌ আপনার ডিপোজিট রিকোয়েস্ট বাতিল করা হয়েছে।")
                if message_id:
                    try:
                        bot.delete_message(chat_id, message_id)
                    except:
                        pass
    except Exception as e:
        print(f"❌ Admin Order Error: {e}")

def handle_user_service(call, chat_id, message_id, data):
    """ইউজার সার্ভিস সিলেক্ট করুন"""
    try:
        srv_id = data.replace('u_srv_', '')
        conn = get_db()
        if not conn:
            return

        cursor = conn.cursor()
        cursor.execute("""
            SELECT DISTINCT pk.id, pk.pkg_name, pk.price 
            FROM packages pk 
            JOIN proxies p ON pk.id = p.pkg_id 
            WHERE pk.provider_id = %s AND p.is_sold = FALSE
        """, (srv_id,))
        pkgs = cursor.fetchall()
        cursor.close()
        conn.close()

        if not pkgs:
            bot.answer_callback_query(call.id, "❌ স্টক শেষ!", show_alert=True)
            return

        markup = types.InlineKeyboardMarkup(row_width=1)
        for pk in pkgs:
            markup.add(types.InlineKeyboardButton(f"🎁 {pk[1]} - ${pk[2]}", callback_data=f"confirm_buy_{pk[0]}"))

        if message_id:
            try:
                bot.edit_message_text("📦 **প্যাকেজ সিলেক্ট করুন:**", chat_id, message_id, reply_markup=markup, parse_mode="Markdown")
            except:
                bot.send_message(chat_id, "📦 **প্যাকেজ সিলেক্ট করুন:**", reply_markup=markup, parse_mode="Markdown")
        else:
            bot.send_message(chat_id, "📦 **প্যাকেজ সিলেক্ট করুন:**", reply_markup=markup, parse_mode="Markdown")

    except Exception as e:
        print(f"❌ User Service Error: {e}")

def handle_deposit_method(call, chat_id, message_id, data):
    """ডিপোজিট মেথড হ্যান্ডল করুন"""
    try:
        method = data.replace("dep_", "").capitalize()

        payment_text = (
            f"✅ **{method} Payment**\n\n"
            f"💱 **Rate:** 1$ = 125 TAKA\n"
            f"✅ **Min:** 1 TAKA\n\n"
            f"💰 **পরিমাণ লিখুন** (যেমন: 500)"
        )

        markup = types.InlineKeyboardMarkup()
        markup.add(types.InlineKeyboardButton("❌ Cancel", callback_data="cancel_deposit"))

        # ✅ পরিমাণ চাওয়ার মেসেজ পাঠান
        msg = bot.send_message(chat_id, payment_text, reply_markup=markup, parse_mode="Markdown")

        # ✅ সঠিকভাবে next step handler রেজিস্টার করুন
        bot.register_next_step_handler(msg, lambda m: process_deposit_amount(m, method))

    except Exception as e:
        print(f"❌ Deposit Method Error: {e}")
        bot.answer_callback_query(call.id, "❌ Error!", show_alert=True)

def handle_confirm_buy(call, chat_id, message_id, data):
    """প্যাকেজ কনফার্মেশন"""
    try:
        pkg_id = data.replace('confirm_buy_', '')
        conn = get_db()
        if not conn:
            return

        cursor = conn.cursor()
        cursor.execute("SELECT price, pkg_name FROM packages WHERE id = %s", (pkg_id,))
        pkg = cursor.fetchone()
        cursor.close()
        conn.close()

        if pkg:
            price_usd = float(pkg[0])
            price_bdt = price_usd * 125

            markup = types.InlineKeyboardMarkup(row_width=2)
            markup.add(
                types.InlineKeyboardButton("✅ Confirm", callback_data=f"buy_confirm_{pkg_id}"),
                types.InlineKeyboardButton("❌ Cancel", callback_data="buy_cancel")
            )

            confirm_text = (
                f"⚠️ **Confirm Purchase**\n\n"
                f"📦 **Package:** {pkg[1]}\n"
                f"💰 **Price:** ${price_usd} ({price_bdt} BDT)\n\n"
                f"নিশ্চিত?"
            )

            if message_id:
                try:
                    bot.edit_message_text(confirm_text, chat_id, message_id, reply_markup=markup, parse_mode="Markdown")
                except:
                    bot.send_message(chat_id, confirm_text, reply_markup=markup, parse_mode="Markdown")
            else:
                bot.send_message(chat_id, confirm_text, reply_markup=markup, parse_mode="Markdown")

    except Exception as e:
        print(f"❌ Confirm Buy Error: {e}")

def handle_buy_cancel(call, chat_id, message_id):
    """কেনাকাটা ক্যানসেল করুন"""
    try:
        if message_id:
            try:
                bot.delete_message(chat_id, message_id)
            except:
                pass
        bot.send_message(chat_id, "❌ কেনাকাটা বাতিল হয়েছে।")
    except Exception as e:
        print(f"❌ Buy Cancel Error: {e}")

def handle_final_purchase(call, chat_id, message_id, data):
    """চূড়ান্ত কেনাকাটা সম্পন্ন করুন"""
    try:
        pkg_id = data.replace('buy_confirm_', '')
        user_id = call.from_user.id
        DOLLAR_RATE = 125

        conn = get_db()
        if not conn:
            return

        cursor = conn.cursor()
        cursor.execute("SELECT price, pkg_name FROM packages WHERE id = %s", (pkg_id,))
        pkg = cursor.fetchone()

        cursor.execute("SELECT balance FROM users WHERE user_id = %s", (user_id,))
        user_bal_res = cursor.fetchone()
        user_bal = float(user_bal_res[0]) if user_bal_res else 0.0

        price_in_usd = float(pkg[0])
        price_in_bdt = price_in_usd * DOLLAR_RATE

        if user_bal < price_in_bdt:
            cursor.close()
            conn.close()
            bot.answer_callback_query(call.id, "❌ পর্যাপ্ত ব্যালেন্স নেই!", show_alert=True)
            return

        cursor.execute("SELECT id, proxy_data FROM proxies WHERE pkg_id = %s AND is_sold = FALSE LIMIT 1", (pkg_id,))
        proxy = cursor.fetchone()

        if not proxy:
            cursor.close()
            conn.close()
            bot.answer_callback_query(call.id, "❌ স্টক শেষ!", show_alert=True)
            return

        new_bal = user_bal - price_in_bdt
        cursor.execute("UPDATE users SET balance = %s WHERE user_id = %s", (new_bal, user_id))
        cursor.execute("UPDATE proxies SET is_sold = TRUE WHERE id = %s", (proxy[0],))
        conn.commit()
        cursor.close()
        conn.close()

        # প্রক্সি ডিটেইলস
        try:
            p_parts = proxy[1].split(':')
            p_ip = p_parts[0] if len(p_parts) > 0 else "N/A"
            p_port = p_parts[1] if len(p_parts) > 1 else "N/A"
            p_user = p_parts[2] if len(p_parts) > 2 else "N/A"
            p_pass = p_parts[3] if len(p_parts) > 3 else "N/A"

            success_text = (
                f"✅ **Purchase Successful!**\n\n"
                f"📦 **Package:** {pkg[1]}\n"
                f"💰 **Cost:** ${price_in_usd} ({price_in_bdt} BDT)\n\n"
                f"🔥 **Your Proxy:**\n"
                f"IP: `{p_ip}`\n"
                f"Port: `{p_port}`\n"
                f"User: `{p_user}`\n"
                f"Pass: `{p_pass}`\n\n"
                f"💵 **Balance:** `{new_bal:.2f} BDT`"
            )
        except:
            success_text = f"✅ কেনা সফল!\n\nপ্যাকেজ: {pkg[1]}\nমূল্য: ${price_in_usd}\nব্যালেন্স: {new_bal:.2f} BDT"

        if message_id:
            try:
                bot.edit_message_text(chat_id=chat_id, message_id=message_id, text=success_text, parse_mode="Markdown")
            except:
                bot.send_message(chat_id, success_text, parse_mode="Markdown")
        else:
            bot.send_message(chat_id, success_text, parse_mode="Markdown")

        give_referral_bonus(user_id)
        bot.answer_callback_query(call.id, "🎊 কেনা সফল!")

    except Exception as e:
        print(f"❌ Final Purchase Error: {e}")

def handle_admin_service(call, chat_id, message_id, data):
    """অ্যাডমিন সার্ভিস ম্যানেজ করুন"""
    try:
        srv_id = data.replace('adm_srv_', '')

        markup = types.InlineKeyboardMarkup(row_width=2)
        markup.add(
            types.InlineKeyboardButton("➕ Add Pkg", callback_data=f"add_pkg_{srv_id}"),
            types.InlineKeyboardButton("📥 Stock", callback_data=f"stk_in_{srv_id}")
        )
        markup.add(
            types.InlineKeyboardButton("📝 Format", callback_data=f"set_fmt_{srv_id}"),
            types.InlineKeyboardButton("🗑 Delete", callback_data=f"del_srv_{srv_id}")
        )

        if message_id:
            try:
                bot.edit_message_text("🛠 **সিলেক্ট করুন:**", chat_id, message_id, reply_markup=markup, parse_mode="Markdown")
            except:
                bot.send_message(chat_id, "🛠 **সিলেক্ট করুন:**", reply_markup=markup, parse_mode="Markdown")
        else:
            bot.send_message(chat_id, "🛠 **সিলেক্ট করুন:**", reply_markup=markup, parse_mode="Markdown")

    except Exception as e:
        print(f"❌ Admin Service Error: {e}")

def handle_add_package(call, chat_id, data):
    """প্যাকেজ যোগ করুন"""
    try:
        srv_id = data.replace('add_pkg_', '')
        msg = bot.send_message(chat_id, "🎁 প্যাকেজ নাম এবং দাম দিন (যেমন: 1GB - 1.50):")
        bot.register_next_step_handler(msg, lambda m: save_package_data(m, srv_id))
    except Exception as e:
        print(f"❌ Add Package Error: {e}")

def handle_stock_input(call, chat_id, message_id, data):
    """স্টক ইনপুট"""
    try:
        srv_id = data.replace('stk_in_', '')
        conn = get_db()
        if not conn:
            return

        cursor = conn.cursor()
        cursor.execute("SELECT id, pkg_name FROM packages WHERE provider_id = %s", (srv_id,))
        pkgs = cursor.fetchall()
        cursor.close()
        conn.close()

        if not pkgs:
            bot.answer_callback_query(call.id, "❌ আগে প্যাকেজ তৈরি করুন!", show_alert=True)
            return

        markup = types.InlineKeyboardMarkup(row_width=1)
        for pk in pkgs:
            markup.add(types.InlineKeyboardButton(f"📦 {pk[1]}", callback_data=f"bulk_final_{srv_id}_{pk[0]}"))

        if message_id:
            try:
                bot.edit_message_text("কোন প্যাকেজে?", chat_id, message_id, reply_markup=markup)
            except:
                bot.send_message(chat_id, "কোন প্যাকেজে?", reply_markup=markup)
        else:
            bot.send_message(chat_id, "কোন প্যাকেজে?", reply_markup=markup)

    except Exception as e:
        print(f"❌ Stock Input Error: {e}")

def handle_bulk_final(call, chat_id, data):
    """বাল্ক প্রক্সি সংযোজন"""
    try:
        parts = data.split('_')
        srv_id = parts[2]
        pkg_id = parts[3]
        msg = bot.send_message(chat_id, "📥 প্রক্সি লিস্ট দিন (প্রতিটি লাইনে একটি: IP:PORT:USER:PASS):")
        bot.register_next_step_handler(msg, lambda m: process_bulk_save(m, srv_id, pkg_id))
    except Exception as e:
        print(f"❌ Bulk Final Error: {e}")

def handle_delete_service(call, chat_id, message_id, data):
    """সার্ভিস ডিলিট করুন"""
    try:
        srv_id = data.replace('del_srv_', '')
        conn = get_db()
        if conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM proxy_list WHERE id = %s", (srv_id,))
            conn.commit()
            cursor.close()
            conn.close()

        bot.answer_callback_query(call.id, "✅ ডিলিট হয়েছে!", show_alert=True)

        if message_id:
            try:
                bot.delete_message(chat_id, message_id)
            except:
                pass

    except Exception as e:
        print(f"❌ Delete Service Error: {e}")

def handle_set_format(call, chat_id, data):
    """ফরম্যাট সেট করুন"""
    try:
        srv_id = data.replace('set_fmt_', '')
        msg = bot.send_message(chat_id, (
            "📝 **ফরম্যাট দিন:**\n\n"
            "`{protocol}` `{ip}` `{port}` `{user}` `{pass}`"
        ), parse_mode="Markdown")
        bot.register_next_step_handler(msg, lambda m: save_proxy_format(m, srv_id))
    except Exception as e:
        print(f"❌ Set Format Error: {e}")

# --- [SUPPORT FUNCTIONS] ---
def update_balance(message, target_id, mode):
    """ব্যালেন্স আপডেট করুন"""
    try:
        amount = float(message.text)
        conn = get_db()
        if not conn:
            return bot.send_message(message.chat.id, "❌ ডাটাবেজ সংযোগ ব্যর্থ!")

        cursor = conn.cursor()
        if mode == "set":
            cursor.execute("UPDATE users SET balance = %s WHERE user_id = %s", (amount, target_id))
        else:
            cursor.execute("UPDATE users SET balance = balance + %s WHERE user_id = %s", (amount, target_id))

        conn.commit()
        cursor.close()
        conn.close()

        bot.send_message(message.chat.id, f"✅ আপডেট হয়েছে!")
    except ValueError:
        bot.send_message(message.chat.id, "❌ শুধু সংখ্যা দিন!")

def process_deposit_amount(message, method):
    """ডিপোজিট পরিমাণ প্রসেস করুন"""
    try:
        user_id = message.from_user.id
        chat_id = message.chat.id

        # Cancel flag চেক করুন
        if check_cancel_flag(user_id):
            reset_cancel_flag(user_id)
            return bot.send_message(chat_id, "❌ পূর্ববর্তী অপারেশন বাতিল করা হয়েছে।")

        amount = message.text  # ✅ এটি ছিল না
        if not amount.replace('.', '', 1).isdigit():
            msg = bot.send_message(chat_id, "❌ শুধু সংখ্যা দিন:")
            bot.register_next_step_handler(msg, lambda m: process_deposit_amount(m, method))
            return

        taka = float(amount)
        numbers = {
            "Bkash": "01904779856",
            "Nagad": "01904779856",
            "Rocket": "01904779856",
            "Binance": "1102116802"
        }

        my_number = numbers.get(method, "Not Found")
        markup = types.InlineKeyboardMarkup()
        markup.add(types.InlineKeyboardButton("❌ বাতিল করুন", callback_data="cancel_deposit"))

        if method in ["Bkash", "Nagad", "Rocket"]:
            instructions = (
                f"✅ **{method} দিয়ে ডিপোজিট করুন**\n\n"
                f"💰 **পরিমাণ:** `{taka}` টাকা\n\n"
                f"━━━━━━━━━━━━━━━━━━\n\n"
                f"📱 **ধাপ ১:** এই নাম্বারে টাকা পাঠান:\n`{my_number}`\n\n"
                f"📸 **ধাপ २:** স্ক্রিনশট নিন\n\n"
                f"🔗 **ধাপ ३:** Transaction ID লিখে পাঠান\n\n"
                f"━━━━━━━━━━━━━━━━━━\n\n"
                f"✍️ নিচে আপনার Transaction ID লিখুন:"
            )
            msg = bot.send_message(chat_id, instructions, reply_markup=markup, parse_mode="Markdown")
            bot.register_next_step_handler(msg, lambda m: process_transaction_id(m, method, taka))

        elif method == "Binance":
            instructions = (
                f"��� **Binance দিয়ে ডিপোজিট করুন**\n\n"
                f"💰 **পরিমাণ:** `{taka}` TAKA (USD এ রূপান্তর করুন)\n\n"
                f"━━━━━━━━━━━━━━━━━━\n\n"
                f"🆔 **ইউজার আইডি:** `{my_number}`\n\n"
                f"📸 **ধাপ १:** USD এ পেমেন্ট করুন\n\n"
                f"📷 **ধাপ २:** পেমেন্টের স্ক্রিনশট নিন\n\n"
                f"🔗 **ধাপ ३:** শুধুমাত্র স্ক্রিনশট পাঠান\n\n"
                f"━━━━━━━━━━━━━━━━━━\n\n"
                f"✍️ স্ক্রিনশট পাঠান:"
            )
            msg = bot.send_message(chat_id, instructions, reply_markup=markup, parse_mode="Markdown")
            bot.register_next_step_handler(msg, lambda m: process_binance_screenshot(m, method, taka))

    except Exception as e:
        print(f"❌ Deposit Amount Error: {e}")

def process_binance_screenshot(message, method, taka):
    """Binance স্ক্রিনশট প্রসেস করুন এবং ব্যালেন্স আপডেট করুন"""
    try:
        if message.photo:
            file_info = bot.get_file(message.photo[-1].file_id)
            usd_amount = taka  # Binance ইতিমধ্যে USD তে

            conn = get_db()
            if not conn:
                safe_send(message.chat.id, "❌ ডাটাবেজ ত্রুটি!")
                return

            cursor = conn.cursor()

            # ডিপোজিট রেকর্ড সংরক্ষণ
            cursor.execute("""
                INSERT INTO deposits (user_id, method, usd_amount, photo_file_id, status, created_at)
                VALUES (%s, %s, %s, %s, 'pending', %s)
            """, (message.chat.id, method, usd_amount, file_info.file_id, datetime.now()))

            # ব্যালেন্স আপডেট
            cursor.execute("""
                UPDATE users 
                SET balance = balance + %s 
                WHERE user_id = %s
            """, (usd_amount, message.chat.id))

            conn.commit()

            # ইউজার বার্তা
            safe_send(message.chat.id, 
                f"✅ Binance ডিপোজিট সাবমিট হয়েছে!\n\n"
                f"💵 {usd_amount} USD\n"
                f"⏳ যাচাইকরণ চলছে...")

            # এডমিন নোটিফিকেশন
            send_admin_notification(f"🆕 Binance ডিপোজিট | ইউজার: {message.chat.id} | {usd_amount} USD")

            user_dashboard(message.chat.id)
            cursor.close()
            conn.close()
        else:
            msg = bot.send_message(message.chat.id, "❌ শুধু ছবি/স্ক্রিনশট পাঠান:")
            bot.register_next_step_handler(msg, lambda m: process_binance_screenshot(m, method, taka))

    except Exception as e:
        print(f"❌ Binance Error: {e}")

def process_transaction_id(message, method, taka):
    """Transaction ID প্রসেস করুন এবং স্ক্রিনশট চাইন"""
    try:
        user_id = message.from_user.id
        chat_id = message.chat.id

        # Cancel flag চেক
        if check_cancel_flag(user_id):
            reset_cancel_flag(user_id)
            return bot.send_message(chat_id, "❌ অপারেশন বাতিল করা হয়েছে।")

        txid = message.text.strip()

        if not txid:
            msg = bot.send_message(chat_id, "❌ Transaction ID খালি থাকতে পারে না। আবার চেষ্টা করুন:")
            bot.register_next_step_handler(msg, lambda m: process_transaction_id(m, method, taka))
            return

        # এখন স্ক্রিনশট চান
        msg = bot.send_message(chat_id, "📸 এবার পেমেন্টের স্ক্রিনশট পাঠান:")
        bot.register_next_step_handler(msg, lambda m: process_deposit_screenshot(m, method, taka, txid))

    except Exception as e:
        print(f"❌ Transaction ID Error: {e}")

def process_deposit_screenshot(message, method, taka, txid):
    """Screenshot প্রসেস করুন এবং ডাটাবেজে সেভ করুন"""
    try:
        user_id = message.from_user.id
        chat_id = message.chat.id

        # Cancel flag চেক
        if check_cancel_flag(user_id):
            reset_cancel_flag(user_id)
            return bot.send_message(chat_id, "❌ অপারেশন বাতিল করা হয়েছে।")

        if message.content_type == 'photo':
            photo_id = message.photo[-1].file_id
            deposit_id = generate_deposit_id()

            # USD রূপান্তর - সঠিক
            usd_amount = taka_to_usd(taka)

            conn = get_db()
            if not conn:
                return bot.send_message(chat_id, "❌ ডাটাবেজ সংযোগ ব্যর্থ!")

            cursor = conn.cursor()

            # ��িপোজিট সেভ করুন
            cursor.execute("""
                INSERT INTO deposits (deposit_id, user_id, amount, method, txid, photo_file_id, status)
                VALUES (%s, %s, %s, %s, %s, %s, 'pending')
            """, (deposit_id, chat_id, taka, method, txid, photo_id))

            conn.commit()
            cursor.close()
            conn.close()

            # ইউজার কনফার্মেশন - সঠিক format
            user_confirm = (
                f"✅ **ডিপোজিট সাবমিট হয়েছে!**\n\n"
                f"🆔 Deposit ID: `{deposit_id}`\n"
                f"💰 Amount: `{taka}` TAKA\n"
                f"💵 USD: `{usd_amount}` USD\n"
                f"💳 Method: `{method}`\n"
                f"🔑 TxID: `{txid}`\n"
                f"⏳ Status: **PENDING** (যাচাইকরণ চলছে)\n\n"
                f"✅ অ্যাডমিন এপ্রুভ করলে ব্যালেন্সে যোগ হবে"
            )
            bot.send_message(chat_id, user_confirm, parse_mode="Markdown")

            # এডমিনদের কাছে পাঠান
            admin_caption = (
                f"💰 **নতুন ডিপোজিট রিকোয়েস্ট**\n\n"
                f"🆔 Deposit ID: `{deposit_id}`\n"
                f"👤 User ID: `{chat_id}`\n"
                f"💰 Amount: `{taka}` TAKA\n"
                f"💵 USD: `{usd_amount}` USD\n"
                f"💳 Method: `{method}`\n"
                f"🔑 TxID: `{txid}`\n"
                f"⏳ Status: **PENDING**"
            )

            markup = types.InlineKeyboardMarkup()
            markup.add(
                types.InlineKeyboardButton("✅ Accept", callback_data=f"dep_acc_{deposit_id}_{chat_id}_{taka}"),
                types.InlineKeyboardButton("❌ Reject", callback_data=f"dep_rej_{deposit_id}_{chat_id}")
            )

            conn = get_db()
            if conn:
                cursor = conn.cursor()
                cursor.execute("SELECT user_id FROM admins")
                admin_list = cursor.fetchall()

                if admin_list:
                    for admin in admin_list:
                        try:
                            bot.send_photo(admin[0], photo_id, caption=admin_caption, reply_markup=markup, parse_mode="Markdown")
                        except:
                            pass
                else:
                    try:
                        bot.send_photo(OWNER_ID, photo_id, caption=admin_caption, reply_markup=markup, parse_mode="Markdown")
                    except:
                        pass

                cursor.close()
                conn.close()

        else:
            msg = bot.send_message(chat_id, "❌ শুধু ছবি পাঠান:")
            bot.register_next_step_handler(msg, lambda m: process_deposit_screenshot(m, method, taka, txid))

    except Exception as e:
        print(f"❌ Screenshot Error: {e}")
        if 'chat_id' in locals():
            bot.send_message(chat_id, f"❌ Error: {str(e)}")
        else:
            bot.send_message(message.chat.id, f"❌ Error: {str(e)}")

def save_package_data(message, srv_id):
    """প্যাকেজ সেভ করুন"""
    try:
        text = message.text.split('-')
        if len(text) != 2:
            msg = bot.send_message(message.chat.id, "❌ ফরম্যাট: নাম - দাম")
            bot.register_next_step_handler(msg, lambda m: save_package_data(m, srv_id))
            return

        name = text[0].strip()
        price = float(text[1].strip())

        conn = get_db()
        if not conn:
            return bot.send_message(message.chat.id, "❌ ডাটাবেজ সংযোগ ব্যর্থ!")

        cursor = conn.cursor()
        cursor.execute("INSERT INTO packages (provider_id, pkg_name, price) VALUES (%s, %s, %s)", (srv_id, name, price))
        conn.commit()
        cursor.close()
        conn.close()

        bot.send_message(message.chat.id, "✅ প্যাকেজ তৈরি হয়েছে!")
    except Exception as e:
        print(f"❌ Save Package Error: {e}")
        bot.send_message(message.chat.id, f"❌ ভুল: {str(e)}")

def process_bulk_save(message, srv_id, pkg_id):
    """বাল্ক প্রক্সি সেভ করুন"""
    try:
        proxies = message.text.strip().split('\n')
        if not proxies:
            msg = bot.send_message(message.chat.id, "❌ প্রক্সি লিস্ট দিন:")
            bot.register_next_step_handler(msg, lambda m: process_bulk_save(m, srv_id, pkg_id))
            return

        conn = get_db()
        if not conn:
            return bot.send_message(message.chat.id, "❌ ডাটাবেজ সংযোগ ব্যর্থ!")

        cursor = conn.cursor()
        added = 0

        for proxy in proxies:
            proxy = proxy.strip()
            if proxy:
                try:
                    cursor.execute("INSERT INTO proxies (provider_id, pkg_id, proxy_data, is_sold) VALUES (%s, %s, %s, FALSE)", (srv_id, pkg_id, proxy))
                    added += 1
                except:
                    pass

        conn.commit()
        cursor.close()
        conn.close()

        bot.send_message(message.chat.id, f"✅ {added} টি প্রক্সি যোগ হয়েছে!")
    except Exception as e:
        print(f"❌ Bulk Save Error: {e}")
        bot.send_message(message.chat.id, f"❌ ভুল: {str(e)}")

def save_proxy_format(message, srv_id):
    """প্রক্সি ফরম্যাট সেভ করুন"""
    try:
        format_text = message.text
        conn = get_db()
        if not conn:
            return bot.send_message(message.chat.id, "❌ ডাটাবেজ সংযোগ ব্যর্থ!")

        cursor = conn.cursor()
        cursor.execute("UPDATE proxy_list SET proxy_format = %s WHERE id = %s", (format_text, srv_id))
        conn.commit()
        cursor.close()
        conn.close()

        bot.send_message(message.chat.id, "✅ ফরম্যাট সেভ হয়েছে!")
    except Exception as e:
        print(f"❌ Save Format Error: {e}")
        bot.send_message(message.chat.id, f"❌ ভুল হয়েছে: {str(e)}")

# --- [START COMMAND] ---
@bot.message_handler(commands=['start'])
def start(message):
    """স্টার্ট কমান্ড"""
    try:
        chat_id = message.chat.id
        text = message.text.split()

        conn = get_db()
        if not conn:
            return safe_send(chat_id, "❌ ডাটাবেজ সংযোগ ব্যর্থ!")

        cursor = conn.cursor()

        cursor.execute("SELECT 1 FROM users WHERE user_id = %s", (chat_id,))
        user = cursor.fetchone()

        if not user:
            referred_by = None

            if len(text) > 1 and text[1].isdigit():
                ref_id = int(text[1])
                if ref_id != chat_id:
                    cursor.execute("SELECT 1 FROM users WHERE user_id = %s", (ref_id,))
                    if cursor.fetchone():
                        referred_by = ref_id

            cursor.execute(
                "INSERT INTO users (user_id, username, balance, referred_by) VALUES (%s, %s, 0, %s)",
                (chat_id, message.from_user.username, referred_by)
            )
            conn.commit()

            if referred_by:
                safe_send(referred_by, "🎉 আপনার রেফার লিঙ্কে নতুন মেম্বার যোগ হয়েছে!")

        cursor.close()
        conn.close()

        # Enhanced welcome message
        welcome_msg = """👋 Welcome!

🎯 Our Services:
🫂 Cheapest GB Proxy in the market 💯
✅ Trusted Seller
🤖 Proxy Checker Bot
💥 24/7 Support

━━━━━━━━━━━━━━━━━━
✅ Your account is active.
Start from the menu below! 👇"""

        safe_send(chat_id, welcome_msg)
        user_dashboard(chat_id)

    except Exception as e:
        print(f"❌ Start Error: {e}")

# ========== এডমিন সিস্টেম ==========

def send_admin_notification(message_text):
    """এডমিনদের নোটিফিকেশন পাঠান"""
    try:
        # আপনার এডমিন আইডি গুলো এখানে লিখুন
        admin_ids = [123456789, 987654321]  # এগুলো পরিবর্তন করুন

        for admin_id in admin_ids:
            try:
                bot.send_message(admin_id, message_text, parse_mode="Markdown")
            except:
                pass
    except Exception as e:
        print(f"❌ Admin Notification Error: {e}")

@bot.message_handler(func=lambda m: True)
def main_logic(message):
    """সব বাকি মেসেজ হ্যান্ডেল করুন"""
    try:
        user_id = message.from_user.id

        # নতুন অপারেশনের আগে flag রিসেট করুন
        reset_cancel_flag(user_id)

        # চ্যানেল চেক
        if not is_subscribed(user_id):
            return bot.send_message(message.chat.id, f"❌ চ্যানেলে জয়েন করুন: {CHANNEL_ID}")

        text = message.text

        # Buy Proxy
        if text == '🛒 Buy Proxy':
            user_buy_init(message)

        # Balance
        elif text == '💰 Balance':
            show_balance(message)

        # Deposit
        elif text == '💳 Deposit':
            deposit_method(message)

        # Withdrawal
        elif text == '💸 Withdrawal':
            withdrawal_init(message)

        # Referral
        elif text == '👥 Referral':
            show_referral(message)

        # Support
        elif text == '🎧 Support':
            show_support(message)

        # Admin Panel
        elif text == '⚙️ Admin Panel' and is_admin(user_id):
            admin_dashboard(message.chat.id)

        # Back to User Panel
        elif text == '🔙 Back to User Panel':
            user_dashboard(message.chat.id)

    except Exception as e:
        print(f"❌ Main Logic Error: {e}")

# ---------------------------------------------------------
# বট রান করার কমান্ড (সবার নিচে থাকবে)
# ---------------------------------------------------------
print("🚀 Bot is running with Line-by-Line Buttons...")
bot.polling(none_stop=True)

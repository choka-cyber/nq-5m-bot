import os
import yfinance as yf
import pandas as pd
import requests

BOT_TOKEN = os.environ.get("TELEGRAM_TOKEN")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")
STATE_FILE = "last_signal.txt"

def send_telegram(message: str):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = {"chat_id": CHAT_ID, "text": message}
    r = requests.post(url, json=payload, timeout=15)
    r.raise_for_status()

def get_last_sent():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return f.read().strip()
    return ""

def save_last_sent(ts: str):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        f.write(ts)

def main():
    df = yf.download("NQ=F", period="5d", interval="5m", auto_adjust=True, progress=False)
    if df.empty:
        print("لم تصل بيانات من Yahoo Finance.")
        return

    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    df = df[['Open', 'High', 'Low', 'Close', 'Volume']].dropna().copy()
    df.index = pd.to_datetime(df.index, utc=True)

    df['range'] = df['High'] - df['Low']
    df['avg_range'] = df['range'].rolling(20).mean()
    df['hour_utc'] = df.index.hour

    if len(df) < 25:
        print("بيانات غير كافية للحساب.")
        return

    quiet = df.iloc[-3]
    breakout = df.iloc[-2]
    candle_time = breakout.name.strftime("%Y-%m-%d %H:%M UTC")

    if candle_time == get_last_sent():
        print(f"تم فحص هذه الشمعة مسبقاً: {candle_time}")
        return

    in_us = (13 <= breakout['hour_utc'] <= 19)
    is_quiet = pd.notna(quiet['avg_range']) and (quiet['range'] < 0.5 * quiet['avg_range'])

    signal = None
    if in_us and is_quiet:
        if breakout['High'] > quiet['High'] and breakout['Close'] > quiet['High']:
            signal = "BUY (اختراق صعودي بعد هدوء - 5m)"
        elif breakout['Low'] < quiet['Low'] and breakout['Close'] < quiet['Low']:
            signal = "SELL (كسر هبوطي بعد هدوء - 5m)"

    if signal:
        msg = (
            f"🚨 فرصة NQ (5m)\n"
            f"الإشارة: {signal}\n"
            f"الوقت: {candle_time}\n"
            f"إغلاق الاختراق: {breakout['Close']:.2f}\n"
            f"نطاق الهدوء: {quiet['Low']:.2f} - {quiet['High']:.2f}"
        )
        send_telegram(msg)
        save_last_sent(candle_time)
        print("تم إرسال التنبيه:", candle_time)
    else:
        print(f"لا توجد إشارة في الشمعة {candle_time}")

if __name__ == "__main__":
    main()

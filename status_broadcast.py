"""
إعلانات حالة البوت للمستخدمين:
- عند الإيقاف المنظّم (CTRL+C أو خطأ) -> رسالة "البوت في صيانة".
- عند التشغيل -> رسالة "البوت متاح" لنفس الأشخاص اللي وصلتهم رسالة الصيانة فقط (مفيش إزعاج).
ملاحظة: لو الموبايل اتقفل فجأة أو أندرويد قتل التطبيق، البوت ما يقدرش يبعت أي رسالة وقتها.
"""
import asyncio
import json
import logging
from typing import List

from config import Config

logger = logging.getLogger(__name__)

PENDING_FILE = Config.DATA_DIR / "maintenance_pending.json"

MAINTENANCE_TEXT = (
    "🛠️ البوت في صيانة دلوقتي\n"
    "━━━━━━━━━━━━━━━━━━━━\n"
    "بنجهّز شوية تحسينات عشان نخدمك بشكل أفضل وأسرع.\n"
    "هنرجع في أقرب وقت، وهنبلّغك أول ما البوت يفتح تاني. 🤍\n\n"
    "شكرًا لصبرك وتفهّمك 🌟"
)

AVAILABLE_TEXT = (
    "✅ البوت متاح حاليًا!\n"
    "━━━━━━━━━━━━━━━━━━━━\n"
    "نسعى دائمًا لخدمتك وراحتك، ويسعدنا إنك معانا. 🚀\n\n"
    "اكتب /start وابدأ من جديد 💎"
)


def _active_user_ids(days: int = 7, limit: int = 300) -> List[int]:
    """المستخدمين اللي استخدموا البوت في آخر أيام (عشان منزعجش حد قديم)"""
    try:
        from solver.answers_db import answers_db
        with answers_db._get_connection() as conn:
            rows = conn.execute(
                "SELECT user_id FROM bot_users WHERE updated_at >= datetime('now', ?) ORDER BY updated_at DESC LIMIT ?",
                (f"-{int(days)} days", int(limit)),
            ).fetchall()
        return [int(r["user_id"]) for r in rows]
    except Exception as e:
        logger.warning(f"تعذر قراءة المستخدمين لإعلان الحالة: {e}")
        return []


async def _send_all(bot, ids: List[int], text: str) -> List[int]:
    sent: List[int] = []
    for uid in ids:
        try:
            await bot.send_message(chat_id=uid, text=text, parse_mode=None)
            sent.append(uid)
        except Exception:
            pass  # مستخدم حظر البوت أو مفيش محادثة
        await asyncio.sleep(0.06)  # أقل من حد تليجرام (30 رسالة/ثانية)
    return sent


async def announce_maintenance(bot) -> None:
    """يُستدعى عند إيقاف البوت"""
    if not Config.BROADCAST_STATUS:
        return
    if PENDING_FILE.exists():
        return  # فيه صيانة معلنة قبل كده ولسه ما اتفتحش، منكررش الرسالة
    ids = _active_user_ids()
    if not ids:
        return
    sent = await _send_all(bot, ids, MAINTENANCE_TEXT)
    if sent:
        try:
            PENDING_FILE.write_text(json.dumps(sent), encoding="utf-8")
        except Exception as e:
            logger.warning(f"تعذر حفظ قائمة إعلان الصيانة: {e}")
    logger.info(f"تم إرسال إعلان الصيانة إلى {len(sent)} مستخدم.")


async def announce_available(bot) -> None:
    """يُستدعى عند تشغيل البوت: يبلّغ فقط اللي وصلتهم رسالة الصيانة"""
    if not Config.BROADCAST_STATUS or not PENDING_FILE.exists():
        return
    try:
        ids = [int(x) for x in json.loads(PENDING_FILE.read_text(encoding="utf-8"))]
    except Exception:
        ids = []
    try:
        PENDING_FILE.unlink()  # نمسحه قبل الإرسال لمنع التكرار لو حصل خطأ
    except Exception:
        pass
    if ids:
        sent = await _send_all(bot, ids, AVAILABLE_TEXT)
        logger.info(f"تم إرسال إعلان الإتاحة إلى {len(sent)} مستخدم.")

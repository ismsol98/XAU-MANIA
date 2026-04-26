"""
XAU MANIA - Economic Calendar & News Monitor
Fetches ForexFactory JSON for USD news.
Handles Morning Briefing (06.00 WIB), Alerts, and Post-News Insights with combined LLM analysis.
"""

import asyncio
import requests
import datetime
from typing import Optional, List, Dict, Any
from utils.logger import setup_logger
from notification.telegram_notif import send_telegram_message
from data.fetcher import fetch_current_price
from ai_learning.brain import _call_llm

logger = setup_logger("data.news_monitor")

FF_URL = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"

class NewsMonitor:
    def __init__(self):
        self.running = False
        self.cached_events = []
        self.last_fetch = None
        self.notified_morning = None  # Date string (WIB) of last morning briefing
        self.notified_pre = set()     # Set of event_ids notified pre-news
        self.notified_post = set()    # Set of event_ids notified post-news

    def fetch_news(self):
        try:
            logger.info("Fetching economic calendar from ForexFactory...")
            resp = requests.get(FF_URL, timeout=10)
            if resp.status_code == 200:
                events = resp.json()
                
                usd_news = []
                for e in events:
                    if e.get("country") == "USD":
                        date_str = e.get("date")
                        if date_str:
                            try:
                                dt = datetime.datetime.fromisoformat(date_str).astimezone(datetime.timezone.utc)
                                e["dt"] = dt
                                usd_news.append(e)
                            except ValueError:
                                pass
                
                self.cached_events = sorted(usd_news, key=lambda x: x["dt"])
                self.last_fetch = datetime.datetime.utcnow()
                logger.info(f"Fetched {len(self.cached_events)} USD news events")
        except Exception as e:
            logger.error(f"News fetch error: {e}")

    async def start(self):
        self.running = True
        logger.info("News Monitor STARTED")
        self.fetch_news()
        
        while self.running:
            try:
                await self._check_schedule()
            except Exception as e:
                logger.error(f"News monitor error: {e}")
            await asyncio.sleep(60)  # Check every minute

    async def stop(self):
        self.running = False
        logger.info("News Monitor STOPPED")
        
    async def _check_schedule(self):
        now_utc = datetime.datetime.now(datetime.timezone.utc)
        wib_tz = datetime.timezone(datetime.timedelta(hours=7))
        now_wib = now_utc.astimezone(wib_tz)
        today_wib_str = now_wib.strftime("%Y-%m-%d")
        
        # Refetch periodically or if empty
        if not self.cached_events or (self.last_fetch and (datetime.datetime.utcnow() - self.last_fetch).total_seconds() > 3600):
            self.fetch_news()
            
        today_events = [e for e in self.cached_events if e["dt"].astimezone(wib_tz).strftime("%Y-%m-%d") == today_wib_str]
        
        # 1. Morning Briefing at 06.00 WIB
        if self.notified_morning != today_wib_str and now_wib.hour >= 6:
            self._send_morning_briefing(today_events)
            self.notified_morning = today_wib_str
            
        # 2. Pre-news Alerts & Post-news analysis grouping
        ready_for_analysis = []
        
        for e in self.cached_events:
            title = e["title"]
            impact = e["impact"]
            event_time = e["dt"]
            event_id = f"{title}_{event_time.isoformat()}"
            
            diff_minutes = (event_time - now_utc).total_seconds() / 60.0
            
            # PRE-NEWS ALERT (30 mins before) - Only for High/Medium impact
            if impact in ["High", "Medium"] and 0 <= diff_minutes <= 30 and event_id not in self.notified_pre:
                self._send_pre_alert(e)
                self.notified_pre.add(event_id)
                
            # POST-NEWS: If time has passed and we have actual data, and haven't notified
            # Check up to 60 mins past the event
            if impact in ["High", "Medium"] and -60 <= diff_minutes <= 0 and event_id not in self.notified_post:
                # Need to verify if 'actual' is populated. Sometimes it takes a few minutes.
                # If not populated in cache, we will refetch in the loop above periodically.
                if e.get("actual"):
                    ready_for_analysis.append(e)

        # Process combined analysis for events released at the exact same time
        if ready_for_analysis:
            # Group by exact time
            grouped = {}
            for e in ready_for_analysis:
                t = e["dt"].isoformat()
                if t not in grouped:
                    grouped[t] = []
                grouped[t].append(e)
                
            for t_iso, events in grouped.items():
                await self._send_combined_insight(events)
                for e in events:
                    self.notified_post.add(f"{e['title']}_{e['dt'].isoformat()}")

    def _format_table(self, events: List[Dict]) -> str:
        """Create a beautiful text-based table suitable for mobile Telegram."""
        if not events: return ""
        res = "<code>"
        res += "Berita".ljust(22) + " | Act | Frc | Prv \n"
        res += "-"*40 + "\n"
        for e in events:
            title = (e['title'][:19] + "..") if len(e['title']) > 21 else e['title'].ljust(21)
            act = str(e.get('actual', '-')).rjust(4)
            frc = str(e.get('forecast', '-')).rjust(4)
            prv = str(e.get('previous', '-')).rjust(4)
            res += f"{title} | {act}| {frc}| {prv}\n"
        res += "</code>"
        return res

    def _send_morning_briefing(self, today_events):
        high = [e for e in today_events if e["impact"] == "High"]
        med = [e for e in today_events if e["impact"] == "Medium"]
        low = [e for e in today_events if e["impact"] == "Low"]
        
        if not high and not med and not low:
            msg = "🌅 <b>Daily Economic Briefing (USD)</b>\n━━━━━━━━━━━━━━━━━━━━━━\n\nTidak ada rilis berita USD yang signifikan hari ini."
            send_telegram_message(msg)
            return 
            
        wib_tz = datetime.timezone(datetime.timedelta(hours=7))
        msg = "🌅 <b>Daily Economic Briefing (USD)</b>\n━━━━━━━━━━━━━━━━━━━━━━\n\n"
        
        if high:
            msg += "🚨 <b>HIGH IMPACT (Merah)</b>\n"
            for e in high:
                time_str = e["dt"].astimezone(wib_tz).strftime("%H:%M WIB")
                msg += f"• <b>{time_str}</b>: {e['title']}\n"
            msg += self._format_table(high) + "\n\n"
            
        if med:
            msg += "⚠️ <b>MEDIUM IMPACT (Oranye)</b>\n"
            for e in med:
                time_str = e["dt"].astimezone(wib_tz).strftime("%H:%M WIB")
                msg += f"• <b>{time_str}</b>: {e['title']}\n"
            msg += self._format_table(med) + "\n\n"
            
        if low:
            msg += "ℹ️ <b>LOW IMPACT (Kuning)</b>\n"
            msg += f"Terdapat {len(low)} berita ringan rilis hari ini.\n\n"
            
        msg += "<i>⚠️ XAU/USD sangat volatile saat rilis berita. Selalu gunakan stop loss!</i>"
        send_telegram_message(msg)

    def _send_pre_alert(self, event):
        forecast = event.get("forecast", "-")
        previous = event.get("previous", "-")
        wib_tz = datetime.timezone(datetime.timedelta(hours=7))
        time_str = event["dt"].astimezone(wib_tz).strftime("%H:%M WIB")
        impact_icon = "🚨 (High)" if event["impact"] == "High" else "⚠️ (Medium)"
        
        msg = (
            f"⏳ <b>PRE-NEWS ALERT</b> {impact_icon}\n"
            f"━━━━━━━━━━━━━━━━━━━━━━\n\n"
            f"Rilis dalam ~30 Menit (Jam {time_str}):\n"
            f"📰 <b>{event['title']}</b>\n\n"
            f"📊 <b>Forecast:</b> {forecast}\n"
            f"📉 <b>Previous:</b> {previous}\n\n"
            f"<i>Bersiap untuk volatilitas harga.</i>"
        )
        send_telegram_message(msg)
        
    async def _send_combined_insight(self, events: List[Dict]):
        if not events: return
        
        loop = asyncio.get_event_loop()
        xau_price = await loop.run_in_executor(None, fetch_current_price)
        
        # Build prompt
        news_desc = ""
        for e in events:
            news_desc += f"- {e['title']} | Actual: {e.get('actual','-')} | Forecast: {e.get('forecast','-')} | Previous: {e.get('previous','-')}\n"
            
        prompt = f"""
Beberapa berita USD baru saja rilis bersamaan:
{news_desc}

Harga Emas (XAU/USD) saat ini: ${xau_price if xau_price else 'N/A'}.

Berikan analisis komprehensif tapi singkat (1-2 paragraf) dalam bahasa Indonesia.
Bagaimana data actual ini secara kolektif mempengaruhi dolar AS dan harga emas (XAUUSD)?
Apakah datanya mix (saling bertolak belakang) atau searah?
Gunakan gaya bahasa santai ala trader pro.
"""
        insight = await loop.run_in_executor(None, _call_llm, prompt, "You are an elite gold trading AI analyst.", None)
        if not insight:
            insight = "Analisis AI sedang tidak tersedia."
            
        msg = (
            f"📰 <b>HASIL RILIS BERITA & ANALISIS</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━━━\n\n"
        )
        msg += self._format_table(events) + "\n"
        msg += f"🤖 <b>AI Market Insight:</b>\n"
        msg += f"<i>{insight}</i>"
        
        send_telegram_message(msg)

    def get_today_news_summary(self) -> str:
        """Returns a formatted string of today's news for the Telegram /news command."""
        if not self.cached_events:
            self.fetch_news()
            
        wib_tz = datetime.timezone(datetime.timedelta(hours=7))
        now_wib = datetime.datetime.now(datetime.timezone.utc).astimezone(wib_tz)
        today_wib_str = now_wib.strftime("%Y-%m-%d")
        
        today_events = [e for e in self.cached_events if e["dt"].astimezone(wib_tz).strftime("%Y-%m-%d") == today_wib_str]
        
        if not today_events:
            return "📭 Tidak ada jadwal rilis berita ekonomi USD hari ini."
            
        high = [e for e in today_events if e["impact"] == "High"]
        med = [e for e in today_events if e["impact"] == "Medium"]
        low = [e for e in today_events if e["impact"] == "Low"]
        
        msg = "📰 <b>Jadwal Berita Ekonomi USD Hari Ini</b>\n━━━━━━━━━━━━━━━━━━━━━━\n\n"
        
        if high:
            msg += "🚨 <b>HIGH IMPACT (Merah)</b>\n"
            for e in high:
                time_str = e["dt"].astimezone(wib_tz).strftime("%H:%M WIB")
                msg += f"• <b>{time_str}</b>: {e['title']}\n"
            msg += self._format_table(high) + "\n\n"
            
        if med:
            msg += "⚠️ <b>MEDIUM IMPACT (Oranye)</b>\n"
            for e in med:
                time_str = e["dt"].astimezone(wib_tz).strftime("%H:%M WIB")
                msg += f"• <b>{time_str}</b>: {e['title']}\n"
            msg += self._format_table(med) + "\n\n"
            
        if low:
            msg += "ℹ️ <b>LOW IMPACT (Kuning)</b>\n"
            msg += f"Terdapat {len(low)} berita ringan (Low Impact).\n"
                
        return msg
        
    def get_context_for_ai(self) -> str:
        """Provides a string representation of recent/upcoming news for the LLM context."""
        if not self.cached_events:
            return "Tidak ada data berita saat ini."
            
        now = datetime.datetime.now(datetime.timezone.utc)
        recent_and_upcoming = [e for e in self.cached_events if abs((e["dt"] - now).total_seconds()) < 86400 * 2] # +/- 2 days
        
        if not recent_and_upcoming:
            return "Tidak ada berita penting dalam 2 hari ini."
            
        wib_tz = datetime.timezone(datetime.timedelta(hours=7))
        context = "Berita Ekonomi USD (ForexFactory):\n"
        for e in recent_and_upcoming:
            t_wib = e["dt"].astimezone(wib_tz).strftime("%Y-%m-%d %H:%M WIB")
            context += f"- {t_wib} | {e['impact']} | {e['title']} | Act: {e.get('actual','-')} | Frc: {e.get('forecast','-')} | Prv: {e.get('previous','-')}\n"
            
        return context

# Global instance
news_monitor = NewsMonitor()

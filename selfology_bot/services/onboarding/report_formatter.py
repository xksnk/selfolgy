"""
Report Formatter Mixin — форматирование и рендеринг отчётов сессий онбординга
Генерирует Markdown, Telegram-дайджест и сохраняет файлы отчётов
"""

import json
import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)


class ReportFormatterMixin:
    """Миксин для форматирования и сохранения отчётов сессий"""

    async def save_report_files(
        self,
        report: Dict[str, Any],
        user_id: int,
        session_id: int
    ) -> Dict[str, str]:
        """
        Сохраняет отчёт в JSON и Markdown файлы

        Returns:
            Dict с путями к файлам
        """
        # Создаём директорию пользователя
        user_dir = self.reports_dir / str(user_id)
        user_dir.mkdir(parents=True, exist_ok=True)

        # Сохраняем JSON
        json_path = user_dir / f"session_{session_id}.json"
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)

        # Сохраняем Markdown
        md_path = user_dir / f"session_{session_id}.md"
        markdown_content = self._format_markdown(report)
        with open(md_path, "w", encoding="utf-8") as f:
            f.write(markdown_content)

        logger.info(f"Отчёт сессии {session_id} сохранён: JSON + Markdown")

        return {
            "json": str(json_path),
            "markdown": str(md_path)
        }

    def _format_markdown(self, report: Dict[str, Any]) -> str:
        """Форматирует отчёт в человекочитаемый Markdown"""
        md = []

        # Заголовок
        session_info = report["session_info"]
        md.append(f"# 📊 Session Report #{session_info['session_id']}")
        md.append(f"**User:** {session_info['user_id']}")
        md.append(f"**Status:** {session_info['status']}")
        md.append(f"**Completed:** {session_info['completed_at']}")
        md.append("")

        # Участие
        part = report["participation"]
        md.append("## 👤 Participation")
        md.append(f"- Questions asked: {part['questions_asked']}")
        md.append(f"- Answered: {part['questions_answered']} ({part['answer_rate']}%)")
        md.append(f"- Skipped: {part['questions_skipped']}")
        md.append(f"- Avg answer length: {part['avg_answer_length']} chars")
        md.append(f"- Completion: {part['completion_percentage']}%")
        md.append("")

        # Производительность роутера
        router = report["router_performance"]
        md.append("## 🎯 Router Performance")
        md.append(f"**Strategies used:**")
        for strategy, count in router["strategies_used"].items():
            md.append(f"- {strategy}: {count}")
        md.append(f"- Fallbacks: {router['fallback_count']}")
        md.append(f"- Flagged filtered: {router['flagged_questions_filtered']}")
        md.append("")

        # Анализ по доменам
        domains = report["domain_analysis"]
        md.append("## 🗺️ Domain Coverage")
        md.append(f"**Covered:** {domains['domains_covered']} domains")
        md.append(f"**Most engaged:** {domains['most_engaged_domain']}")
        md.append(f"**Most emotional:** {domains['most_emotional_domain']}")
        md.append("")

        # Особые моменты (прорывы, кризисы)
        special = report["special_moments"]
        if special["total_special_moments"] > 0:
            md.append("## ✨ Special Moments")
            md.append(f"- Breakthroughs: {len(special['breakthroughs'])}")
            md.append(f"- Crisis points: {len(special['crisis_points'])}")
            md.append("")

        # Инсайты и рекомендации
        insights = report["insights"]
        md.append("## 💡 Insights")
        if insights["strengths"]:
            md.append("**Strengths:**")
            for strength in insights["strengths"]:
                md.append(f"- {strength}")
        if insights["recommended_domains"]:
            md.append(f"**Recommended domains:** {', '.join(insights['recommended_domains'])}")
        md.append(f"**Recommended depth:** {insights['recommended_depth']}")
        md.append("")

        return "\n".join(md)

    def format_telegram_digest(self, report: Dict[str, Any]) -> str:
        """Форматирует краткий дайджест для Telegram уведомления"""
        part = report["participation"]
        domains = report["domain_analysis"]
        special = report["special_moments"]

        digest = [
            "🎉 <b>Сессия онбординга завершена!</b>\n",
            f"📊 <b>Участие:</b> {part['questions_answered']}/{part['questions_asked']} ответов ({part['answer_rate']}%)",
            f"🗺️ <b>Домены:</b> исследовано {domains['domains_covered']}, лучший — {domains['most_engaged_domain']}",
        ]

        if special["total_special_moments"] > 0:
            digest.append(f"✨ <b>Особые моменты:</b> {len(special['breakthroughs'])} прорывов, {len(special['crisis_points'])} кризисов")

        engagement = report["engagement_trends"]
        digest.append(f"📈 <b>Вовлеченность:</b> {engagement['avg_quality_score']:.1f}/1.0 ({engagement['quality_trend']})")

        return "\n".join(digest)


from utils.language import message

from utils.branding import BORDER, CONTROL, HOVER, MUTED
"""Public-source research controls, using the existing results and case workspace."""
import asyncio

from gui.widgets.common import ctk
from osint.intelligence import RESEARCH_MODES, normalize_target, research_public


def mode_labels():
    english = {
        'history': 'Website history',
        'brand': 'Brand and impersonation candidates',
        'organization': 'Organization footprint',
        'mentions': 'Public mentions',
    }
    return {kind: message(english[kind], label) for kind, label in RESEARCH_MODES.items()}


def timeline_date_labels():
    return {
        'archive': message('Archive capture', 'Arşiv kaydı'),
        'certificate': message('Certificate record', 'Sertifika kaydı'),
        'published': message('Publication date', 'Yayın tarihi'),
        'source': message('Source date', 'Kaynak tarihi'),
        'collected': message('Collection time', 'Toplama zamanı'),
    }


class IntelligenceTabMixin:
    def setup_intelligence_controls(self, parent):
        row = ctk.CTkFrame(parent, fg_color='transparent')
        row.grid(row=4, column=0, sticky='ew', padx=16, pady=(0, 7))
        row.grid_columnconfigure(2, weight=1)
        self.intelligence_mode = ctk.CTkOptionMenu(row, values=list(mode_labels().values()), width=235,
                                                   fg_color=CONTROL, button_color=BORDER)
        self.intelligence_mode.grid(row=0, column=0, sticky='w')
        self.btn_intelligence = ctk.CTkButton(row, text=message('Research sources', 'Kaynakları araştır'), width=145,
                                             command=self.start_intelligence_research, fg_color=HOVER)
        self.btn_intelligence.grid(row=0, column=1, padx=10)
        ctk.CTkLabel(row, text=message('Use a domain for the first three modes, or a brand or organization name for mentions.', 'İlk üçü: alan adı · Bahsedilme: marka / kurum adı'),
                     text_color=MUTED, wraplength=320, justify='left').grid(row=0, column=2, sticky='w')

    def start_intelligence_research(self):
        if self.__dict__.get('_scan_active'):
            return
        kind = next(k for k, label in mode_labels().items() if label == self.intelligence_mode.get())
        try:
            target = normalize_target(kind, self.osint_entry.get())
        except ValueError as exc:
            self.print_to_terminal(f'  [!] {exc}')
            return
        self._prepare_scan_context(kind, target)
        self._begin_scan_results(1, mode_labels()[kind])
        self.print_to_terminal(f'  [i] {mode_labels()[kind]}: {target}')
        self.run_in_thread(self.do_intelligence_research, kind, target)

    def do_intelligence_research(self, kind, target):
        try:
            rows = asyncio.run(research_public(kind, target, control=self.__dict__.get('_scan_control'),
                              on_result=lambda row: self.post_ui(self._receive_scan_result, row)))
            self.post_ui(self._complete_scan_results, rows)
            self.print_to_terminal(message('  [i] {mode} complete · {count} sources or findings', '  [i] {mode} tamamlandı · {count} kaynak / bulgu', mode=mode_labels()[kind], count=len(rows)))
        finally:
            self.post_ui(self._release_scan_results)

    def setup_timeline_date_filter(self, parent):
        self.timeline_date_filter = ctk.CTkOptionMenu(
            parent,
            values=[message('All date types', 'Tüm tarih türleri'), *timeline_date_labels().values()],
            width=185, fg_color=CONTROL, button_color=BORDER,
            command=lambda _: self._render_case_timeline(),
        )
        self.timeline_date_filter.pack(anchor='w', pady=(0, 5))

    def _render_case_timeline(self):
        from utils.research import case_timeline
        lines = [message('SOURCE TIMELINE', 'KAYNAKLI ZAMAN ÇİZELGESİ'),
                 message('Publication and archive dates are shown separately from collection time. Matches do not establish ownership.', 'Yayın / arşiv tarihi ile toplama zamanı ayrı gösterilir. Eşleşmeler sahiplik kanıtı değildir.'), '']
        labels = timeline_date_labels()
        filters = self.__dict__.get('timeline_date_filter')
        selected = filters.get() if filters is not None else None
        time_kind = next((key for key, label in labels.items() if label == selected), None)
        for event in case_timeline(self._case, time_kind=time_kind):
            meaning = labels.get(event['time_kind'], event['time_kind'])
            label = (message("News feed", "Haber akışı") if event.get("source_kind") == "news_feed"
                     else message("Source", "Kaynak"))
            detail = (f"{event['time']} · {meaning} · {event['target']}\n"
                      f"  {event['title']}\n  {event.get('url', '')}\n"
                      f"  {label}: {event['source_url']}\n")
            if event.get("publisher_url"):
                detail += message("  Publisher: {url}\n", "  Yayıncı: {url}\n", url=event["publisher_url"])
            detail += message("  Collected: {checked}\n", "  Toplandı: {checked}\n", checked=event["checked_at"])
            lines.append(detail)
        if len(lines) == 3:
            lines.append(message('No observations match this date filter.', 'Bu tarih filtresiyle eşleşen gözlem yok.'))
        self._set_box(self.timeline_box, '\n'.join(lines))

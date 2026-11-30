"""Complete, filterable scan results; rendered only on the Tk main thread."""
from __future__ import annotations

from collections import Counter
from utils.language import message
import json
import tkinter as tk
from tkinter import font as tkfont, ttk
import webbrowser

from gui.widgets.common import ctk
from utils.branding import ACCENT, BORDER, CONTROL, FOREGROUND, HOVER, INK, MUTED, SURFACE
from utils.finding_reviews import search_text
from utils.public_data import public_url
from utils.research import result_key


STATUS_GROUPS = {
    'found': 'Bulundu', 'not_found': 'Bulunamadı',
    'unknown': 'Doğrulanamadı', 'error': 'Doğrulanamadı',
    'not_configured': 'Doğrulanamadı', 'possible': 'Olası',
    'manual': 'Manuel', 'no_public_evidence': 'Kanıt yok',
}
COLORS = {'Bulundu': ACCENT, 'Bulunamadı': MUTED,
          'Doğrulanamadı': '#f2bd70', 'Olası': '#aab3ff',
          'Manuel': MUTED, 'Kanıt yok': MUTED}
CAUSES = {'bot_blocked': 'Otomatik erişim engellendi', 'forbidden': 'Erişim reddedildi',
          'blocked': 'Kaynağa erişim engellendi', 'unsafe_target': 'Herkese açık hedef doğrulanamadı',
          'insufficient_input': 'Marka adı bu araştırma için fazla kısa veya genel',
          'provider_error': 'Kaynak hizmeti hata döndürdü', 'source_unavailable': 'Kaynak kullanılamıyor',
          'response_too_large': 'Yanıt boyutu sınırını aştı', 'cancelled': 'Kullanıcı tarafından durduruldu',
          'rate_limited': 'İstek sınırına ulaşıldı', 'timeout': 'Yanıt süresi aşıldı',
          'parser_mismatch': 'Profil kanıtı doğrulanamadı', 'network_error': 'Bağlantı hatası',
          'redirect_changed': 'Farklı bir adrese yönlendirildi',
          'service_unavailable': 'Hizmet kullanılamıyor'}


CAUSE_LABELS = {
    'bot_blocked': 'Automated access blocked',
    'forbidden': 'Access denied',
    'blocked': 'Source access blocked',
    'unsafe_target': 'Could not verify a public target',
    'insufficient_input': 'Brand name is too short or generic',
    'provider_error': 'Source returned an error',
    'source_unavailable': 'Source unavailable',
    'response_too_large': 'Response exceeded the size limit',
    'cancelled': 'Stopped by the user',
    'rate_limited': 'Rate limit reached',
    'timeout': 'Request timed out',
    'parser_mismatch': 'Could not verify profile evidence',
    'network_error': 'Connection error',
    'redirect_changed': 'Redirected to a different address',
    'service_unavailable': 'Service unavailable',
}

FILTER_GROUPS = ("Tümü", "Bulundu", "Bulunamadı", "Doğrulanamadı", "Olası", "Manuel", "Kanıt yok", "Bilgi")
GROUP_LABELS = {'Bilgi': 'Info', 'Bulunamadı': 'Not found', 'Bulundu': 'Found', 'Doğrulanamadı': 'Unverified', 'Kanıt yok': 'No evidence', 'Manuel': 'Manual', 'Olası': 'Possible', 'Tümü': 'All'}


def group_label(group):
    return message(GROUP_LABELS.get(group, group), group)


def result_row(result: dict) -> dict:
    """Preserve every status, including manual and inconclusive email checks."""
    status = str(result.get('status', 'unknown')).lower()
    cause = str(result.get('unknown_cause') or result.get('diagnostic_cause') or '')
    return {'site': str(result.get('platform') or result.get('service') or message('Domain', 'Alan adı')),
            'group': STATUS_GROUPS.get(status, 'Bilgi'),
            'detail': message(CAUSE_LABELS[cause], CAUSES[cause]) if cause in CAUSES else str(result.get('detail') or status),
            'url': str(result.get('url') or ''), 'status': status}


def filter_rows(rows: list[dict], group: str = 'Tümü', query: str = '') -> list[dict]:
    needle = search_text(query.strip())
    return [row for row in rows if (group == 'Tümü' or row['group'] == group)
            and (not needle or needle in search_text(' '.join(row.values())))]


def public_link(url: str) -> bool:
    return bool(public_url(url))


class ScanResultsMixin:
    def setup_scan_results(self, parent):
        self._result_rows = []
        self._raw_results = []
        self._result_index = {}
        self._scan_active = False
        self._scan_total = 0
        self._results_render_pending = False
        self.result_filter = tk.StringVar(value=group_label('Tümü'))
        self.result_query = tk.StringVar()

        cards = ctk.CTkFrame(parent, fg_color='transparent')
        cards.grid(row=2, column=0, sticky='ew', pady=(8, 8))
        self.result_counts = {}
        metrics = (
            ('Tümü', message('Total checks', 'Toplam kontrol'), FOREGROUND),
            ('Bulundu', 'Bulundu', ACCENT),
            ('Bulunamadı', 'Bulunamadı', MUTED),
            ('Doğrulanamadı', 'Doğrulanamadı', COLORS['Doğrulanamadı']),
        )
        for index, (key, title, color) in enumerate(metrics):
            cards.grid_columnconfigure(index, weight=1, uniform='stats')
            card = ctk.CTkFrame(cards, fg_color=SURFACE, corner_radius=10, border_width=1, border_color=BORDER)
            card.grid(row=0, column=index, sticky='ew',
                      padx=(0 if index == 0 else 4, 0 if index == len(metrics) - 1 else 4))
            number = ctk.CTkLabel(
                card, text='0', height=26, text_color=color, font=ctk.CTkFont(size=20, weight='bold'),
            )
            number.pack(side='left', padx=(11, 7), pady=5)
            ctk.CTkLabel(card, text=group_label(title), text_color=MUTED).pack(side='left', padx=(0, 8))
            self.result_counts[key] = number

        panel = ctk.CTkFrame(parent, fg_color=SURFACE, corner_radius=12, border_width=1, border_color=BORDER)
        panel.grid(row=3, column=0, sticky='nsew')
        panel.grid_columnconfigure(0, weight=1)
        panel.grid_rowconfigure(2, weight=1)
        toolbar = ctk.CTkFrame(panel, fg_color='transparent')
        toolbar.grid(row=0, column=0, sticky='ew', padx=16, pady=(12, 8))
        toolbar.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(toolbar, text=message('Scan results', 'Tarama sonuçları'), font=ctk.CTkFont(size=16, weight='bold'), text_color=FOREGROUND).grid(row=0, column=0, sticky='w')
        self.results_summary = ctk.CTkLabel(toolbar, text='', text_color=MUTED)
        self.results_summary.grid(row=0, column=1, padx=12)
        search = ctk.CTkEntry(toolbar, placeholder_text=message('Search results…', 'Sonuçlarda ara…'), width=180, height=30, fg_color=INK, border_color=BORDER)
        self.result_search = search
        search.grid(row=0, column=2)
        search.bind('<KeyRelease>', lambda event: self._search_results())
        filters = ctk.CTkSegmentedButton(panel, values=[group_label(group) for group in FILTER_GROUPS], variable=self.result_filter,
            command=lambda value: self._render_results(), selected_color=HOVER, selected_hover_color=HOVER, unselected_color=CONTROL, unselected_hover_color=HOVER, fg_color=CONTROL, height=30)
        filters.grid(row=1, column=0, sticky='ew', padx=16, pady=(0, 10))

        style = ttk.Style(self)
        style.theme_use('clam')
        font_family = tkfont.nametofont('TkDefaultFont', root=self).actual('family')
        style.configure('Mesa.Treeview', background=SURFACE, fieldbackground=SURFACE, foreground=FOREGROUND,
                        borderwidth=0, rowheight=29, font=(font_family, 10))
        style.configure('Mesa.Treeview.Heading', background=CONTROL, foreground=FOREGROUND,
                        relief='flat', padding=(8, 7), font=(font_family, 9, 'bold'))
        style.map('Mesa.Treeview', background=[('selected', HOVER)], foreground=[('selected', FOREGROUND)])
        holder = ctk.CTkFrame(panel, fg_color='transparent')
        holder.grid(row=2, column=0, sticky='nsew', padx=16)
        holder.grid_columnconfigure(0, weight=1)
        holder.grid_rowconfigure(0, weight=1)
        self.results_tree = ttk.Treeview(holder, columns=('site', 'status', 'detail'), show='headings', style='Mesa.Treeview', selectmode='browse', height=4)
        for key, title, width in (('site', message('PLATFORM / SERVICE', 'PLATFORM / HİZMET'), 210), ('status', message('STATUS', 'DURUM'), 150), ('detail', message('DETAILS', 'AÇIKLAMA'), 430)):
            self.results_tree.heading(key, text=title)
            self.results_tree.column(key, width=width, minwidth=100, stretch=True)
        self.results_tree.grid(row=0, column=0, sticky='nsew')
        scroll = ctk.CTkScrollbar(holder, command=self.results_tree.yview)
        scroll.grid(row=0, column=1, sticky='ns')
        self.results_tree.configure(yscrollcommand=scroll.set)
        self.results_tree.tag_configure('alternate', background=CONTROL)
        for group, color in COLORS.items():
            self.results_tree.tag_configure(group, foreground=color)
        self.results_tree.bind('<<TreeviewSelect>>', self._select_result)
        self.results_tree.bind('<Double-1>', lambda event: self._open_result())
        self.results_tree.bind('<Return>', lambda event: self._open_result())
        self.empty_label = ctk.CTkLabel(holder, text=message('No results yet\nEnter a target and choose a search type.', 'Henüz sonuç yok\nBir hedef girip bir arama türü seçin.'), text_color=MUTED, font=ctk.CTkFont(size=14), fg_color=SURFACE)
        self.empty_label.place(relx=.5, rely=.55, anchor='center')

        footer = ctk.CTkFrame(panel, fg_color='transparent')
        footer.grid(row=3, column=0, sticky='ew', padx=16, pady=10)
        footer.grid_columnconfigure(0, weight=1)
        self.result_detail = ctk.CTkLabel(footer, text=message('Select a row to view details.', 'Bir satır seçerek ayrıntıları görüntüleyin.'), text_color=MUTED, anchor='w', justify='left', wraplength=480)
        self.result_detail.grid(row=0, column=0, sticky='w')
        self.copy_result_button = ctk.CTkButton(footer, text=message('Copy link', 'Bağlantıyı kopyala'), width=125, height=30, state='disabled', command=self._copy_result, fg_color=CONTROL, hover_color=BORDER)
        self.copy_result_button.grid(row=0, column=2, padx=8)
        self.open_result_button = ctk.CTkButton(footer, text=message('Open source ↗', 'Kaynağı aç ↗'), width=100, height=30, state='disabled', command=self._open_result, fg_color=HOVER, hover_color=HOVER)
        self.open_result_button.grid(row=0, column=3)
        self.evidence_button = ctk.CTkButton(footer, text=message('Evidence', 'Kanıt'), width=72, height=30, state='disabled', command=self._show_evidence, fg_color=CONTROL, hover_color=BORDER)
        self.evidence_button.grid(row=0, column=1)

    def _begin_scan_results(self, total, kind):
        if self.__dict__.get('results_tree') is None:
            return
        from osint.scan_control import ScanControl
        self._scan_control = ScanControl()
        self._only_platforms = None
        self._only_queries = None
        self.pause_scan_button.configure(state='normal', text=message('Pause', 'Beklet'))
        self.stop_scan_button.configure(state='normal')
        self._scan_active = True
        self._scan_total = total
        self._result_rows = []
        self._raw_results = []
        self._result_index = {}
        selection = self.results_tree.selection()
        if selection:
            self.results_tree.selection_remove(*selection)
        self._select_result()
        self._scan_history_enabled = bool(self.chk_history.get())
        self._discover_links_enabled = bool(self.discover_links_checkbox.get())
        self.discover_links_checkbox.configure(state='disabled')
        self.result_filter.set(group_label('Tümü'))
        self.result_query.set('')
        self.result_search.delete(0, 'end')
        for button in (self.btn_user, self.btn_email):
            button.configure(state='disabled')
        self.btn_domain.configure(state='disabled')
        if self.__dict__.get('btn_intelligence') is not None:
            self.btn_intelligence.configure(state='disabled')
            self.intelligence_mode.configure(state='disabled')
        self.opt_profile.configure(state='disabled')
        self.scan_status.configure(text=message('Scanning {kind}…', '{kind} taranıyor…', kind=kind), text_color=ACCENT)
        self.scan_progress.configure(mode='indeterminate')
        self.scan_progress.start()
        if not self._results_render_pending:
            self._results_render_pending = True
            self.after(80, self._flush_result_render)

    def _flush_result_render(self):
        self._results_render_pending = False
        self._render_results()

    def _receive_scan_result(self, result):
        if not self._scan_active:
            return
        row = result_row(result)
        key = result_key(result)
        if key in self._result_index:
            self._result_rows[self._result_index[key]] = row
            self._raw_results[self._result_index[key]] = dict(result)
        else:
            self._result_index[key] = len(self._result_rows)
            self._result_rows.append(row)
            self._raw_results.append(dict(result))
        self._scan_total = max(self._scan_total, len(self._result_rows))
        self.scan_status.configure(text=message('{done} / {total} checks complete · Scanning', '{done} / {total} kontrol tamamlandı · Tarama sürüyor', done=len(self._result_rows), total=self._scan_total))
        self.scan_progress.stop()
        self.scan_progress.configure(mode='determinate')
        self.scan_progress.set(min(len(self._result_rows) / max(self._scan_total, 1), 1))
        if not self._results_render_pending:
            self._results_render_pending = True
            self.after(80, self._flush_result_render)

    def _complete_scan_results(self, results):
        index = self._selected_index()
        selected_key = result_key(self._raw_results[index]) if index is not None else None
        self._raw_results = list(results)
        self._result_rows = [result_row(result) for result in results]
        self._scan_active = False
        self.scan_progress.stop()
        self.scan_progress.configure(mode='determinate')
        self.scan_progress.set(1)
        stopped = self.__dict__.get('_scan_control') is not None and self._scan_control.stopped.is_set()
        self.scan_status.configure(text=message(
                '{status} · {count} results', '{status} · {count} sonuç',
                status=message('Scan stopped', 'Tarama durduruldu') if stopped else message('Scan complete', 'Tarama tamamlandı'),
                count=len(results),
            ), text_color='#f2bd70' if stopped else ACCENT)
        self._record_research_scan(results)
        if index is not None:
            self.results_tree.selection_remove(str(index))
        selected = next(
            (str(i) for i, row in enumerate(self._raw_results) if result_key(row) == selected_key),
            None,
        ) if selected_key is not None else None
        self._render_results(selected_index=selected)

    def _release_scan_results(self):
        if self.__dict__.get('_scan_control') is not None:
            self._scan_control.finish()
            self.pause_scan_button.configure(state='disabled')
            self.stop_scan_button.configure(state='disabled')
        if self._scan_active:
            self.scan_progress.stop()
            self.scan_status.configure(text=message('Scan failed · Check the activity log', 'Tarama tamamlanamadı · İşlem günlüğünü inceleyin'), text_color='#f2bd70')
        self._scan_active = False
        self.opt_profile.configure(state='normal')
        self.discover_links_checkbox.configure(state='normal')
        self.btn_domain.configure(state='normal')
        if self.__dict__.get('btn_intelligence') is not None:
            self.btn_intelligence.configure(state='normal')
            self.intelligence_mode.configure(state='normal')
        for button in (self.btn_user, self.btn_email):
            button.configure(state='normal')

    def _render_results(self, *, selected_index=None):
        selected_group = self.result_filter.get()
        group = next((key for key in FILTER_GROUPS if group_label(key) == selected_group), 'Tümü')
        rows = filter_rows(self._result_rows, group, self.result_query.get())
        if selected_index is None:
            selected = self.results_tree.selection()
            selected_index = selected[0] if selected else None
        children = self.results_tree.get_children()
        if children:
            self.results_tree.delete(*children)
        visible = {id(row) for row in rows}
        visible_index = 0
        for index, row in enumerate(self._result_rows):
            if id(row) in visible:
                tags = (row['group'], 'alternate') if visible_index % 2 else (row['group'],)
                self.results_tree.insert(
                    '', 'end', iid=str(index), values=(row['site'], group_label(row['group']), row['detail']), tags=tags,
                )
                visible_index += 1
        if selected_index and self.results_tree.exists(selected_index):
            self.results_tree.selection_set(selected_index)
        self._select_result()
        counts = Counter(row['group'] for row in self._result_rows)
        for group, label in self.result_counts.items():
            label.configure(text=str(len(self._result_rows) if group == 'Tümü' else counts[group]))
        self.results_summary.configure(text=message('{visible} / {total} results', '{visible} / {total} sonuç', visible=len(rows), total=len(self._result_rows)) if self._result_rows else '')
        if rows:
            self.empty_label.place_forget()
        else:
            self.empty_label.configure(text=message('No matching results\nChange the search or status filter.', 'Eşleşen sonuç yok\nAramayı veya durum filtresini değiştirin.') if self._result_rows else message('No results yet\nEnter a target and choose a search type.', 'Henüz sonuç yok\nBir hedef girip bir arama türü seçin.'))
            self.empty_label.place(relx=.5, rely=.55, anchor='center')

    def _search_results(self):
        self.result_query.set(self.result_search.get())
        self._render_results()

    def _selected_index(self):
        selected = self.results_tree.selection()
        index = int(selected[0]) if selected else None
        return index if index is not None and 0 <= index < len(self._result_rows) else None

    def _selected_result(self):
        index = self._selected_index()
        return self._result_rows[index] if index is not None else None

    def _select_result(self, event=None):
        row = self._selected_result()
        if row:
            self.result_detail.configure(text=f"{row['site']} · {row['detail']}\n{row['url']}")
            state = 'normal' if public_link(row['url']) else 'disabled'
            self.open_result_button.configure(state=state)
            self.copy_result_button.configure(state=state)
            self.evidence_button.configure(state='normal')
        else:
            self.result_detail.configure(text=message('Select a row to view details.', 'Bir satır seçerek ayrıntıları görüntüleyin.'))
            self.open_result_button.configure(state='disabled')
            self.copy_result_button.configure(state='disabled')
            self.evidence_button.configure(state='disabled')

    def _show_document(self, title, text):
        window = ctk.CTkToplevel(self)
        window.title(title)
        window.geometry(f'800x{min(620, int(self.winfo_screenheight() / self._get_window_scaling()) - 100)}')
        window.minsize(580, 380)
        window.transient(self)
        window.configure(fg_color=INK)
        box = ctk.CTkTextbox(window, fg_color=SURFACE, text_color=FOREGROUND, wrap='word', font=ctk.CTkFont(size=13))
        box.pack(fill='both', expand=True, padx=18, pady=18)
        box.insert('1.0', text)
        box.configure(state='disabled')

    def _show_evidence(self):
        selected = self.results_tree.selection()
        if not selected:
            return
        from osint.evidence import evidence_card
        from utils.platform_health import load_cached_health_summary
        result = self._raw_results[int(selected[0])]
        card = result.get('evidence_card') or evidence_card(result)
        labels = {'checked_at': message('Checked at', 'Kontrol zamanı'), 'source_url': message('Source', 'Kaynak'), 'http_status': message('HTTP status', 'HTTP durumu'),
                  'detector': message('Verification method', 'Doğrulama yöntemi'), 'reason': message('Details', 'Açıklama'), 'unknown_cause': message('Reason for uncertainty', 'Belirsizlik nedeni')}
        lines = [str(result.get('platform') or result.get('service') or message('Evidence card', 'Kanıt kartı')), '']
        lines += [f'{label}: {card.get(key) or "—"}' for key, label in labels.items()]
        origins = {'response': message('Observed response', 'Gözlemlenen yanıt'), 'public_record_link': message('Public record link', 'Herkese açık kayıt bağlantısı'),
                   'unavailable': message('Source unavailable', 'Kaynak yok')}
        claims = {'candidate_only': message('Candidate match', 'Aday eşleşme'), 'profile_presence_only': message('Profile presence', 'Profil varlığı'),
                  'public_record_only': message('Public record', 'Herkese açık kayıt'), 'breach_listing_only': message('Breach listing', 'İhlal listesi kaydı'),
                  'none': message('No verified claim', 'Doğrulanmış iddia yok')}
        lines += [
            message('Source type: ', 'Kaynak türü: ') + origins.get(str(card.get('source_type')), message('Unspecified', 'Belirtilmemiş')),
            message('Evidence scope: ', 'Kanıt kapsamı: ') + claims.get(str(card.get('identity_claim')), message('Unspecified', 'Belirtilmemiş')),
        ]
        lines += ['', message('FIELDS WITH SOURCES', 'KAYNAĞI GÖRÜLEBİLEN ALANLAR')]
        for field in card.get('fields', []):
            lines.append(message(
                "{field}: {value}\n  Source field: {source}",
                "{field}: {value}\n  Kaynak alan: {source}",
                field=field.get('field'), value=field.get('value'), source=field.get('source'),
            ))
        lines += ['', message('MATCHED VERIFICATION RULES', 'EŞLEŞEN DOĞRULAMA KURALLARI'), json.dumps(card.get('rules', []), ensure_ascii=False, indent=2)]
        if result.get('discovered_from'):
            lines += ['', message('SOURCE LINKING TO THIS ACCOUNT', 'BU HESABA BAĞLANTI VEREN KAYNAK'), str(result['discovered_from'].get('source_url', ''))]
        health = load_cached_health_summary() or {}
        for item in health.get('items', []):
            if item.get('platform') == result.get('platform'):
                lines += ['', message('SITE RULE HEALTH', 'SİTE KURALI SAĞLIĞI'), message(
                    "Last reference pair check: {checked}", "Son referans çifti doğrulaması: {checked}",
                    checked=item.get('last_reference_success_at') or message('Not recorded', 'Henüz yok'),
                )]
                break
        lines += ['', message('Profile presence and public declarations do not establish ownership or identity.', 'Profil varlığı ve herkese açık beyanlar, gerçek kişi sahipliğini kanıtlamaz.')]
        self._show_document(message('Evidence card', 'Kanıt kartı'), '\n'.join(lines))

    def _open_result(self):
        row = self._selected_result()
        url = public_url(row['url']) if row else ''
        if url:
            webbrowser.open(url)

    def _copy_result(self):
        row = self._selected_result()
        url = public_url(row['url']) if row else ''
        if url:
            self.clipboard_clear()
            self.clipboard_append(url)

    def _saved_history_choice(self):
        control = self.__dict__.get('_scan_control')
        if (control is not None and control.stopped.is_set()) or self.__dict__.get('_retry_base'):
            return False
        if '_scan_history_enabled' in self.__dict__:
            return self._scan_history_enabled
        return bool(self.chk_history.get())

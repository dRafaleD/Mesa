
from utils.language import message

from utils.branding import ACCENT, CONTROL, FOREGROUND, MUTED, SURFACE
"""Local case workspace and inspectable relationship map."""
import json
import hashlib
import math
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from gui.widgets.common import ctk
from gui.widgets.reviews import FindingReviewMixin, review_label
from utils.asset_inventory import compare_inventory_files, inventory_text
from utils.case_check import case_check_text, check_case
from utils.case_compare import case_comparison_text, compare_case_scans
from utils.case_find import case_search_text, find_in_cases
from utils.case_integrity import case_fingerprint_text, fingerprint_case
from utils.case_overview import case_overview, case_overview_text
from utils.case_queue import PRIORITY_ORDER, QUEUE_STATES, collect_case_queue, summarize_case_queue
from utils.finding_reviews import PRIORITIES, VIEW_STATES
from utils.case_scan_index import case_scan_index, case_scan_index_text
from utils.case_sources import case_sources, case_sources_text
from utils.research import new_case, load_case, save_case, record_scan, graph_for_scan, result_key


class ResearchTabMixin(FindingReviewMixin):
    def setup_research_tab(self):
        self._case = new_case()
        self._case_saved_digest = self._case_digest()
        self._close_save_pending = False
        self._case_path = None
        self._scan_context = None
        self._retry_base = []
        self._scan_control = None
        tab = self.tabview.tab(message('Investigation', 'Araştırma'))
        top = ctk.CTkFrame(tab, fg_color='transparent')
        top.pack(fill='x', pady=(0, 8))
        self.case_title = ctk.CTkEntry(top, placeholder_text=message('Investigation name', 'Araştırma adı'), width=230)
        self.case_title.insert(0, self._case['title'])
        self.case_title.pack(side='left', padx=(0, 8))
        actions = (
            (message('New', 'Yeni'), self._new_case, 62),
            (message('Open', 'Aç'), self._open_case, 62),
            (message('Save', 'Kaydet'), self._save_case, 74),
            (message('Save as', 'Farklı kaydet'), self._save_case_as, 108),
            (message('Report', 'Rapor'), self._export_case, 74),
            (message("Share summary", "Paylaşım özeti"), self._export_share_summary, 116),
        )
        for label, command, width in actions:
            ctk.CTkButton(top, text=label, width=width, command=command, fg_color=CONTROL).pack(side='left', padx=3)
        self.case_tags = ctk.CTkEntry(top, placeholder_text=message('Tags (comma-separated)', 'Etiketler (virgülle)'), width=200)
        self.case_tags.pack(side='right')
        self.case_notes = ctk.CTkTextbox(tab, height=55, wrap='word', fg_color=SURFACE)
        self.case_notes.pack(fill='x', pady=(0, 8))
        self.case_notes.insert('1.0', '')
        row = ctk.CTkFrame(tab, fg_color='transparent')
        row.pack(fill='x', pady=(0, 8))
        self.case_scan_menu = ctk.CTkOptionMenu(row, values=[message('No scans yet', 'Henüz tarama yok')], width=370, command=lambda _: self._render_case_scan())
        self.case_scan_menu.pack(side='left')
        for label, command in [(message('Resume pending', 'Kalanı sürdür'), lambda: self._retry_scan(False)), (message('Retry failed checks', 'Başarısızları dene'), lambda: self._retry_scan(True))]:
            ctk.CTkButton(row, text=label, width=140, command=command, fg_color=CONTROL).pack(side='right', padx=4)
        ctk.CTkButton(
            row, text=message("Compare inventory", "Envanteri karşılaştır"),
            command=self._compare_asset_inventory, width=150, fg_color=CONTROL,
        ).pack(side="right", padx=4)
        ctk.CTkButton(
            row, text=message("Case check", "Vaka kontrolü"),
            command=self._check_open_case, width=115, fg_color=CONTROL,
        ).pack(side="right", padx=4)
        self.research_tabs = ctk.CTkTabview(tab, fg_color=SURFACE)
        self.research_tabs.pack(fill='both', expand=True)
        for name in (message('Finding review', 'Bulgu inceleme'), message('Relationship map', 'İlişki haritası'), message('Changes', 'Değişiklikler'), message('Timeline', 'Zaman çizelgesi'), message('Scan control', 'Tarama kontrolü')):
            self.research_tabs.add(name)
        self.setup_finding_reviews()
        self._setup_case_search()
        mapping = self.research_tabs.tab(message('Relationship map', 'İlişki haritası'))
        self.graph_focus = ctk.CTkOptionMenu(mapping, values=[message('Select a profile', 'Profil seçin')], width=380, command=lambda _: self._draw_graph())
        self.graph_focus.pack(anchor='w', pady=5)
        self.graph_caption = ctk.CTkLabel(mapping, text=message('Select a node or edge to review its evidence.', 'Düğümler ve çizgiler tıklanarak kanıtlar incelenebilir.'), text_color=MUTED)
        self.graph_caption.pack(anchor='w')
        self.graph_canvas = tk.Canvas(mapping, background=SURFACE, highlightthickness=0, height=180)
        self.graph_canvas.pack(fill='both', expand=True)
        self.graph_canvas.bind('<Configure>', lambda _: self._draw_graph())
        changes = self.research_tabs.tab(message('Changes', 'Değişiklikler'))
        comparison = ctk.CTkFrame(changes, fg_color="transparent")
        comparison.pack(fill="x", pady=(0, 5))
        ctk.CTkLabel(comparison, text=message("Baseline scan", "Referans tarama")).pack(side="left", padx=5)
        self.case_baseline = ctk.CTkOptionMenu(comparison, values=[""], width=290)
        self.case_baseline.pack(side="left", padx=5)
        self.case_compare_button = ctk.CTkButton(
            comparison, text=message("Compare scans", "Taramaları karşılaştır"),
            command=self._compare_selected_scans, width=155, fg_color=CONTROL,
        )
        self.case_compare_button.pack(side="left", padx=5)
        self.diff_box = ctk.CTkTextbox(changes, wrap='word', fg_color=SURFACE)
        self.diff_box.pack(fill='both', expand=True)
        self.control_box = ctk.CTkTextbox(self.research_tabs.tab(message('Scan control', 'Tarama kontrolü')), wrap='word', fg_color=SURFACE)
        self.control_box.pack(fill='both', expand=True)
        timeline = self.research_tabs.tab(message('Timeline', 'Zaman çizelgesi'))
        timeline_actions = ctk.CTkFrame(timeline, fg_color="transparent")
        timeline_actions.pack(fill="x", pady=(0, 5))
        ctk.CTkButton(
            timeline_actions, text=message("Case overview", "Vaka özeti"),
            command=self._show_case_overview, width=125, fg_color=CONTROL,
        ).pack(side="left", padx=(0, 6))
        ctk.CTkButton(
            timeline_actions, text=message("Selected scan sources", "Seçili taramanın kaynakları"),
            command=self._show_scan_sources, width=195, fg_color=CONTROL,
        ).pack(side="left", padx=(0, 6))
        ctk.CTkButton(
            timeline_actions, text=message("File integrity", "Dosya bütünlüğü"),
            command=self._show_case_fingerprint, width=145, fg_color=CONTROL,
        ).pack(side="left")
        ctk.CTkButton(
            timeline_actions, text=message("Scan index", "Tarama dizini"),
            command=self._show_case_scan_index, width=125, fg_color=CONTROL,
        ).pack(side="left", padx=(6, 0))
        ctk.CTkButton(
            timeline_actions, text=message("Case review queue", "Vaka inceleme kuyruğu"),
            command=self._show_case_queue, width=155, fg_color=CONTROL,
        ).pack(side="left", padx=(6, 0))
        self.setup_timeline_date_filter(timeline)
        self.timeline_box = ctk.CTkTextbox(timeline, wrap='word', fg_color=SURFACE)
        self.timeline_box.pack(fill='both', expand=True)
        self._graph = {'nodes': [], 'edges': []}
        self._refresh_case_menu()
        self.after(300, self._tick_scan_control)

    def _setup_case_search(self):
        title = message("Case search", "Vaka arama")
        self.research_tabs.add(title)
        tab = self.research_tabs.tab(title)
        controls = ctk.CTkFrame(tab, fg_color="transparent")
        controls.pack(fill="x", pady=(0, 8))
        self.case_search_query = ctk.CTkEntry(controls, placeholder_text=message("Search phrase", "Arama ifadesi"))
        self.case_search_query.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.case_search_button = ctk.CTkButton(
            controls, text=message("Select cases and search", "Vakaları seç ve ara"),
            command=self._start_case_search, fg_color=CONTROL, width=180,
        )
        self.case_search_button.pack(side="right")
        self.case_search_box = ctk.CTkTextbox(tab, wrap="word", fg_color=SURFACE, state="disabled")
        self.case_search_box.pack(fill="both", expand=True)

    def _start_case_search(self):
        phrase = self.case_search_query.get().strip()
        if not phrase or len(phrase) > 200:
            self._set_box(self.case_search_box,
                          message("Enter a search phrase of 1–200 characters.", "1–200 karakterlik bir arama ifadesi girin."))
            return
        selections = filedialog.askopenfilenames(
            parent=self, title=message("Choose cases to search", "Aranacak vakaları seçin"),
            filetypes=[("Mesa / Trackher", ("*.mesa.json", "*.trackher.json")), ("JSON", "*.json")],
        )
        if selections:
            self.case_search_button.configure(state="disabled")
            self._set_box(self.case_search_box, message("Searching selected cases…", "Seçili vakalar aranıyor…"))
            self.run_in_thread(self._search_selected_cases, phrase, tuple(map(Path, selections)))

    def _search_selected_cases(self, phrase, paths):
        try:
            try:
                report = case_search_text(find_in_cases(phrase, paths))
            except ValueError as exc:
                report = str(exc)
            self.post_ui(self._set_box, self.case_search_box, report)
        finally:
            self.post_ui(self.case_search_button.configure, state="normal")

    def _compare_asset_inventory(self):
        title = message("Asset inventory comparison", "Varlık envanteri karşılaştırması")
        inventory_path = filedialog.askopenfilename(
            parent=self, title=message("Choose inventory JSON or CSV", "Envanter JSON veya CSV dosyasını seçin"),
            filetypes=[(message("Inventory files", "Envanter dosyaları"), "*.json *.csv")],
        )
        if not inventory_path:
            return
        report_path = filedialog.askopenfilename(
            parent=self, title=message("Choose Mesa domain report JSON", "Mesa alan adı JSON raporunu seçin"),
            filetypes=[("JSON", "*.json")],
        )
        if not report_path:
            return
        try:
            result = compare_inventory_files(Path(inventory_path), Path(report_path))
        except (OSError, ValueError) as exc:
            messagebox.showerror(title, str(exc), parent=self)
            return
        self._show_document(title, inventory_text(result))

    def _check_open_case(self):
        title = message("Case check", "Vaka kontrolü")
        try:
            result = check_case(self._case)
        except (ValueError, TypeError) as exc:
            messagebox.showerror(title, str(exc), parent=self)
            return
        self._show_document(title, case_check_text(result))

    def _show_case_overview(self):
        title = message("Case overview", "Vaka özeti")
        try:
            overview = case_overview(self._case)
        except (TypeError, ValueError) as exc:
            messagebox.showerror(title, str(exc), parent=self)
            return
        self._show_document(title, case_overview_text(overview))

    def _show_case_queue(self):
        title = message("Case review queue", "Vaka inceleme kuyruğu")
        case = self._case
        try:
            entries = collect_case_queue(case)
        except (TypeError, ValueError) as exc:
            messagebox.showerror(title, str(exc), parent=self)
            return
        if not entries:
            messagebox.showinfo(title, message("No findings waiting for review.", "İnceleme bekleyen bulgu yok."), parent=self)
            return
        window = ctk.CTkToplevel(self)
        window.title(title)
        window.geometry("650x420")
        window.minsize(480, 320)
        window.transient(self)

        filters = ctk.CTkFrame(window, fg_color="transparent")
        filters.pack(fill="x", padx=10, pady=(10, 0))
        states = {review_label(VIEW_STATES[key]): key for key in QUEUE_STATES}
        priorities = {review_label(PRIORITIES[key]): key for key in PRIORITY_ORDER}
        state_filter = ctk.CTkOptionMenu(filters, values=[message("All states", "Tüm durumlar"), *states], width=165)
        state_filter.pack(side="left", padx=(0, 8))
        priority_filter = ctk.CTkOptionMenu(filters, values=[message("All priorities", "Tüm öncelikler"), *priorities], width=150)
        priority_filter.pack(side="left")

        holder = ctk.CTkFrame(window, fg_color="transparent")
        holder.pack(fill="both", expand=True, padx=10, pady=10)
        table = ttk.Treeview(holder, columns=("scan", "row", "state", "priority"), show="headings",
                             selectmode="browse", style="Mesa.Treeview")
        for key, label, width in (
            ("scan", message("Scan", "Tarama"), 70), ("row", message("Row", "Satır"), 70),
            ("state", message("Review", "İnceleme"), 185), ("priority", message("Priority", "Öncelik"), 100),
        ):
            table.heading(key, text=label)
            table.column(key, width=width)
        scrollbar = ctk.CTkScrollbar(holder, command=table.yview)
        table.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        table.pack(fill="both", expand=True)

        footer = ctk.CTkFrame(window, fg_color="transparent")
        footer.pack(fill="x", padx=10, pady=(0, 10))
        summary = ctk.CTkLabel(footer, text="")
        summary.pack(side="left")
        locations = []

        def jump(_event=None):
            selected = table.selection()
            if selected and case is self._case:
                entry = locations[int(selected[0])]
                self._go_to_case_review(entry["scan"], entry["row"])
                window.destroy()

        go = ctk.CTkButton(footer, text=message("Go to finding", "Bulguya git"), command=jump, state="disabled")
        go.pack(side="right")

        def refresh(_value=None):
            nonlocal locations
            result = summarize_case_queue(entries, state=states.get(state_filter.get()),
                                          priority=priorities.get(priority_filter.get()))
            locations = result["locations"]
            children = table.get_children()
            if children:
                table.delete(*children)
            for index, entry in enumerate(locations):
                table.insert("", "end", iid=str(index), values=(
                    entry["scan"], entry["row"], review_label(VIEW_STATES[entry["state"]]),
                    review_label(PRIORITIES[entry["priority"]]),
                ))
            go.configure(state="disabled")
            summary.configure(text=message("{shown} shown · {matched} matching · {total} in queue",
                                           "{shown} gösterilen · {matched} eşleşen · Kuyrukta {total}",
                                           shown=len(locations), matched=result["matching"], total=len(entries)))

        state_filter.configure(command=refresh)
        priority_filter.configure(command=refresh)
        table.bind("<<TreeviewSelect>>", lambda _: go.configure(state="normal" if table.selection() else "disabled"))
        table.bind("<Double-1>", jump)
        table.bind("<Return>", jump)
        refresh()

    def _go_to_case_review(self, scan_number, row_number):
        self.case_scan_menu.set(list(self._case_scan_labels)[scan_number - 1])
        self.review_search.delete(0, "end")
        self.review_state_filter.set(message("All reviews", "Tüm incelemeler"))
        self.review_priority_filter.set(message("All priorities", "Tüm öncelikler"))
        self._render_case_scan()
        self.research_tabs.set(message("Finding review", "Bulgu inceleme"))
        item = str(row_number - 1)
        self.review_tree.selection_set(item)
        self.review_tree.focus(item)
        self.review_tree.see(item)

    def _show_case_scan_index(self):
        title = message("Scan index", "Tarama dizini")
        try:
            result = case_scan_index(self._case)
        except (TypeError, ValueError) as exc:
            messagebox.showerror(title, str(exc), parent=self)
            return
        self._show_document(title, case_scan_index_text(result))

    def _show_scan_sources(self):
        title = message("Scan sources", "Tarama kaynakları")
        selected = self.case_scan_menu.get()
        labels = list(self._case_scan_labels)
        if selected not in labels:
            messagebox.showinfo(title, message("Select a saved scan first.", "Önce kayıtlı bir tarama seçin."), parent=self)
            return
        try:
            result = case_sources(self._case, labels.index(selected) + 1)
        except (TypeError, ValueError) as exc:
            messagebox.showerror(title, str(exc), parent=self)
            return
        self._show_document(title, case_sources_text(result))

    def _show_case_fingerprint(self):
        title = message("File integrity", "Dosya bütünlüğü")
        current = Path(self._case_path) if self._case_path else None
        dialog = {"initialdir": str(current.parent), "initialfile": current.name} if current else {}
        selected = filedialog.askopenfilename(
            parent=self, title=title, **dialog,
            filetypes=[("Mesa / Trackher", ("*.mesa.json", "*.trackher.json")), ("JSON", "*.json")],
        )
        if not selected:
            return
        expected = simpledialog.askstring(
            title,
            message("Expected SHA-256. Leave blank to calculate it.",
                    "Beklenen SHA-256 özeti. Hesaplamak için boş bırakın."),
            parent=self,
        )
        if expected is None:
            return
        try:
            result = fingerprint_case(Path(selected), expected.strip() or None)
        except (OSError, ValueError) as exc:
            messagebox.showerror(title, str(exc), parent=self)
            return
        self._show_document(title, case_fingerprint_text(result))

    def _set_box(self, box, text):
        box.configure(state='normal')
        box.delete('1.0', 'end')
        box.insert('1.0', text)
        box.configure(state='disabled')

    def _prepare_scan_context(self, kind, target, profile='standard'):
        self._scan_context = {'kind': kind, 'target': target, 'profile': profile}
        self._retry_base = []

    def _scan_kwargs(self):
        if self.__dict__.get('_scan_control') is None:
            return {}
        args = {'control': self._scan_control}
        if self.__dict__.get('_only_platforms') is not None:
            args['only_platforms'] = self._only_platforms
        if self.__dict__.get('_only_queries') is not None:
            args['only_queries'] = self._only_queries
        return args

    def _merge_results(self, rows):
        merged = {result_key(r): dict(r, retained_from_previous_scan=True) for r in self.__dict__.get('_retry_base', [])}
        for row in rows:
            key = result_key(row)
            old = merged.get(key, {})
            updated = dict(row)
            if old.get('discovered_from') and not updated.get('discovered_from'):
                updated['discovered_from'] = old['discovered_from']
            updated.pop('retained_from_previous_scan', None)
            merged[key] = updated
        return list(merged.values())

    def _record_research_scan(self, rows):
        if not self.__dict__.get('_scan_context') or not self.__dict__.get('_case'):
            return
        context = self._scan_context
        control = self.__dict__.get('_scan_control')
        try:
            record_scan(self._case, context['kind'], context['target'], context['profile'], rows,
                        stopped=control is not None and control.stopped.is_set())
            self._refresh_case_menu()
        except ValueError as exc:
            self.print_to_terminal(f'  [!] Araştırmaya eklenemedi: {exc}')

    def _selected_case_scan(self):
        labels = self.__dict__.get('_case_scan_labels', {})
        return labels.get(self.case_scan_menu.get())

    def _refresh_case_menu(self):
        self._case_scan_labels = {f'{i + 1} · {s["target"]} · {s["checked_at"]}': s for i, s in enumerate(self._case['scans'])}
        values = list(self._case_scan_labels) or [message('No scans yet', 'Henüz tarama yok')]
        self.case_scan_menu.configure(values=values)
        self.case_scan_menu.set(values[-1])
        self._render_case_scan()

    def _refresh_case_baselines(self, scan):
        selected = self.case_scan_menu.get()
        self._case_baseline_numbers = {}
        for number, (label, candidate) in enumerate(self._case_scan_labels.items(), start=1):
            if label == selected:
                self._case_comparison_after = number
                break
            if scan and (candidate["kind"], candidate["target"]) == (scan["kind"], scan["target"]):
                self._case_baseline_numbers[label] = number
        labels = list(self._case_baseline_numbers)
        current = self.case_baseline.get()
        values = labels or [message("No matching earlier scan", "Eşleşen önceki tarama yok")]
        state = "normal" if labels else "disabled"
        self.case_baseline.configure(values=values, state=state)
        self.case_baseline.set(current if current in labels else values[-1])
        self.case_compare_button.configure(state=state)

    def _compare_selected_scans(self):
        title = message("Scan comparison", "Tarama karşılaştırması")
        before = self._case_baseline_numbers.get(self.case_baseline.get())
        if before is None:
            return
        try:
            result = compare_case_scans(self._case, before, self._case_comparison_after)
        except (TypeError, ValueError) as exc:
            messagebox.showerror(title, str(exc), parent=self)
            return
        self._show_document(title, case_comparison_text(result))

    def _render_case_scan(self):
        scan = self._selected_case_scan()
        if self.__dict__.get('case_baseline') is not None:
            self._refresh_case_baselines(scan)
        self._graph = graph_for_scan(scan, self._case['decisions'])
        self._graph_labels = {f'{node["label"]} · {node["id"]}': node['id'] for node in self._graph['nodes']}
        values = list(self._graph_labels) or [message('Select a profile', 'Profil seçin')]
        self.graph_focus.configure(values=values)
        self.graph_focus.set(values[0])
        diff = scan.get('diff', {}) if scan else {}
        names = {'new_profile': message('New profile', 'Yeni profil'), 'new_record': message('New source record', 'Yeni kaynak kaydı'), 'unavailable': message('Currently unverified', 'Şu anda doğrulanamıyor'), 'status': message('Status changed', 'Durum değişti'),
                 'field': message('Field changed', 'Alan değişti'), 'field_unavailable': message('Field no longer available', 'Alan artık çıkarılamıyor'),
                 'removed_link': message('Link removed from profile', 'Profildeki bağlantı kaldırıldı'), 'added_link': message('New link added to profile', 'Profile yeni bağlantı eklendi')}
        lines = [diff.get('message', message('No scans yet.', 'Henüz tarama yok.')), '']
        if diff.get('coverage_changed'):
            lines.append(message('Scope changed. Profiles outside the new scope remain unverified.', 'Kapsam değişti; kapsam dışındaki hesaplar kaldırılmış sayılmaz.'))
        for item in diff.get('changes', []):
            lines.append(f"{item['site']} · {names.get(item['type'], item['type'])} · {item.get('field', '')}\n  Önce: {item.get('before', '—')}\n  Sonra: {item.get('after', '—')}\n")
        self._set_box(self.diff_box, '\n'.join(lines))
        self._render_finding_reviews()
        if self.__dict__.get('timeline_box') is not None:
            self._render_case_timeline()
        self._draw_graph()

    def _draw_graph(self):
        if not self.__dict__.get('_graph'):
            return
        canvas = self.graph_canvas
        canvas.delete('all')
        focus = self.__dict__.get('_graph_labels', {}).get(self.graph_focus.get())
        if not focus:
            return
        nodes = {n['id']: n for n in self._graph['nodes']}
        edges = [e for e in self._graph['edges'] if focus in (e['left'], e['right'])]
        neighbors = list(dict.fromkeys(e['right'] if e['left'] == focus else e['left'] for e in edges))
        visible = neighbors[:24]
        width, height = max(canvas.winfo_width(), 400), max(canvas.winfo_height(), 140)
        positions = {focus: (width / 2, height / 2)}
        for i, nid in enumerate(visible):
            angle = 2 * math.pi * i / max(len(visible), 1)
            positions[nid] = (width / 2 + (width / 2 - 90) * math.cos(angle), height / 2 + (height / 2 - 35) * math.sin(angle))
        for i, edge in enumerate(edges):
            if edge['left'] not in positions or edge['right'] not in positions:
                continue
            color = '#f2bd70' if edge['conflicts'] else {'related': ACCENT, 'unrelated': '#dd8199'}.get(edge['decision'], '#5a889f')
            tag = f'edge{i}'
            canvas.create_line(*positions[edge['left']], *positions[edge['right']], fill=color, width=3, tags=tag, dash=(4, 3) if edge['kind'] in ('candidate', 'mention_candidate', 'certificate_candidate') else ())
            canvas.tag_bind(tag, '<Button-1>', lambda _, e=edge: self._inspect_edge(e))
        for i, (nid, (x, y)) in enumerate(positions.items()):
            node = nodes[nid]
            tag = f'node{i}'
            canvas.create_oval(x-9, y-9, x+9, y+9, fill=ACCENT if node['kind'] == 'profile' else '#aab3ff', outline='', tags=tag)
            canvas.create_text(x, y+18, text=node['label'][:27], fill=FOREGROUND, font=('Segoe UI', 10), tags=tag)
            canvas.tag_bind(tag, '<Button-1>', lambda _, n=node: self._show_document(message('Node evidence', 'Düğüm kanıtı'), json.dumps(n, ensure_ascii=False, indent=2)))
        self.graph_caption.configure(text=f'{len(visible)} / {len(neighbors)} komşu gösteriliyor · Diğer düğümleri üstten seçin. Kesikli çizgi: aday ilişki. Sarı: çelişki.' + (message(' · The first 200 profiles were processed.', ' · İlk 200 profil işlendi.') if self._graph.get('truncated') else ''))

    def _inspect_edge(self, edge):
        win = ctk.CTkToplevel(self)
        win.title(message('Relationship evidence and conflicts', 'İlişkinin kanıtları ve çelişkileri'))
        win.geometry('760x520')
        win.transient(self)
        box = ctk.CTkTextbox(win, wrap='word')
        box.pack(fill='both', expand=True, padx=12, pady=12)
        self._set_box(box, message('This relationship does not establish ownership. Your decision is stored as a local investigation note.\n\n', 'Bu ilişki gerçek kişi sahipliğini kanıtlamaz. Kararınız yerel bir araştırma notudur.\n\n') + json.dumps(edge, ensure_ascii=False, indent=2))
        row = ctk.CTkFrame(win, fg_color='transparent')
        row.pack(pady=(0, 12))
        for label, value in [(message('Related', 'İlişkili'), 'related'), (message('Unrelated', 'İlgisiz'), 'unrelated'), (message('Uncertain', 'Belirsiz'), 'uncertain')]:
            def decide(value=value):
                self._case['decisions'][edge['id']] = value
                self._render_case_scan()
                win.destroy()
            ctk.CTkButton(row, text=label, command=decide, width=110).pack(side='left', padx=5)

    def _update_case_notes(self):
        self._case.update(title=self.case_title.get()[:200], notes=self.case_notes.get('1.0', 'end-1c'),
                          tags=[v.strip()[:80] for v in self.case_tags.get().split(',') if v.strip()][:30])

    def _load_case_widgets(self):
        self.case_title.delete(0, 'end')
        self.case_title.insert(0, self._case['title'])
        self.case_tags.delete(0, 'end')
        self.case_tags.insert(0, ', '.join(self._case.get('tags', [])))
        self.case_notes.delete('1.0', 'end')
        self.case_notes.insert('1.0', self._case.get('notes', ''))
        self._refresh_case_menu()
        self._case_saved_digest = self._case_digest()

    def _case_digest(self):
        return hashlib.sha256(json.dumps(self._case, ensure_ascii=False, sort_keys=True).encode('utf-8')).hexdigest()

    def _has_unsaved_case(self):
        self._update_case_notes()
        return self._case_digest() != self.__dict__.get('_case_saved_digest')

    def _confirm_case_replacement(self):
        if not self._has_unsaved_case():
            return True
        choice = messagebox.askyesnocancel(message('Save investigation', 'Araştırmayı kaydet'), message('Save changes to the current investigation?', 'Açık araştırmadaki değişiklikleri kaydetmek ister misin?'), parent=self)
        return bool(self._save_case()) if choice is True else choice is False

    def _close_case_can_exit(self):
        editor = self.__dict__.get('_review_editor')
        if editor and editor['window'].winfo_exists():
            editor['window'].lift()
            editor['window'].focus_set()
            return False
        if self.__dict__.get('_close_save_pending'):
            if self.__dict__.get('_scan_active'):
                self.after(150, self._on_close)
                return False
            self._close_save_pending = False
            return bool(self._save_case())
        active = self.__dict__.get('_scan_active', False)
        if not active:
            return self._confirm_case_replacement()
        choice = messagebox.askyesnocancel(message('Scan in progress', 'Tarama devam ediyor'), message('Stop the scan and save its results and notes? Choose No to close without saving.', 'Taramayı durdurup sonuçları ve notları kaydetmek ister misin? Hayır seçeneği kaydetmeden kapatır.'), parent=self)
        if choice is True:
            self._stop_scan()
            self._close_save_pending = True
            self.after(150, self._on_close)
            return False
        return choice is False

    def _case_idle(self):
        if self.__dict__.get('_scan_active'):
            self.print_to_terminal(message('  [i] Stop the scan first or wait for it to finish.', '  [i] Önce taramayı durdurun veya tamamlanmasını bekleyin.'))
            return False
        return True

    def _new_case(self):
        if not self._case_idle():
            return
        if not self._confirm_case_replacement():
            return
        self._case, self._case_path = new_case(), None
        self._load_case_widgets()

    def _open_case(self):
        if not self._case_idle():
            return
        path = filedialog.askopenfilename(
            parent=self,
            filetypes=[('Mesa / Trackher', ('*.mesa.json', '*.trackher.json')), ('JSON', '*.json')],
        )
        if not path or not self._confirm_case_replacement():
            return
        try:
            loaded = load_case(path)
        except (OSError, ValueError) as exc:
            messagebox.showerror(message('Could not open investigation', 'Araştırma açılamadı'), str(exc), parent=self)
            return
        self._case, self._case_path = loaded, path
        self._load_case_widgets()

    def _save_case_as(self):
        return self._save_case(choose_path=True)

    def _save_case(self, *, choose_path=False):
        if not self._case_idle():
            return False
        self._update_case_notes()
        path = self._case_path
        if choose_path or not path:
            current = Path(path) if path else None
            dialog = {'initialdir': str(current.parent), 'initialfile': current.name} if current else {}
            path = filedialog.asksaveasfilename(
                parent=self, defaultextension='.mesa.json',
                filetypes=[(message('Mesa investigation', 'Mesa araştırması'), '*.mesa.json')], **dialog,
            )
        if not path:
            return False
        try:
            save_case(path, self._case)
            self._case_path = path
            self._case_saved_digest = self._case_digest()
            self.print_to_terminal(f'  [+] Araştırma kaydedildi: {path}')
            return True
        except (OSError, ValueError) as exc:
            messagebox.showerror(message('Could not save', 'Kaydedilemedi'), str(exc), parent=self)
            return False

    def _export_case(self):
        from utils.research import export_case_html
        self._update_case_notes()
        path = filedialog.asksaveasfilename(parent=self, defaultextension='.html', filetypes=[('HTML rapor', '*.html')])
        if path:
            try:
                export_case_html(path, self._case)
            except (OSError, ValueError) as exc:
                messagebox.showerror(message('Could not create report', 'Rapor oluşturulamadı'), str(exc), parent=self)

    def _export_share_summary(self):
        from utils.reporter import export_to_html
        from utils.share_summary import build_share_summary

        title = message("Share summary", "Paylaşım özeti")
        path = filedialog.asksaveasfilename(
            parent=self, title=title, initialfile="mesa-share.html", defaultextension=".html",
            filetypes=[(message("HTML report", "HTML raporu"), "*.html")],
        )
        if not path:
            return
        try:
            output = Path(path)
            if output.suffix.casefold() != ".html" or (
                self._case_path and output.resolve() == Path(self._case_path).resolve()
            ):
                raise ValueError(message("Choose a separate .html file.", "Ayrı bir .html dosyası seçin."))
            summary = build_share_summary(self._case, include_dates=False)
            if not export_to_html({"share_summary": summary}, str(output)):
                raise OSError(message("Could not save the sharing summary.", "Paylaşım özeti kaydedilemedi."))
        except (OSError, ValueError, RuntimeError) as exc:
            messagebox.showerror(title, str(exc), parent=self)
            return
        self.print_to_terminal(message("Sharing summary saved.", "Paylaşım özeti kaydedildi."))

    def _toggle_scan_pause(self):
        control = self.__dict__.get('_scan_control')
        if not control or not self._scan_active:
            return
        if control.paused.is_set():
            control.paused.clear()
            self.pause_scan_button.configure(text=message('Pause', 'Beklet'))
        else:
            control.paused.set()
            self.pause_scan_button.configure(text=message('Resume', 'Devam et'))

    def _stop_scan(self):
        control = self.__dict__.get('_scan_control')
        if control:
            control.stopped.set()

    def _tick_scan_control(self):
        if self._closing.is_set():
            return
        control = self.__dict__.get('_scan_control')
        if control:
            snapshot = control.snapshot()
            jobs = snapshot['jobs']
            counts = {state: sum(j['state'] == state for j in jobs) for state in ('waiting', 'running', 'done', 'stopped')}
            title = f"{snapshot['elapsed']} sn · Bekleyen {counts['waiting']} · Çalışan {counts['running']} · Tamamlanan {counts['done']} · Durdurulan {counts['stopped']}"
            if snapshot['paused']:
                title += message('\nPaused. Running checks can finish before the scan resumes.', '\nBekletiliyor: çalışan kontroller tamamlanır, yeni kontrol başlamaz.')
            lines = [title, '', *[f"{j['name']} · {j['state']} · {j['seconds']} sn" for j in jobs]]
            for row in self.__dict__.get('_raw_results', []):
                if row.get('unknown_cause') or row.get('diagnostic_cause'):
                    lines.append(f"{row.get('platform') or row.get('service')} · {row.get('unknown_cause') or row.get('diagnostic_cause')}")
            self._set_box(self.control_box, '\n'.join(lines))
            if self.__dict__.get('_scan_active'):
                self.scan_status.configure(text=f"{snapshot['elapsed']} sn · {counts['done']} tamamlandı · {counts['waiting']} bekliyor" + (' · Bekletiliyor' if snapshot['paused'] else ''))
        self.after(500, self._tick_scan_control)

    def _retry_scan(self, failures):
        if not self._case_idle():
            return
        scan = self._selected_case_scan()
        if not scan or scan['kind'] not in ('username', 'email'):
            self.print_to_terminal(message('  [i] Select a username or email scan to resume.', '  [i] Sürdürmek için kullanıcı adı veya e-posta taraması seçin.'))
            return
        initial_target = scan['target']
        selected = [r for r in scan['rows'] if (str(r.get('status', '')).lower() in ('unknown', 'error', 'not_configured')
                    if failures else r.get('unknown_cause') == 'cancelled')]
        names = {str(r.get('platform') or r.get('service')) for r in selected}
        if not names:
            self.print_to_terminal(message('  [i] There are no checks to retry in the selected scan.', '  [i] Seçilen taramada yeniden denenebilecek kontrol yok.'))
            return
        self._prepare_scan_context(scan['kind'], scan['target'], scan['profile'])
        self._begin_scan_results(len(scan['rows']), 'Yeniden deneme')
        self._only_platforms = names
        if scan['kind'] == 'username':
            self._only_queries = [(str(r.get('platform')), r.get('queried_username') or initial_target) for r in selected]
        self.osint_entry.delete(0, 'end')
        self.osint_entry.insert(0, scan['target'])
        self.profile_var.set(scan['profile'])
        self._retry_base = list(scan['rows'])
        for row in scan['rows']:
            self._receive_scan_result(row)
        self.tabview.set('OSINT')
        worker = self.do_username_osint if scan['kind'] == 'username' else self.do_email_osint
        self.run_in_thread(worker, scan['target'], scan['profile'])

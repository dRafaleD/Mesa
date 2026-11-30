"""Mesa's terminal-only visual boot and bounded, explicit action menu."""
import os
import platform
import sys
import time

from rich import box
from rich.console import Group
from rich.live import Live
from rich.panel import Panel
from rich.styled import Styled
from rich.table import Table
from rich.text import Text

from utils.language import message
from utils.branding import ACCENT, BORDER, BRIGHT, COMPACT_MASK, FOREGROUND, INK, MASK, MUTED


WORDMARK = (
    ' __  __ _____ ____    _    ',
    '|  \\/  | ____/ ___|  / \\   ',
    '| |\\/| |  _| \\___ \\ / _ \\  ',
    '| |  | | |___ ___) / ___ \\ ',
    '|_|  |_|_____|____/_/   \\_\\ ',
)

CHOICES = {
    '1': ('Kullanıcı adı', '--username', 'Kullanıcı adı'),
    '2': ('E-posta', '--email', 'E-posta adresi'),
    '3': ('Alan adı', '--domain', 'Alan adı (example.com)'),
    '4': ('Web geçmişi', '--web-history', 'Alan adı (example.com)'),
    '5': ('Marka adayları', '--brand-research', 'Markanın alan adı'),
    '6': ('Kurum bağlantıları', '--organization', 'Kurumun alan adı'),
    '7': ('Bahsedilme', '--mentions', 'Marka veya kurum adı'),
    '8': ('Platform sağlığı', '--health-check', None),
    '9': ('Grafik arayüz', '--gui', None),
}


MENU_LABELS = {'Kullanıcı adı': 'Username', 'E-posta': 'Email', 'Alan adı': 'Domain', 'Web geçmişi': 'Web history', 'Marka adayları': 'Brand candidates', 'Kurum bağlantıları': 'Organization links', 'Bahsedilme': 'Public mentions', 'Platform sağlığı': 'Platform health', 'Grafik arayüz': 'Desktop interface', 'E-posta adresi': 'Email address', 'Alan adı (example.com)': 'Domain (example.com)', 'Markanın alan adı': 'Brand domain', 'Kurumun alan adı': 'Organization domain', 'Marka veya kurum adı': 'Brand or organization'}


def localized_choices():
    return {
        key: (message(MENU_LABELS[label], label), flag, message(MENU_LABELS[prompt], prompt) if prompt else None)
        for key, (label, flag, prompt) in CHOICES.items()
    }


def interactive(console):
    return bool(console.is_terminal and sys.stdin.isatty() and not console.is_dumb_terminal)


def animation_enabled(console, no_animation=False):
    return (interactive(console) and console.size.width >= 60 and console.size.height >= 22
            and not no_animation and not console.no_color
            and not any(name in os.environ for name in ('NO_COLOR', 'MESA_NO_ANIMATION', 'TRACKHER_NO_ANIMATION'))
            and os.environ.get('TERM') != 'dumb')


def compose_home(console, version, username_count, email_count):
    """Fit the same information to wide, short and narrow terminals."""
    width = min(console.size.width, 108)
    height = console.size.height
    narrow = width < 68
    portrait = MASK if width >= 82 and height >= 31 else COMPACT_MASK
    show_portrait = (not narrow and height >= 22) or (width >= 48 and height >= 36)
    hero = Table.grid(padding=(0, 2), collapse_padding=True)
    if show_portrait and not narrow:
        hero.add_column(no_wrap=True, vertical="middle")
    hero.add_column(vertical="middle")

    info = Text(style=FOREGROUND)
    if width >= 82 and height >= 31:
        info.append("\n".join(WORDMARK) + "\n", style=ACCENT)
    info.append(f"mesa@local  v{version}\n", style=f"bold {ACCENT}")
    info.append("─" * 27 + "\n", style=BORDER)
    details = (
        (message('Tool', 'Araç'), message("Digital Footprint OSINT", "Dijital ayak izi OSINT")),
        (message('System', 'Sistem'), f"{platform.system()} / {platform.machine()}"),
        ("Runtime", f"Python {platform.python_version()}"),
        (message('Catalog', 'Katalog'), message("{users} platforms / {emails} services", "{users} platform / {emails} servis", users=username_count, emails=email_count)),
        (message('Mode', 'Mod'), message('Open-source intelligence', 'Açık kaynak OSINT')),
        (message('Report', 'Rapor'), "HTML / JSON"),
    )
    for label, value in details:
        info.append(f"{label:<8}", style=ACCENT)
        info.append(value + "\n")

    if show_portrait:
        emblem = Text("\n".join(portrait), style=ACCENT, justify="center" if narrow else "left")
        if narrow:
            hero.add_row(emblem)
            hero.add_row(info)
        else:
            hero.add_row(emblem, info)
    else:
        hero.add_row(info)
    title = Text("MESA", style=f"bold {ACCENT}")
    header = Panel(hero, title=title, title_align="left",
                   subtitle=Text(message('DIGITAL FOOTPRINT OSINT', 'DİJİTAL AYAK İZİ & GİZLİLİK'), style=MUTED),
                   border_style=BORDER, box=box.ROUNDED, padding=(0, 1), width=width)
    menu = Table.grid(expand=True, padding=(0, 2))
    menu.add_column(ratio=1)
    if not narrow:
        menu.add_column(ratio=1)
    entries = []
    for key, (label, _, _) in localized_choices().items():
        color = ACCENT if int(key) <= 3 else MUTED
        text = Text(f'[{key}] ', style=f'bold {color}')
        text.append(label, style=FOREGROUND)
        entries.append(text)
    entries.append(Text(message('[0] Exit    [?] Help', '[0] Çıkış    [?] Yardım'), style=MUTED))
    if narrow:
        for entry in entries:
            menu.add_row(entry)
    else:
        for i in range(5):
            menu.add_row(entries[i], entries[i + 5])
    actions = Panel(menu, title=Text(message('MAIN MENU', 'ANA MENÜ'), style=f'bold {ACCENT}'), border_style=BORDER,
                    box=box.ROUNDED, padding=(0, 1), width=width)
    footer = Text('mesa --help  ·  mesa --gui  ·  --no-animation\n', style=MUTED)
    footer.append('mesa@osint ~ $', style=f'bold {ACCENT}')
    return Styled(Group(header, actions, footer), f"on {INK}")


def reveal_dots(character, progress, phase):
    """Expose only dots that belong to the final portrait glyph."""
    mask = ord(character) - 0x2800
    visible = 0
    for bit in range(8):
        threshold = ((bit * 37 + phase) % 89 + 1) / 90
        if progress >= threshold:
            visible |= mask & (1 << bit)
    return chr(0x2800 + visible) if visible else " "


def play_boot(console, screen, *, frames=40, duration=2.15):
    """Sweep, expose the portrait dots, and settle into the static home."""
    lines = console.render_lines(screen, console.options, pad=False)
    if len(lines) >= console.size.height:
        return
    plain = ["".join(segment.text for segment in line) for line in lines]
    with Live(console=console, auto_refresh=False, transient=True, vertical_overflow="crop") as live:
        for frame in range(frames):
            position = frame / max(frames - 1, 1)
            if position >= 0.90:
                live.update(screen, refresh=True)
            else:
                beam = int(position * (len(plain) + 5) / 0.85)
                text = Text(style=f"on {INK}")
                for row, line in enumerate(plain):
                    age = beam - row
                    if age < -1:
                        rendered, style = " " * len(line), MUTED
                    elif age > 4:
                        rendered, style = line, FOREGROUND
                    else:
                        progress = max(0, age + 1) / 5
                        rendered = "".join(
                            reveal_dots(char, progress, row * 11 + column * 7)
                            if 0x2800 <= ord(char) <= 0x28FF else
                            char if not char.isalnum() or age >= 2 else
                            ".:+01"[(row + column + frame) % 5]
                            for column, char in enumerate(line)
                        )
                        style = f"bold {BRIGHT}" if age <= 1 else MUTED
                    text.append(rendered + "\n", style=style)
                live.update(text, refresh=True)
            time.sleep(duration / frames)


def show_home(console, version, username_count, email_count, *, no_animation=False):
    screen = compose_home(console, version, username_count, email_count)
    if animation_enabled(console, no_animation):
        play_boot(console, screen)
    console.print(screen)


def run_menu(console, execute, *, redraw, read=None):
    """Only fixed argv lists are dispatched; user input is never a shell command."""
    if not interactive(console):
        return
    if read is None:
        read = console.input
    try:
        while True:
            choice = read(f'[bold {ACCENT}]mesa › [/]').strip().lower()
            if choice in ('0', 'q', 'quit', 'exit', 'çıkış'):
                return
            if choice in ('?', 'h', 'help', 'yardım'):
                command = ['--help']
            elif choice in CHOICES:
                _, flag, prompt = localized_choices()[choice]
                command = [flag, '--no-animation', '--no-banner']
                if prompt:
                    value = read(prompt + ': ').strip()
                    if not value:
                        continue
                    command = [flag, value, '--no-animation', '--no-banner']
            else:
                console.print('1–9 arasında seçim yapın; yardım için ?, çıkış için 0.', style=MUTED)
                continue
            try:
                execute(command)
            except SystemExit as exc:
                if exc.code not in (None, 0):
                    console.print(message('The action failed. Review the message above.', 'İşlem tamamlanamadı; yukarıdaki açıklamayı inceleyin.'), style='#e7bd72')
            read('\nAna menü için Enter…')
            redraw()
    except (EOFError, KeyboardInterrupt):
        console.print()

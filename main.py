#!/usr/bin/env python3
"""
Mesa command-line interface.

Research public sources and review evidence behind OSINT findings.
"""

from __future__ import annotations

import argparse
import logging
import sys
from typing import Any

from utils import __version__
from utils.app_logging import configure_logging, get_logger, safe_log
from utils.display import (
    console,
    print_correlation_summary,
    print_email_results,
    print_platform_health_summary,
    print_error,
    print_info,
    print_risk_summary,
    print_remediation_summary,
    print_scan_diff,
    print_section,
    print_success,
    print_warning,
    show_banner,
    show_home_screen,
)
from utils.correlation import build_identity_correlation
from utils.helpers import is_valid_email, is_valid_username_query
from utils.history import clear_scan_history, save_and_diff_scan
from utils.language import language, message, using_language
from utils.risk import compute_risk
from utils.remediation import build_remediation_report
from utils.profiles import (
    DEFAULT_SCAN_PROFILE,
    PROFILE_ORDER,
    normalize_scan_profile,
    profile_allows_email,
    profile_allows_username,
    profile_description,
    profile_request_policy_description,
)
from utils.platform_health import run_platform_health_check
from utils.runtime import validate_runtime


def build_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="mesa",
        allow_abbrev=False,
        description=(
            message('Mesa\n    Public-source OSINT and exposure reporting for Windows, macOS, and Linux.', 'Mesa\n    Windows, macOS ve Linux için açık kaynak istihbaratı ve görünürlük raporları.')
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            message("Examples:\n", "Örnekler:\n")
            +
            "  %(prog)s case-check case.mesa.json --strict\n"
            "  %(prog)s case-compare case.mesa.json 1 3 --json\n"
            "  %(prog)s case-find example first.mesa.json second.mesa.json\n"
            "  %(prog)s case-sources case.mesa.json --json\n"
            "  %(prog)s case-fingerprint case.mesa.json --json\n"
            "  %(prog)s case-scans case.mesa.json --stopped\n"
            "  %(prog)s case-queue case.mesa.json --state stale --json\n"
            "  %(prog)s case-timeline case.mesa.json --csv\n"
            "  %(prog)s case-overview case.mesa.json --json\n"
            "  %(prog)s share report.json --json\n"
            "  %(prog)s inventory inventory.json domain-report.json --json\n"
            "  %(prog)s --email user@example.com\n"
            "  %(prog)s --username username\n"
            "  %(prog)s --profile quick --username username\n"
            "  %(prog)s --profile standard --email user@example.com\n"
            "  %(prog)s --profile deep --username username\n"
            "  %(prog)s --username username --search-dork\n"
            + message("\nProfiles:\n", "\nProfiller:\n")
            +
            "  quick        Verified sources; up to 6 concurrent requests; 0.5s/site baseline.\n"
            "  standard     Balanced coverage; up to 4 concurrent requests; 1s/site baseline.\n"
            "  deep         Full coverage; up to 2 concurrent requests; 2s/site baseline;\n"
            "               sensitive sites may use 5-10s/site.\n"
            "  username-only / email-only  Restrict the scan type with standard pacing.\n"
        ),
    )

    osint_group = parser.add_argument_group(
        "OSINT",
        message('Investigate targets using public email, username, and web sources.', 'Herkese açık e-posta, kullanıcı adı ve web kaynaklarını incele.'),
    )
    osint_group.add_argument(
        "--email",
        "-e",
        type=str,
        metavar="EMAIL",
        help=message('Email address to scan', 'Taranacak e-posta adresi'),
    )
    osint_group.add_argument(
        "--username",
        "-u",
        type=str,
        metavar="USERNAME",
        help=message('Username to scan', 'Taranacak kullanıcı adı'),
    )
    osint_group.add_argument(
        "--search-dork",
        action="store_true",
        help=message('Generate search-engine links for an email or username', 'E-posta veya kullanıcı adı için arama bağlantıları oluştur'),
    )
    osint_group.add_argument('--discover-linked', action='store_true', help=message('Check up to 10 declared catalog profile links, one hop only', 'Katalogdaki en fazla 10 doğrudan profil bağlantısını kontrol et'))
    osint_group.add_argument('--domain', metavar='DOMAIN', help=message('Research a public domain through DNS and authoritative RDAP', 'Herkese açık alan adını DNS ve yetkili RDAP ile araştır'))
    osint_group.add_argument('--web-history', metavar='DOMAIN', help=message('List archived website captures with dates and source links', 'Arşivlenmiş sayfaları tarih ve kaynak bağlantılarıyla listele'))
    osint_group.add_argument('--brand-research', metavar='DOMAIN', help=message('Find passive certificate-based lookalike candidates; not verified impersonation', 'Sertifika kayıtlarında benzer alan adı adayları bul'))
    osint_group.add_argument('--organization', metavar='DOMAIN', help=message('Extract public references from the organization homepage', 'Kurumun ana sayfasındaki herkese açık referansları çıkar'))
    osint_group.add_argument('--mentions', metavar='QUERY', help=message('Find public news mentions; relevance requires review', 'Açık haber kaynaklarında bahsedilmeleri bul'))
    osint_group.add_argument('--passive-subdomains', action='store_true', help=message('Include certificate-log subdomain candidates with --domain', '--domain ile sertifika kayıtlarındaki alt alan adaylarını ekle'))
    osint_group.add_argument('--validate-sites', action='store_true', help=message('Validate configured public reference/negative pairs; cache lasts 24 hours', 'Referans ve negatif kontrol çiftlerini doğrula (24 saat önbellek)'))
    osint_group.add_argument(
        "--show-manual",
        action="store_true",
        help=message('Show services that require manual email investigation', 'Elle inceleme gerektiren e-posta servislerini göster'),
    )
    osint_group.add_argument(
        "--show-actions",
        action="store_true",
        help=message('Show detailed remediation and privacy action links', 'Gizlilik ve iyileştirme bağlantılarını göster'),
    )
    osint_group.add_argument(
        "--profile",
        type=str,
        choices=list(PROFILE_ORDER),
        default=DEFAULT_SCAN_PROFILE,
        help=message('Choose a scan profile: quick, standard, deep, username-only, or email-only', 'Tarama profili seç: quick, standard, deep, username-only veya email-only'),
    )
    osint_group.add_argument(
        "--health-check",
        action="store_true",
        help=message('Check platform and detector health using schema checks', 'Platformları ve doğrulama kurallarını şemaya göre kontrol et'),
    )
    osint_group.add_argument(
        "--health-check-live",
        action="store_true",
        help=message('Also run safe live probes during the platform health check', 'Platform sağlığı kontrolüne canlı sorguları ekle'),
    )

    general_group = parser.add_argument_group(message('General Options', 'Genel seçenekler'))
    general_group.add_argument("--lang", choices=("en", "tr"), help=message("Interface language", "Arayüz dili"))
    general_group.add_argument('--menu', action='store_true', help=message('Open the interactive terminal menu (TTY only)', 'Etkileşimli terminal menüsünü aç'))
    general_group.add_argument('--no-animation', action='store_true', help=message('Disable the cosmetic terminal boot', 'Terminal açılış animasyonunu kapat'))
    general_group.add_argument('--no-color', action='store_true', help=message('Disable terminal colors', 'Terminal renklerini kapat'))
    general_group.add_argument(
        "--version",
        action="version",
        version=f"Mesa {__version__}",
        help=message('Show the version and exit', 'Sürümü göster ve çık'),
    )
    general_group.add_argument(
        "--dry-run",
        "-d",
        action="store_true",
        help=message('Preview --clear-history without deleting stored scans', 'Tarama kayıtlarını silmeden --clear-history işlemini önizle'),
    )
    general_group.add_argument(
        "--yes",
        "-y",
        action="store_true",
        help=message('Confirm deletion of local Mesa scan history', 'Yerel Mesa geçmişinin silinmesini onayla'),
    )
    general_group.add_argument(
        "--report",
        "-r",
        type=str,
        metavar="FORMAT",
        choices=["html", "json"],
        help=message('Write results as HTML or JSON', 'Sonuçları HTML veya JSON olarak yaz'),
    )
    general_group.add_argument(
        "--gui",
        action="store_true",
        help=message('Launch the graphical interface', 'Grafik arayüzü aç'),
    )
    general_group.add_argument(
        "--no-banner",
        action="store_true",
        help=message('Hide the startup banner', 'Açılış bannerını gizle'),
    )
    general_group.add_argument(
        "--no-history",
        action="store_true",
        help=message('Disable local scan history and diff comparisons', 'Yerel geçmişi ve karşılaştırmaları kapat'),
    )
    general_group.add_argument(
        "--clear-history",
        action="store_true",
        help=message('Safely clear local scan history', 'Yerel tarama geçmişini temizle'),
    )

    return parser


def confirm_destructive_action(args: argparse.Namespace) -> bool:
    """Ask for confirmation before clearing Mesa scan history."""
    if not args.clear_history or args.dry_run or args.yes:
        return True

    if not sys.stdin.isatty():
        print_error(message('Permanent operation not confirmed. Use --dry-run first or explicitly add --yes.', 'İşlem onaylanmadı. Önce --dry-run kullanın veya --yes ekleyin.'))
        return False

    try:
        answer = input(message('Clear locally stored Mesa scan history? [y/N]: ', 'Yerel Mesa geçmişi silinsin mi? [e/H]: '))
    except (EOFError, KeyboardInterrupt):
        console.print()
        return False

    accepted = {"e", "evet", "y", "yes"} if language() == "tr" else {"y", "yes"}
    if answer.strip().casefold() in accepted:
        return True
    print_warning(message('Operation cancelled by the user.', 'İşlem kullanıcı tarafından iptal edildi.'))
    return False


def handle_email(email: str, *, show_manual: bool = False, profile: str = DEFAULT_SCAN_PROFILE) -> dict:
    """Run an email OSINT scan."""
    if not is_valid_email(email):
        print_error(message("Invalid email format: {email}", "Geçersiz e-posta biçimi: {email}", email=email))
        sys.exit(1)

    print_section(message('Email OSINT', 'E-posta OSINT'))
    print_info(message("Scanning: [bold]{target}[/bold]", "Taranıyor: [bold]{target}[/bold]", target=email))
    console.print()

    from osint.checker import run_email_check
    from osint.services import ACCOUNT_PLATFORMS, BREACH_PLATFORMS
    from utils.profiles import select_email_platforms

    account_platforms, breach_platforms = select_email_platforms(
        profile,
        ACCOUNT_PLATFORMS,
        BREACH_PLATFORMS,
    )
    print_info(
        f"Profil: [bold]{profile}[/bold] - {profile_description(profile)}"
    )
    print_info(f"Ag politikasi: {profile_request_policy_description(profile)}")
    print_info(
        f"Email catalog: [bold]{len(account_platforms)}[/bold] account services; "
        f"[bold]{sum(1 for item in account_platforms if item.get('check', 'manual') != 'manual')}[/bold] "
        "side-effect-free automatic detectors; "
        f"[bold]{len(breach_platforms)}[/bold] breach providers; "
        f"[bold]{len(ACCOUNT_PLATFORMS) - len(account_platforms)}[/bold] account services excluded."
    )

    results = run_email_check(email, profile=profile)
    print_email_results(email, results, show_manual=show_manual)
    return {"target": email, "results": results}


def handle_username(username: str, *, profile: str = DEFAULT_SCAN_PROFILE, discover_links: bool = False) -> dict:
    """Run a username OSINT scan."""
    if is_valid_email(username):
        print_error(message('This input looks like an email address. Use --email instead.', 'Bu girdi bir e-posta adresine benziyor. --email kullanın.'))
        sys.exit(1)
    if not is_valid_username_query(username):
        print_error(message('Username must contain 1-100 printable characters.', 'Kullanıcı adı 1–100 yazdırılabilir karakter içermeli.'))
        sys.exit(1)

    print_section(message('Username OSINT', 'Kullanıcı adı OSINT'))
    print_info(message("Scanning: [bold]{target}[/bold]", "Taranıyor: [bold]{target}[/bold]", target=username))
    console.print()

    from osint.username_checker import USERNAME_PLATFORMS, run_username_check
    from utils.display import print_username_results
    from utils.profiles import select_username_platforms

    selected_platforms = select_username_platforms(profile, USERNAME_PLATFORMS)
    print_info(f"Profil: [bold]{profile}[/bold] - {profile_description(profile)}")
    print_info(f"Ag politikasi: {profile_request_policy_description(profile)}")
    print_info(
        f"Username catalog: [bold]{len(selected_platforms)}[/bold] platforms selected; "
        f"[bold]{len(USERNAME_PLATFORMS) - len(selected_platforms)}[/bold] platforms excluded."
    )

    results = run_username_check(username, profile=profile, **({'discover_links': True} if discover_links else {}))
    print_username_results(username, results)
    return {"target": username, "results": results}


def handle_dork(target: str) -> dict:
    """Generate search engine dork links."""
    print_section(message('Search Dork Results', 'Arama bağlantıları'))
    from osint.dorking import generate_dorks
    from utils.display import print_dork_results

    dorks = generate_dorks(target)
    print_dork_results(target, dorks)
    return {"target": target, "dorks": dorks}


def launch_gui(logger: logging.Logger, parser: argparse.ArgumentParser) -> None:
    """Launch the existing GUI as an explicit mode."""
    try:
        import gui

        app = gui.MesaApp()
        app.mainloop()
    except ImportError:
        safe_log(logger, logging.ERROR, "GUI import failed")
        show_banner()
        parser.print_help()
        print_error(message('\nGUI modules could not be loaded. You may need to install requirements.txt.', '\nGrafik arayüz bileşenleri yüklenemedi. requirements.txt dosyasındaki bağımlılıkları kurmanız gerekebilir.'))
        sys.exit(1)
    except Exception as exc:
        safe_log(logger, logging.ERROR, "GUI startup failed: %s", exc)
        show_banner()
        parser.print_help()
        print_error(f"\nGUI could not start: {exc}. You can use the CLI options instead.")
        sys.exit(1)


def _validate_html_destination(output, *inputs):
    if output.suffix.casefold() != ".html":
        raise ValueError(message("Choose an .html output file.", ".html uzantılı bir çıktı dosyası seçin."))
    if output.resolve() in {path.resolve() for path in inputs}:
        raise ValueError(message("Choose an output different from the inputs.",
                                 "Girdi dosyalarından farklı bir çıktı dosyası seçin."))


def _run_inventory(arguments) -> int:
    import json
    from pathlib import Path

    from utils.asset_inventory import compare_inventory_files, inventory_text

    parser = argparse.ArgumentParser(
        prog="mesa inventory",
        description=message("Compare your asset inventory with a saved domain report.",
                            "Varlık envanterinizi kayıtlı bir alan adı raporuyla karşılaştırın."),
        allow_abbrev=False,
    )
    parser.add_argument("inventory", type=Path, help=message("Local inventory JSON or CSV", "Yerel envanter JSON veya CSV dosyası"))
    parser.add_argument("domain_report", type=Path, help=message("Saved domain report JSON", "Kayıtlı alan adı JSON raporu"))
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--json", action="store_true", help=message("Print JSON", "JSON yazdır"))
    output.add_argument("--html", type=Path, metavar="FILE", help=message("Save an HTML report", "HTML raporu kaydet"))
    args = parser.parse_args(arguments)
    try:
        if args.html:
            _validate_html_destination(args.html, args.inventory, args.domain_report)
        result = compare_inventory_files(args.inventory, args.domain_report)
    except (OSError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))

    if args.json:
        print(json.dumps(result, ensure_ascii=True, indent=2))
    elif args.html:
        from utils.reporter import export_to_html

        return int(not export_to_html({"asset_inventory": result}, str(args.html)))
    else:
        console.print(inventory_text(result), markup=False)
    return 0


def _run_share(arguments) -> int:
    import csv
    import json
    from pathlib import Path

    from utils.share_summary import STATUSES, load_share_summary, summary_lines

    parser = argparse.ArgumentParser(
        prog="mesa share",
        description=message("Summarize a saved case or scan report without identifiers.",
                            "Kayıtlı vaka veya tarama raporunu kimlik bilgisi olmadan özetleyin."),
        allow_abbrev=False,
    )
    parser.add_argument("input", type=Path, help=message("Mesa case or report JSON", "Mesa vaka veya rapor JSON dosyası"))
    outputs = parser.add_mutually_exclusive_group()
    outputs.add_argument("--json", action="store_true", help=message("Print JSON", "JSON yazdır"))
    outputs.add_argument("--csv", action="store_true", help=message("Print CSV counts by scan type", "Tarama türüne göre sayıları CSV yazdır"))
    outputs.add_argument("--html", type=Path, metavar="FILE", help=message("Save an HTML report", "HTML raporu kaydet"))
    parser.add_argument("--no-dates", action="store_true",
                        help=message("Omit the month range", "Ay aralığını çıkar"))
    args = parser.parse_args(arguments)
    try:
        if args.html:
            _validate_html_destination(args.html, args.input)
        summary = load_share_summary(args.input, include_dates=not args.no_dates)
    except (OSError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))

    if args.html:
        from utils.reporter import export_to_html

        return int(not export_to_html({"share_summary": summary}, str(args.html)))
    if args.json:
        print(json.dumps(summary, indent=2))
    elif args.csv:
        writer = csv.writer(sys.stdout, lineterminator="\n")
        writer.writerow(("kind", "scans", "stopped_scans", *STATUSES))
        for kind, group in summary["by_kind"].items():
            writer.writerow((kind, group["scans"], group["stopped_scans"], *(group["statuses"][key] for key in STATUSES)))
    else:
        console.print("\n".join(summary_lines(summary)), markup=False)
    return 0


def _run_case_check(arguments) -> int:
    import json
    from pathlib import Path

    from utils.case_check import case_check_text, check_case
    from utils.research import load_case

    parser = argparse.ArgumentParser(
        prog="mesa case-check",
        description=message("Check a local case and its saved reviews.", "Yerel vakayı ve kayıtlı incelemelerini kontrol edin."),
        allow_abbrev=False,
    )
    parser.add_argument("case", type=Path, help=message("Mesa case JSON", "Mesa vaka JSON dosyası"))
    parser.add_argument("--json", action="store_true", help=message("Print JSON", "JSON yazdır"))
    parser.add_argument("--strict", action="store_true",
                        help=message("Return exit code 1 when attention is needed", "İnceleme gerekiyorsa çıkış kodu 1 döndür"))
    args = parser.parse_args(arguments)
    try:
        if not args.case.is_file():
            raise ValueError(message("Choose a readable Mesa case.", "Okunabilir bir Mesa vakası seçin."))
        result = check_case(load_case(args.case))
    except (OSError, ValueError, TypeError) as exc:
        parser.error(str(exc))

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        console.print(case_check_text(result), markup=False)
    return int(args.strict and result["status"] == "attention")


def _run_case_compare(arguments) -> int:
    import json
    from pathlib import Path

    from utils.case_compare import case_comparison_text, compare_case_scans
    from utils.research import load_case

    parser = argparse.ArgumentParser(
        prog="mesa case-compare",
        description=message("Compare two scans in a local case.", "Yerel vakadaki iki taramayı karşılaştırın."),
        allow_abbrev=False,
    )
    parser.add_argument("case", type=Path, help=message("Mesa case JSON", "Mesa vaka JSON dosyası"))
    parser.add_argument("before", type=int, help=message("Earlier scan number", "Önceki tarama numarası"))
    parser.add_argument("after", type=int, help=message("Later scan number", "Sonraki tarama numarası"))
    parser.add_argument("--json", action="store_true", help=message("Print JSON", "JSON yazdır"))
    args = parser.parse_args(arguments)
    try:
        if not args.case.is_file():
            raise ValueError(message("Choose a readable Mesa case.", "Okunabilir bir Mesa vakası seçin."))
        result = compare_case_scans(load_case(args.case), args.before, args.after)
    except (OSError, ValueError, TypeError) as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        console.print(case_comparison_text(result), markup=False)
    return 0


def _run_case_find(arguments) -> int:
    import json
    from pathlib import Path

    from utils.case_find import case_search_text, find_in_cases

    parser = argparse.ArgumentParser(
        prog="mesa case-find",
        description=message("Find observations in saved cases offline.", "Kayıtlı vakalardaki gözlemleri çevrimdışı arayın."),
        allow_abbrev=False,
    )
    parser.add_argument("query", help=message("Search phrase", "Arama ifadesi"))
    parser.add_argument("cases", type=Path, nargs="+", metavar="CASE")
    parser.add_argument("--json", action="store_true", help=message("Print JSON", "JSON yazdır"))
    args = parser.parse_args(arguments)
    try:
        result = find_in_cases(args.query, args.cases)
    except ValueError as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        console.print(case_search_text(result), markup=False)
    return 2 if any(not entry["readable"] for entry in result["files"]) else 0


def _run_case_sources(arguments) -> int:
    import json
    from pathlib import Path

    from utils.case_sources import case_sources, case_sources_text
    from utils.research import load_case

    parser = argparse.ArgumentParser(
        prog="mesa case-sources",
        description=message("Review source addresses in a saved case.", "Kayıtlı vakadaki kaynak bağlantılarını inceleyin."),
        allow_abbrev=False,
    )
    parser.add_argument("case", type=Path, help=message("Mesa case JSON", "Mesa vaka JSON dosyası"))
    parser.add_argument("--scan", type=int, help=message("Limit to one scan number", "Bir tarama numarasıyla sınırla"))
    parser.add_argument("--json", action="store_true", help=message("Print JSON", "JSON yazdır"))
    args = parser.parse_args(arguments)
    try:
        if not args.case.is_file():
            raise ValueError(message("Choose a readable Mesa case.", "Okunabilir bir Mesa vakası seçin."))
        result = case_sources(load_case(args.case), args.scan)
    except (OSError, TypeError, ValueError) as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        console.print(case_sources_text(result), markup=False)
    return 0


def _run_case_fingerprint(arguments) -> int:
    import json
    from pathlib import Path

    from utils.case_integrity import case_fingerprint_text, fingerprint_case

    parser = argparse.ArgumentParser(
        prog="mesa case-fingerprint",
        description=message("Calculate or compare the SHA-256 of a saved case.",
                            "Kayıtlı vakanın SHA-256 özetini hesaplayın veya karşılaştırın."),
        allow_abbrev=False,
    )
    parser.add_argument("case", type=Path, help=message("Saved case file", "Kayıtlı vaka dosyası"))
    parser.add_argument("--expect", metavar="SHA256", help=message("Compare with this SHA-256 hash", "Bu SHA-256 özetiyle karşılaştır"))
    parser.add_argument("--json", action="store_true", help=message("Print JSON", "JSON yazdır"))
    args = parser.parse_args(arguments)
    try:
        result = fingerprint_case(args.case, args.expect)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        console.print(case_fingerprint_text(result), markup=False)
    return int(result["matches"] is False)


def _run_case_scans(arguments) -> int:
    import json
    from pathlib import Path

    from utils.case_scan_index import SCAN_KINDS, case_scan_index, case_scan_index_text
    from utils.research import load_case

    parser = argparse.ArgumentParser(
        prog="mesa case-scans",
        description=message("List saved scans and their comparison groups.",
                            "Kayıtlı taramaları ve karşılaştırma gruplarını listeleyin."),
        allow_abbrev=False,
    )
    parser.add_argument("case", type=Path, help=message("Saved case file", "Kayıtlı vaka dosyası"))
    parser.add_argument("--kind", choices=SCAN_KINDS, help=message("Filter by scan type", "Tarama türüne göre filtrele"))
    parser.add_argument("--group", type=int, help=message("Filter by comparison group", "Karşılaştırma grubuna göre filtrele"))
    parser.add_argument("--stopped", action="store_true", help=message("Only stopped scans", "Yalnızca durdurulan taramalar"))
    parser.add_argument("--json", action="store_true", help=message("Print JSON", "JSON yazdır"))
    args = parser.parse_args(arguments)
    try:
        if not args.case.is_file():
            raise ValueError(message("Choose a readable case file.", "Okunabilir bir vaka dosyası seçin."))
        result = case_scan_index(load_case(args.case), kind=args.kind, group=args.group, stopped_only=args.stopped)
    except (OSError, ValueError, TypeError) as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        console.print(case_scan_index_text(result), markup=False)
    return 0


def _run_case_queue(arguments) -> int:
    import csv
    import json
    from pathlib import Path

    from utils.case_queue import PRIORITY_ORDER, QUEUE_STATES, case_queue, case_queue_text
    from utils.research import load_case

    parser = argparse.ArgumentParser(
        prog="mesa case-queue",
        description=message("Find saved observations that need review.", "İnceleme bekleyen kayıtlı gözlemleri bulun."),
        allow_abbrev=False,
    )
    parser.add_argument("case", type=Path, help=message("Saved case file", "Kayıtlı vaka dosyası"))
    parser.add_argument("--state", choices=QUEUE_STATES, help=message("Filter by review state", "İnceleme durumuna göre filtrele"))
    parser.add_argument("--priority", choices=PRIORITY_ORDER, help=message("Filter by priority", "Önceliğe göre filtrele"))
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--json", action="store_true", help=message("Print JSON", "JSON yazdır"))
    output.add_argument("--csv", action="store_true", help=message("Print all matching rows as CSV", "Tüm eşleşen satırları CSV olarak yazdır"))
    args = parser.parse_args(arguments)
    try:
        if not args.case.is_file():
            raise ValueError(message("Choose a readable case file.", "Okunabilir bir vaka dosyası seçin."))
        result = case_queue(load_case(args.case), state=args.state, priority=args.priority, include_all=args.csv)
    except (OSError, TypeError, ValueError) as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(result, indent=2))
    elif args.csv:
        fields = ("scan", "row", "state", "priority", "carried")
        writer = csv.DictWriter(sys.stdout, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for entry in result["locations"]:
            writer.writerow({**entry, "carried": str(entry["carried"]).lower()})
    else:
        console.print(case_queue_text(result), markup=False)
    return 0


def _run_case_timeline(arguments) -> int:
    from pathlib import Path

    from utils.research import TIMELINE_TIME_KINDS, case_timeline, load_case, parse_timeline_day, validate_timeline_range
    from utils.timeline_export import timeline_csv, timeline_json

    def utc_day(value):
        try:
            return parse_timeline_day(value)
        except ValueError as exc:
            raise argparse.ArgumentTypeError(str(exc)) from exc

    parser = argparse.ArgumentParser(
        prog="mesa case-timeline",
        description=message("Export the sourced timeline from a saved case.", "Kayıtlı vakanın kaynaklı zaman çizelgesini dışa aktarın."),
        allow_abbrev=False,
    )
    parser.add_argument("case", type=Path, help=message("Saved case file", "Kayıtlı vaka dosyası"))
    parser.add_argument("--time-kind", choices=TIMELINE_TIME_KINDS,
                        help=message("Filter by the meaning of the event date", "Olay tarihinin türüne göre filtrele"))
    parser.add_argument("--from", dest="from_date", type=utc_day, metavar="YYYY-MM-DD",
                        help=message("First UTC day, inclusive", "İlk UTC günü, dahil"))
    parser.add_argument("--to", dest="to_date", type=utc_day, metavar="YYYY-MM-DD",
                        help=message("Last UTC day, inclusive", "Son UTC günü, dahil"))
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--json", action="store_true", help=message("Print JSON (default)", "JSON yazdır (varsayılan)"))
    output.add_argument("--csv", action="store_true", help=message("Print CSV", "CSV yazdır"))
    args = parser.parse_args(arguments)
    try:
        validate_timeline_range(args.from_date, args.to_date)
        if not args.case.is_file():
            raise ValueError(message("Choose a readable case file.", "Okunabilir bir vaka dosyası seçin."))
        events = case_timeline(load_case(args.case), time_kind=args.time_kind,
                               from_date=args.from_date, to_date=args.to_date)
    except (OSError, TypeError, ValueError) as exc:
        parser.error(str(exc))
    sys.stdout.write(timeline_csv(events) if args.csv else timeline_json(events))
    return 0


def _run_case_overview(arguments) -> int:
    import json
    from pathlib import Path

    from utils.case_overview import case_overview, case_overview_text
    from utils.research import load_case

    parser = argparse.ArgumentParser(
        prog="mesa case-overview",
        description=message("Summarize scan coverage, diagnostics and pending reviews.",
                            "Tarama kapsamını, vaka kontrollerini ve bekleyen incelemeleri özetleyin."),
        allow_abbrev=False,
    )
    parser.add_argument("case", type=Path, help=message("Saved case file", "Kayıtlı vaka dosyası"))
    parser.add_argument("--json", action="store_true", help=message("Print JSON", "JSON yazdır"))
    args = parser.parse_args(arguments)
    try:
        if not args.case.is_file():
            raise ValueError(message("Choose a readable case file.", "Okunabilir bir vaka dosyası seçin."))
        overview = case_overview(load_case(args.case))
    except (OSError, TypeError, ValueError) as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(overview, indent=2))
    else:
        console.print(case_overview_text(overview), markup=False)
    return 0


def main(argv=None) -> None:
    """Main entry point."""
    arguments = sys.argv[1:] if argv is None else list(argv)
    selection = argparse.ArgumentParser(prog="mesa", add_help=False, allow_abbrev=False)
    selection.add_argument("--lang", choices=("en", "tr"), default=language())
    options, action_arguments = selection.parse_known_args(arguments)
    with using_language(options.lang):
        if action_arguments and action_arguments[0] == "inventory":
            sys.exit(_run_inventory(action_arguments[1:]))
        if action_arguments and action_arguments[0] == "share":
            sys.exit(_run_share(action_arguments[1:]))
        if action_arguments and action_arguments[0] == "case-check":
            sys.exit(_run_case_check(action_arguments[1:]))
        if action_arguments and action_arguments[0] == "case-compare":
            sys.exit(_run_case_compare(action_arguments[1:]))
        if action_arguments and action_arguments[0] == "case-find":
            sys.exit(_run_case_find(action_arguments[1:]))
        if action_arguments and action_arguments[0] == "case-sources":
            sys.exit(_run_case_sources(action_arguments[1:]))
        if action_arguments and action_arguments[0] == "case-fingerprint":
            sys.exit(_run_case_fingerprint(action_arguments[1:]))
        if action_arguments and action_arguments[0] == "case-scans":
            sys.exit(_run_case_scans(action_arguments[1:]))
        if action_arguments and action_arguments[0] == "case-queue":
            sys.exit(_run_case_queue(action_arguments[1:]))
        if action_arguments and action_arguments[0] == "case-timeline":
            sys.exit(_run_case_timeline(action_arguments[1:]))
        if action_arguments and action_arguments[0] == "case-overview":
            sys.exit(_run_case_overview(action_arguments[1:]))
        _run(arguments, action_arguments)


def _run(arguments, action_arguments):
    configure_logging()
    logger = get_logger("cli")
    parser = build_parser()
    if hasattr(parser, 'color') and ('--no-color' in arguments or console.no_color):
        parser.color = False
    args = parser.parse_args(arguments)
    if args.menu and any(flag not in ('--menu', '--no-animation', '--no-color', '--no-banner') for flag in action_arguments):
        parser.error(message('--menu cannot be combined with a scan or another action', '--menu bir tarama veya başka bir işlemle birlikte kullanılamaz'))
    if args.no_color:
        console.no_color = True

    if args.email:
        args.email = args.email.strip()
    if args.username:
        args.username = args.username.strip()

    if args.menu or all(flag in ('--no-animation', '--no-color', '--no-banner') for flag in action_arguments):
        from utils.terminal_home import run_menu
        try:
            if not arguments:
                show_home_screen()
            else:
                show_home_screen(no_animation=args.no_animation or args.no_banner)
            run_menu(console, main, redraw=lambda: show_home_screen(no_animation=True))
        except KeyboardInterrupt:
            sys.exit(130)
        sys.exit(0)

    if args.gui:
        launch_gui(logger, parser)
        sys.exit(0)

    intelligence_inputs = {'history': args.web_history, 'brand': args.brand_research,
                           'organization': args.organization, 'mentions': args.mentions}
    has_intelligence = any(intelligence_inputs.values())

    has_action = any(
        [
            args.email,
            args.username,
            args.domain,
            has_intelligence,
            args.validate_sites,
            args.search_dork,
            args.health_check,
            args.health_check_live,
            args.clear_history,
        ]
    )

    if not has_action:
        if not args.no_banner and args.report != 'json':
            show_banner()
        parser.print_help()
        print_error(message('Specify an operation, for example --email, --username, or --domain.', '--email, --username veya --domain gibi bir işlem seçin.'))
        sys.exit(2)

    scan_profile = normalize_scan_profile(args.profile)
    runtime_state = validate_runtime()
    for warning in runtime_state.get("warnings", []):
        print_warning(str(warning))
    if runtime_state.get("warnings"):
        safe_log(logger, logging.WARNING, "Runtime validation warnings: %s", runtime_state.get("warnings"))

    if not args.no_banner and args.report != 'json':
        show_banner()
        print_info(
            f"Scan profile selected: [bold]{scan_profile}[/bold] - "
            f"{profile_description(scan_profile)}"
        )

    if not confirm_destructive_action(args):
        sys.exit(2)

    if args.clear_history:
        if args.dry_run:
            print_info(message('Preview: Mesa would clear locally stored scan history.', 'Önizleme: Mesa yerel tarama geçmişini temizlerdi.'))
            return
        cleared = clear_scan_history()
        print_section(message('Scan History', 'Tarama geçmişi'))
        removed = cleared["removed_files"]
        if cleared["cleared"]:
            print_success(f"Local scan history cleared. Removed {removed} stored entries.")
        else:
            print_error(f"Could not fully clear local scan history. Removed {removed} stored entries.")
        if not any([args.email, args.username, args.domain, has_intelligence, args.validate_sites, args.search_dork]):
            console.print()
            sys.exit(0 if cleared["cleared"] else 1)

    report_data: dict[str, Any] = {}
    report_data["scan_profile"] = scan_profile
    if has_intelligence:
        import asyncio
        import json
        from osint.intelligence import RESEARCH_MODES, research_public, normalize_target
        # Validate every input before contacting a provider.
        try:
            targets = {kind: normalize_target(kind, value) for kind, value in intelligence_inputs.items() if value}
        except ValueError as exc:
            parser.error(str(exc))
        report_data['public_research'] = []
        for kind, target in targets.items():
            rows = asyncio.run(research_public(kind, target))
            report_data['public_research'].append({'kind': kind, 'target': target, 'rows': rows})
            print_section(RESEARCH_MODES[kind])
            console.print(json.dumps(rows, ensure_ascii=False, indent=2), markup=False)
    if args.passive_subdomains and not args.domain:
        parser.error('--passive-subdomains requires --domain')

    if args.domain:
        import asyncio
        import json
        from osint.domain_research import research_domain
        try:
            report_data['domain_research'] = asyncio.run(research_domain(args.domain, enhanced=True, certificates=args.passive_subdomains))
        except ValueError as exc:
            parser.error(str(exc))
        print_section(message('Domain research', 'Alan adı araştırması'))
        console.print(json.dumps(report_data['domain_research'], ensure_ascii=False, indent=2), markup=False)

    if args.health_check or args.health_check_live:
        print_section(message('Platform Health', 'Platform sağlığı'))
        report_data["platform_health"] = run_platform_health_check(live=args.health_check_live)
        print_platform_health_summary(report_data["platform_health"])
    if args.validate_sites:
        report_data['platform_health'] = run_platform_health_check(live=True, reference_only=True)
        print_platform_health_summary(report_data['platform_health'])

    run_email_scan = bool(args.email) and profile_allows_email(scan_profile)
    run_username_scan = bool(args.username) and profile_allows_username(scan_profile)

    if args.email and not run_email_scan:
        print_warning(message('Selected profile does not include email scans; skipping --email input.', 'Seçilen profil e-posta taramasını içermiyor. --email girdisi atlandı.'))
    if args.username and not run_username_scan:
        print_warning(message('Selected profile does not include username scans; skipping --username input.', 'Seçilen profil kullanıcı adı taramasını içermiyor. --username girdisi atlandı.'))

    if (
        not run_email_scan
        and not run_username_scan
        and not any(
            [
                args.search_dork,
                args.domain,
                has_intelligence,
                args.validate_sites,
                args.health_check,
                args.health_check_live,
                args.clear_history,
            ]
        )
    ):
        print_warning(message('Selected profile did not enable any requested OSINT scans.', 'Seçilen profil, istenen OSINT taramalarının hiçbirini etkinleştirmedi.'))
        sys.exit(2)

    if run_email_scan:
        report_data["osint_email"] = handle_email(
            args.email,
            show_manual=args.show_manual,
            profile=scan_profile,
        )

    if run_username_scan:
        report_data["osint_username"] = handle_username(args.username, profile=scan_profile,
            **({'discover_links': True} if args.discover_linked else {}))

    if args.search_dork:
        target = args.email or args.username
        if target:
            report_data["osint_dork"] = handle_dork(target)
        else:
            print_warning(message('Specify --email or --username to generate search dorks.', 'Arama bağlantıları için --email veya --username belirtin.'))

    if any(key in report_data for key in ("osint_email", "osint_username")):
        report_data["risk"] = compute_risk(report_data)
        print_section(message('Risk Score', 'Risk puanı'))
        print_risk_summary(report_data["risk"])
        report_data["scan_history"] = save_and_diff_scan(report_data, enabled=not args.no_history)
        print_section(message('Scan Diff', 'Tarama karşılaştırması'))
        print_scan_diff(report_data["scan_history"])
        report_data["correlation"] = build_identity_correlation(report_data)
        if report_data["correlation"].get("available"):
            print_section(message('Identity Correlation', 'Kimlik korelasyonu'))
            print_correlation_summary(report_data["correlation"])
        report_data["remediation"] = build_remediation_report(report_data)
        if report_data["remediation"].get("available"):
            print_section(message('Remediation / Privacy Actions', 'İyileştirme ve gizlilik adımları'))
            print_remediation_summary(report_data["remediation"], show_details=args.show_actions)

    if args.report and any(
        key in report_data
        for key in ("osint_email", "osint_username", "osint_dork", "platform_health", 'domain_research', 'public_research')
    ):
        from utils.reporter import generate_report

        output_file = f"mesa_report_{args.report}"
        generate_report(report_data, output_file, format_type=args.report)

    console.print()
    print_info("Operation complete.\n")


if __name__ == "__main__":
    main()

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
        description=(
            "Mesa\n"
            "    Public-source OSINT and exposure reporting for Windows, macOS, and Linux."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  %(prog)s --email user@example.com\n"
            "  %(prog)s --username username\n"
            "  %(prog)s --profile quick --username username\n"
            "  %(prog)s --profile standard --email user@example.com\n"
            "  %(prog)s --profile deep --username username\n"
            "  %(prog)s --username username --search-dork\n"
            "\n"
            "Profiles:\n"
            "  quick        Verified sources; up to 6 concurrent requests; 0.5s/site baseline.\n"
            "  standard     Balanced coverage; up to 4 concurrent requests; 1s/site baseline.\n"
            "  deep         Full coverage; up to 2 concurrent requests; 2s/site baseline;\n"
            "               sensitive sites may use 5-10s/site.\n"
            "  username-only / email-only  Restrict the scan type with standard pacing.\n"
        ),
    )

    osint_group = parser.add_argument_group(
        "OSINT",
        "Investigate targets using public email, username, and web sources.",
    )
    osint_group.add_argument(
        "--email",
        "-e",
        type=str,
        metavar="EMAIL",
        help="Email address to scan",
    )
    osint_group.add_argument(
        "--username",
        "-u",
        type=str,
        metavar="USERNAME",
        help="Username to scan",
    )
    osint_group.add_argument(
        "--search-dork",
        action="store_true",
        help="Generate search-engine links for an email or username",
    )
    osint_group.add_argument('--discover-linked', action='store_true', help='Check up to 10 declared catalog profile links, one hop only')
    osint_group.add_argument('--domain', metavar='DOMAIN', help='Research a public domain through DNS and authoritative RDAP')
    osint_group.add_argument('--web-history', metavar='DOMAIN', help='List archived website captures with dates and source links')
    osint_group.add_argument('--brand-research', metavar='DOMAIN', help='Find passive certificate-based lookalike candidates; not verified impersonation')
    osint_group.add_argument('--organization', metavar='DOMAIN', help='Extract public references from the organization homepage')
    osint_group.add_argument('--mentions', metavar='QUERY', help='Find public news mentions; relevance requires review')
    osint_group.add_argument('--passive-subdomains', action='store_true', help='Include certificate-log subdomain candidates with --domain')
    osint_group.add_argument('--validate-sites', action='store_true', help='Validate configured public reference/negative pairs; cache lasts 24 hours')
    osint_group.add_argument(
        "--show-manual",
        action="store_true",
        help="Show services that require manual email investigation",
    )
    osint_group.add_argument(
        "--show-actions",
        action="store_true",
        help="Show detailed remediation and privacy action links",
    )
    osint_group.add_argument(
        "--profile",
        type=str,
        choices=list(PROFILE_ORDER),
        default=DEFAULT_SCAN_PROFILE,
        help="Choose a scan profile: quick, standard, deep, username-only, or email-only",
    )
    osint_group.add_argument(
        "--health-check",
        action="store_true",
        help="Check platform and detector health using schema checks",
    )
    osint_group.add_argument(
        "--health-check-live",
        action="store_true",
        help="Also run safe live probes during the platform health check",
    )

    general_group = parser.add_argument_group("General Options")
    general_group.add_argument('--menu', action='store_true', help='Open the interactive terminal menu (TTY only)')
    general_group.add_argument('--no-animation', action='store_true', help='Disable the cosmetic terminal boot')
    general_group.add_argument('--no-color', action='store_true', help='Disable terminal colors')
    general_group.add_argument(
        "--version",
        action="version",
        version=f"Mesa {__version__}",
        help="Show the version and exit",
    )
    general_group.add_argument(
        "--dry-run",
        "-d",
        action="store_true",
        help="Preview --clear-history without deleting stored scans",
    )
    general_group.add_argument(
        "--yes",
        "-y",
        action="store_true",
        help="Confirm deletion of local Mesa scan history",
    )
    general_group.add_argument(
        "--report",
        "-r",
        type=str,
        metavar="FORMAT",
        choices=["html", "json"],
        help="Write results as HTML or JSON",
    )
    general_group.add_argument(
        "--gui",
        action="store_true",
        help="Launch the graphical interface",
    )
    general_group.add_argument(
        "--no-banner",
        action="store_true",
        help="Hide the startup banner",
    )
    general_group.add_argument(
        "--no-history",
        action="store_true",
        help="Disable local scan history and diff comparisons",
    )
    general_group.add_argument(
        "--clear-history",
        action="store_true",
        help="Safely clear local scan history",
    )

    return parser


def confirm_destructive_action(args: argparse.Namespace) -> bool:
    """Ask for confirmation before clearing Mesa scan history."""
    if not args.clear_history or args.dry_run or args.yes:
        return True

    if not sys.stdin.isatty():
        print_error("Permanent operation not confirmed. Use --dry-run first or explicitly add --yes.")
        return False

    try:
        answer = input("Clear locally stored Mesa scan history? [y/N]: ")
    except (EOFError, KeyboardInterrupt):
        console.print()
        return False

    if answer.strip().casefold() in {"y", "yes"}:
        return True
    print_warning("Operation cancelled by the user.")
    return False


def handle_email(email: str, *, show_manual: bool = False, profile: str = DEFAULT_SCAN_PROFILE) -> dict:
    """Run an email OSINT scan."""
    if not is_valid_email(email):
        print_error(f"Invalid email format: {email}")
        sys.exit(1)

    print_section("Email OSINT")
    print_info(f"Scanning: [bold]{email}[/bold]")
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
        print_error("This input looks like an email address. Use --email instead.")
        sys.exit(1)
    if not is_valid_username_query(username):
        print_error("Username must contain 1-100 printable characters.")
        sys.exit(1)

    print_section("Username OSINT")
    print_info(f"Scanning: [bold]{username}[/bold]")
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
    print_section("Search Dork Results")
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
        print_error("\nGUI modules could not be loaded. You may need to install requirements.txt.")
        sys.exit(1)
    except Exception as exc:
        safe_log(logger, logging.ERROR, "GUI startup failed: %s", exc)
        show_banner()
        parser.print_help()
        print_error(f"\nGUI could not start: {exc}. You can use the CLI options instead.")
        sys.exit(1)


def main(argv=None) -> None:
    """Main entry point."""
    configure_logging()
    logger = get_logger("cli")
    parser = build_parser()
    arguments = sys.argv[1:] if argv is None else list(argv)
    if hasattr(parser, 'color') and ('--no-color' in arguments or console.no_color):
        parser.color = False
    args = parser.parse_args(arguments)
    if args.menu and any(flag not in ('--menu', '--no-animation', '--no-color', '--no-banner') for flag in arguments):
        parser.error('--menu cannot be combined with a scan or another action')
    if args.no_color:
        console.no_color = True

    if args.email:
        args.email = args.email.strip()
    if args.username:
        args.username = args.username.strip()

    if not arguments or args.menu or all(flag in ('--no-animation', '--no-color', '--no-banner') for flag in arguments):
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
        print_error("Specify an operation, for example --email, --username, or --domain.")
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
            print_info("Preview: Mesa would clear locally stored scan history.")
            return
        cleared = clear_scan_history()
        print_section("Scan History")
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
        print_section('Domain research')
        console.print(json.dumps(report_data['domain_research'], ensure_ascii=False, indent=2), markup=False)

    if args.health_check or args.health_check_live:
        print_section("Platform Health")
        report_data["platform_health"] = run_platform_health_check(live=args.health_check_live)
        print_platform_health_summary(report_data["platform_health"])
    if args.validate_sites:
        report_data['platform_health'] = run_platform_health_check(live=True, reference_only=True)
        print_platform_health_summary(report_data['platform_health'])

    run_email_scan = bool(args.email) and profile_allows_email(scan_profile)
    run_username_scan = bool(args.username) and profile_allows_username(scan_profile)

    if args.email and not run_email_scan:
        print_warning("Selected profile does not include email scans; skipping --email input.")
    if args.username and not run_username_scan:
        print_warning("Selected profile does not include username scans; skipping --username input.")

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
        print_warning("Selected profile did not enable any requested OSINT scans.")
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
            print_warning("Specify --email or --username to generate search dorks.")

    if any(key in report_data for key in ("osint_email", "osint_username")):
        report_data["risk"] = compute_risk(report_data)
        print_section("Risk Score")
        print_risk_summary(report_data["risk"])
        report_data["scan_history"] = save_and_diff_scan(report_data, enabled=not args.no_history)
        print_section("Scan Diff")
        print_scan_diff(report_data["scan_history"])
        report_data["correlation"] = build_identity_correlation(report_data)
        if report_data["correlation"].get("available"):
            print_section("Identity Correlation")
            print_correlation_summary(report_data["correlation"])
        report_data["remediation"] = build_remediation_report(report_data)
        if report_data["remediation"].get("available"):
            print_section("Remediation / Privacy Actions")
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

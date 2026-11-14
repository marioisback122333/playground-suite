import argparse
import asyncio
import logging
import sys
import uvicorn

from app.config import HOST, PORT, TELEGRAM_BOT_TOKEN
from app.cloner.engine import WebsiteCloner, export_single_file_html
from app.storage.manager import storage
from app.host.controller import host_controller
from app.bot.bot import create_bot_app
from app.web.server import app as fastapi_app

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("WaybackCloner")


async def run_clone_cli(url: str, depth: int, max_pages: int):
    """Run cloner from command-line."""
    print(f"\n🏛️ Wayback Cloner: Archiving {url} (depth={depth})...\n")

    async def on_progress(msg: str):
        print(f" -> {msg}")

    cloner = WebsiteCloner(
        target_url=url,
        depth=depth,
        max_pages=max_pages,
        progress_cb=on_progress,
    )
    meta = await cloner.clone()
    print("\n✅ Cloning Complete!")
    print(f"Project ID:    {meta.project_id}")
    print(f"Title:         {meta.title}")
    print(f"Original URL:  {meta.original_url}")
    print(f"Total Assets:  {meta.total_assets}")
    print(f"Total Size:    {meta.human_size()}")
    print(f"Archived At:   {meta.human_date()}")
    print(f"View offline:  python main.py host {meta.project_id}\n")


def list_projects_cli():
    projects = storage.list_projects()
    print(f"\n📁 Archived Projects ({len(projects)}):\n")
    if not projects:
        print("  No snapshots found. Clone a site using: python main.py clone <url>")
        return

    for p in projects:
        status = "🟢 HOSTED" if p.is_hosted else "⚪ OFFLINE"
        print(f" • [{status}] {p.project_id}")
        print(f"   Domain:  {p.canonical_domain} ({p.original_url})")
        print(f"   Date:    {p.human_date()} | Size: {p.human_size()} | Assets: {p.total_assets}")
        if p.is_hosted and p.hosted_url:
            print(f"   Live at: {p.hosted_url}")
        print()


async def run_host_cli(project_id: str):
    success, url = await host_controller.start_hosting(project_id)
    if success:
        print(f"\n🚀 Project '{project_id}' is now HOSTED!")
        print(f"🌐 Access URL: {url}")
        print("⚡ Live host server active. Press Ctrl+C to stop.\n")
        config = uvicorn.Config(fastapi_app, host=HOST, port=PORT, log_level="info")
        server = uvicorn.Server(config)
        await server.serve()
    else:
        print(f"\n❌ Error hosting project: {url}\n")


async def run_unhost_cli(project_id: str):
    success = await host_controller.stop_hosting(project_id)
    if success:
        print(f"\n🛑 Project '{project_id}' is now OFFLINE.\n")
    else:
        print(f"\n❌ Project '{project_id}' not found.\n")


def run_export_zip(project_id: str):
    zip_path = storage.create_zip_archive(project_id)
    if zip_path:
        print(f"\n📦 ZIP archive generated: {zip_path}\n")
    else:
        print(f"\n❌ Failed to generate ZIP for {project_id}\n")


def run_export_html(project_id: str):
    html = export_single_file_html(project_id)
    if html:
        out_path = storage.get_project_dir(project_id) / f"{project_id}_single.html"
        out_path.write_text(html, encoding="utf-8")
        print(f"\n📄 Single-file HTML generated: {out_path}\n")
    else:
        print(f"\n❌ Failed to export single-file HTML for {project_id}\n")


def run_web_server():
    print(f"🚀 Starting Wayback Cloner Web Server on http://{HOST}:{PORT}")
    uvicorn.run("app.web.server:app", host=HOST, port=PORT, reload=False)


def run_bot_service():
    bot = create_bot_app()
    if not bot:
        print("❌ Cannot start Telegram bot: TELEGRAM_BOT_TOKEN is not set.")
        sys.exit(1)
    print("🤖 Starting Telegram Bot polling...")
    bot.run_polling()


async def run_all_services():
    """Runs Web Server and Telegram Bot concurrently in the same process."""
    bot = create_bot_app()
    config = uvicorn.Config(fastapi_app, host=HOST, port=PORT, log_level="info")
    server = uvicorn.Server(config)

    tasks = [asyncio.create_task(server.serve())]

    if bot:
        print("🤖 Telegram Bot enabled and starting...")
        await bot.initialize()
        await bot.start()
        await bot.updater.start_polling()
    else:
        print("ℹ️ Telegram Bot disabled (Set TELEGRAM_BOT_TOKEN to enable).")

    try:
        await asyncio.gather(*tasks)
    finally:
        if bot and bot.updater and bot.updater.running:
            await bot.updater.stop()
            await bot.stop()
            await bot.shutdown()


def main():
    parser = argparse.ArgumentParser(
        description="Wayback Machine Website Cloner & Telegram On-Demand Host"
    )
    subparsers = parser.add_subparsers(dest="command")

    # Clone
    clone_p = subparsers.add_parser("clone", help="Clone a website")
    clone_p.add_argument("url", help="Target URL (e.g. https://example.com)")
    clone_p.add_argument("--depth", type=int, default=1, help="Crawl depth (0=single page, 1=depth 1)")
    clone_p.add_argument("--pages", type=int, default=30, help="Max pages limit")

    # List
    subparsers.add_parser("list", help="List all cloned snapshot projects")

    # Host / Unhost
    host_p = subparsers.add_parser("host", help="Host a cloned project")
    host_p.add_argument("project_id", help="Project ID")

    unhost_p = subparsers.add_parser("unhost", help="Stop hosting a project")
    unhost_p.add_argument("project_id", help="Project ID")

    # Export
    zip_p = subparsers.add_parser("export-zip", help="Export project as ZIP")
    zip_p.add_argument("project_id", help="Project ID")

    html_p = subparsers.add_parser("export-html", help="Export project as self-contained HTML")
    html_p.add_argument("project_id", help="Project ID")

    # Run services
    subparsers.add_parser("server", help="Run FastAPI web dashboard & archive viewer")
    subparsers.add_parser("bot", help="Run Telegram Bot")
    subparsers.add_parser("all", help="Run both Web Server and Telegram Bot")

    args = parser.parse_args()

    if args.command == "clone":
        asyncio.run(run_clone_cli(args.url, args.depth, args.pages))
    elif args.command == "list":
        list_projects_cli()
    elif args.command == "host":
        asyncio.run(run_host_cli(args.project_id))
    elif args.command == "unhost":
        asyncio.run(run_unhost_cli(args.project_id))
    elif args.command == "export-zip":
        run_export_zip(args.project_id)
    elif args.command == "export-html":
        run_export_html(args.project_id)
    elif args.command == "server":
        run_web_server()
    elif args.command == "bot":
        run_bot_service()
    elif args.command == "all":
        asyncio.run(run_all_services())
    else:
        # Default behavior: run all
        asyncio.run(run_all_services())


if __name__ == "__main__":
    main()

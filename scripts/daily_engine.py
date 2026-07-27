"""Print the current daily queue without the full CLI parser."""

from outreach_os.config import discover_project_root, load_config
from outreach_os.services.queue import get_today_queue


if __name__ == "__main__":
    root = discover_project_root()
    config = load_config(root)
    queue = get_today_queue(root / config.paths.database, limit=25)
    print(f"Pending tasks: {len(queue)}")
    for item in queue:
        print(f"{item.task_id[:8]} | {item.account_name} | {item.contact_name} | {item.priority_bucket}")

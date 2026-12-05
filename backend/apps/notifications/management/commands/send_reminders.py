"""Evaluate learners and create due in-app reminders.

Safe to run repeatedly and often: eligibility is gated on each learner's
local weekday + preferred time, and per-category dedupe keys/cooldowns
make repeat runs idempotent.

Manual dev usage::

    python manage.py send_reminders            # create due reminders
    python manage.py send_reminders --dry-run  # report eligibility only
    python manage.py send_reminders --user <uuid>

Scheduling (no Celery/Redis — AGENTS.md §3): invoke periodically from
cron/systemd, e.g. hourly::

    0 * * * * cd /path/to/backend && .venv/bin/python manage.py send_reminders

Hourly is frequent enough: each learner only receives reminders once
their local preferred time has passed on a selected weekday.
"""

import logging

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.notifications import reminders

logger = logging.getLogger(__name__)
User = get_user_model()


class Command(BaseCommand):
    help = "Create due in-app reminders for learners (idempotent)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--user",
            dest="user_id",
            default=None,
            help="Limit the run to a single user id (debugging).",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Evaluate eligibility and report, but create nothing.",
        )
        parser.add_argument(
            "--verbose-users",
            action="store_true",
            help="Print a per-user eligibility line (ids only, no PII).",
        )

    def handle(self, *args, **options):
        qs = User.objects.filter(role="USER", is_active=True)
        if options["user_id"]:
            qs = qs.filter(pk=options["user_id"])

        dry_run = options["dry_run"]
        evaluated = created = deduplicated = failed = 0
        gate_counts: dict[str, int] = {}
        outcome_counts: dict[str, int] = {}

        for user in qs.iterator():
            evaluated += 1
            try:
                if dry_run:
                    # Evaluate inside a transaction we always roll back —
                    # reports exactly what a real run would have created.
                    with transaction.atomic():
                        report = reminders.evaluate_user_report(user)
                        transaction.set_rollback(True)
                else:
                    report = reminders.evaluate_user_report(user)
            except Exception:
                failed += 1
                # Log the id only — never user content (AGENTS.md §12).
                logger.exception("Reminder evaluation crashed: user=%s", user.pk)
                continue

            created += len(report["created"])
            if report["gate"]:
                gate_counts[report["gate"]] = gate_counts.get(report["gate"], 0) + 1
            for outcome in report["categories"].values():
                outcome_counts[outcome] = outcome_counts.get(outcome, 0) + 1
                if outcome == reminders.OUTCOME_DEDUPLICATED:
                    deduplicated += 1

            if options["verbose_users"] or dry_run:
                self._print_user(user, report, dry_run=dry_run)

        mode = "dry-run" if dry_run else "run"
        summary = (
            f"send_reminders[{mode}]: evaluated={evaluated} "
            f"notifications_created={created} dedupe_hits={deduplicated} "
            f"users_failed={failed}"
        )
        if gate_counts:
            gates = ", ".join(f"{k}={v}" for k, v in sorted(gate_counts.items()))
            summary += f" | gated: {gates}"
        if outcome_counts:
            outcomes = ", ".join(
                f"{k}={v}" for k, v in sorted(outcome_counts.items())
            )
            summary += f" | outcomes: {outcomes}"
        logger.info(summary)
        self.stdout.write(self.style.SUCCESS(summary))

    def _print_user(self, user, report: dict, *, dry_run: bool) -> None:
        """One line per user — ids and outcome strings only, no PII."""
        if report["gate"]:
            detail = f"gate={report['gate']}"
        else:
            cats = ", ".join(
                f"{name}:{outcome}" for name, outcome in report["categories"].items()
            )
            detail = cats or "no categories"
        would = "would-create" if dry_run else "created"
        count = len(report["created"])
        self.stdout.write(
            f"  user={user.pk} {would}={count} | {detail}"
        )

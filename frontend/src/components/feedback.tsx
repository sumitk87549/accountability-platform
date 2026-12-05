import type { LucideIcon } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { t } from "@/lib/i18n/messages/en";

/**
 * Standard empty state: optional icon, title, supporting copy and an
 * optional next action. Renders inside a Card for consistent surfaces.
 */
export function EmptyState({
  title,
  body,
  icon: Icon,
  action,
}: {
  title: string;
  body?: string;
  icon?: LucideIcon;
  action?: React.ReactNode;
}) {
  return (
    <Card>
      <CardContent className="flex flex-col items-center gap-4 py-12 text-center">
        {Icon && <Icon className="h-10 w-10 text-primary" aria-hidden />}
        <div className="space-y-1">
          <h2 className="text-lg font-semibold">{title}</h2>
          {body && (
            <p className="max-w-md text-sm text-muted-foreground">{body}</p>
          )}
        </div>
        {action}
      </CardContent>
    </Card>
  );
}

/**
 * Inner block of the standard load-failure state (message + retry).
 * Use directly inside an existing Card/section via ErrorStateBody;
 * use ErrorState for a standalone card-level failure.
 */
export function ErrorStateBody({
  message,
  onRetry,
  retrying,
}: {
  message: string;
  onRetry: () => void;
  retrying?: boolean;
}) {
  return (
    <div className="flex flex-col items-start gap-3 py-2">
      <p className="text-sm text-muted-foreground">{message}</p>
      <Button variant="outline" size="sm" onClick={onRetry} disabled={retrying}>
        {retrying ? t("common.loading") : t("common.retry")}
      </Button>
    </div>
  );
}

/**
 * Standard load-failure state: message + retry button inside a Card.
 */
export function ErrorState(props: {
  message: string;
  onRetry: () => void;
  retrying?: boolean;
}) {
  return (
    <Card>
      <CardContent className="py-6">
        <ErrorStateBody {...props} />
      </CardContent>
    </Card>
  );
}

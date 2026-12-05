"use client";

import Link from "next/link";
import { useState } from "react";

import { ErrorState } from "@/components/feedback";
import { PageHeader } from "@/components/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { useAdminMentors, useAdminUsers, useCreateMentor } from "@/features/admin/hooks";
import { t } from "@/lib/i18n/messages/en";
import { roleLabel } from "@/lib/roles";
import { cn } from "@/lib/utils";

function UsersPanel({ pacePartnerId, onClearPacePartner }: {
  pacePartnerId?: string;
  onClearPacePartner?: () => void;
}) {
  const [role, setRole] = useState<string>("");
  const query = useAdminUsers({
    ...(role ? { role } : {}),
    ...(pacePartnerId ? { mentor: pacePartnerId } : {}),
  });

  if (query.isLoading) {
    return (
      <Card aria-busy="true" aria-label={t("common.loading")}>
        <CardContent className="space-y-3 py-6">
          {[0, 1, 2].map((i) => (
            <Skeleton key={i} className="h-14 w-full" />
          ))}
        </CardContent>
      </Card>
    );
  }
  if (query.isError) {
    return <ErrorState message={t("admin.usersLoadError")} onRetry={() => query.refetch()} retrying={query.isFetching} />;
  }

  const users = query.data?.results ?? [];
  return (
    <Card>
      <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-3">
        <div>
          <CardTitle className="text-base">{t("admin.usersTitle")}</CardTitle>
        </div>
        <label className="flex items-center gap-2 text-sm text-muted-foreground">
          <select
            value={role}
            onChange={(e) => setRole(e.target.value)}
            className="flex h-9 w-auto rounded-md border border-input bg-card px-2 text-sm text-foreground shadow-sm transition-colors focus-visible:outline-2 focus-visible:outline-offset-0 focus-visible:outline-ring"
            aria-label={t("common.role")}
          >
            <option value="">{t("admin.filterAllRoles")}</option>
            <option value="USER">{t("admin.roleUser")}</option>
            <option value="SCRUM_MASTER">{t("admin.rolePacePartner")}</option>
            <option value="ADMIN">{t("admin.roleAdmin")}</option>
          </select>
        </label>
      </CardHeader>
      <CardContent>
        {pacePartnerId && (
          <p className="mb-3 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
            {t("admin.filterByPacePartner")}{" "}
            <code className="rounded bg-muted px-1.5 py-0.5">{pacePartnerId}</code>
            <button
              type="button"
              onClick={onClearPacePartner}
              className="text-primary underline-offset-4 hover:underline"
            >
              {t("admin.clearFilter")}
            </button>
          </p>
        )}
        {users.length === 0 ? (
          <p className="text-sm text-muted-foreground">
            {t("admin.usersEmpty")}
          </p>
        ) : (
          <ul className="divide-y divide-border">
            {users.map((u) => (
              <li key={u.id}>
                <Link
                  href={`/admin/users/${u.id}`}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-md py-3 transition-colors hover:bg-muted/60 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
                >
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium">{u.email}</p>
                    <p className="truncate text-xs text-muted-foreground">
                      {[u.first_name, u.last_name].filter(Boolean).join(" ") ||
                        u.goal_title ||
                        "—"}
                    </p>
                  </div>
                  <div className="flex items-center gap-3 text-xs text-muted-foreground">
                    <Badge variant="secondary">{roleLabel(u.role)}</Badge>
                    <span className="hidden sm:inline">
                      {u.current_mentor_email ?? t("admin.noPacePartner")}
                    </span>
                  </div>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}

function PacePartnersPanel({ onShowLearners }: {
  onShowLearners: (pacePartnerId: string) => void;
}) {
  const pacePartners = useAdminMentors();
  const createPacePartner = useCreateMentor();
  const [email, setEmail] = useState("");
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [createdPassword, setCreatedPassword] = useState<string | null>(null);
  const [formError, setFormError] = useState(false);

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(false);
    setCreatedPassword(null);
    try {
      const result = await createPacePartner.mutateAsync({
        email,
        first_name: firstName,
        last_name: lastName,
      });
      setCreatedPassword(result.temporary_password);
      setEmail("");
      setFirstName("");
      setLastName("");
    } catch {
      setFormError(true);
    }
  };

  if (pacePartners.isLoading) {
    return (
      <Card aria-busy="true" aria-label={t("common.loading")}>
        <CardContent className="space-y-3 py-6">
          {[0, 1].map((i) => (
            <Skeleton key={i} className="h-14 w-full" />
          ))}
        </CardContent>
      </Card>
    );
  }
  if (pacePartners.isError) {
    return <ErrorState message={t("admin.pacePartnersLoadError")} onRetry={() => pacePartners.refetch()} retrying={pacePartners.isFetching} />;
  }

  const rows = pacePartners.data?.results ?? [];
  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
      <Card>
        <CardHeader>
          <CardTitle className="text-base">{t("admin.pacePartnersTitle")}</CardTitle>
        </CardHeader>
        <CardContent>
          {rows.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              {t("admin.pacePartnersEmpty")}
            </p>
          ) : (
            <ul className="divide-y divide-border">
              {rows.map((m) => (
                <li key={m.id} className="py-3 first:pt-0 last:pb-0">
                  <p className="text-sm font-medium">{m.email}</p>
                  <p className="text-xs text-muted-foreground">
                    {[m.first_name, m.last_name].filter(Boolean).join(" ") ||
                      m.bio ||
                      "—"}
                  </p>
                  <p className="mt-1 flex items-center gap-3 text-xs text-muted-foreground">
                    <span>
                      {m.assigned_count} {t("admin.assignedCount")}
                    </span>
                    {m.assigned_count > 0 && (
                      <button
                        type="button"
                        onClick={() => onShowLearners(m.id)}
                        className="text-primary underline-offset-4 hover:underline"
                      >
                        {t("admin.viewLearners")}
                      </button>
                    )}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">{t("admin.createTitle")}</CardTitle>
          <CardDescription>{t("admin.createHint")}</CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={onSubmit} className="space-y-4" noValidate>
            <div className="space-y-2">
              <Label htmlFor="pacePartner-email">{t("auth.email")}</Label>
              <Input
                id="pacePartner-email"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </div>
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div className="space-y-2">
                <Label htmlFor="pacePartner-first">{t("admin.firstName")}</Label>
                <Input
                  id="pacePartner-first"
                  value={firstName}
                  onChange={(e) => setFirstName(e.target.value)}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="pacePartner-last">{t("admin.lastName")}</Label>
                <Input
                  id="pacePartner-last"
                  value={lastName}
                  onChange={(e) => setLastName(e.target.value)}
                />
              </div>
            </div>
            {formError && (
              <p className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
                {t("admin.createError")}
              </p>
            )}
            {createdPassword && (
              <div className="rounded-md bg-primary/10 px-3 py-2 text-sm">
                <p className="font-medium">{t("admin.createdTitle")}</p>
                <p className="mt-1 text-xs text-muted-foreground">
                  {t("admin.tempPasswordHint")}
                </p>
                <code className="mt-1 block rounded bg-card px-2 py-1 font-mono text-xs">
                  {createdPassword}
                </code>
              </div>
            )}
            <Button type="submit" disabled={createPacePartner.isPending || !email}>
              {createPacePartner.isPending ? t("admin.creating") : t("admin.create")}
            </Button>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}

export function AdminDashboard() {
  const [tab, setTab] = useState<"users" | "pacePartners">("users");
  const [pacePartnerFilter, setPacePartnerFilter] = useState<string | undefined>();

  const showLearners = (pacePartnerId: string) => {
    setPacePartnerFilter(pacePartnerId);
    setTab("users");
  };

  return (
    <div className="space-y-6">
      <PageHeader title={t("admin.title")} description={t("admin.subtitle")} />
      <div className="flex gap-2" role="tablist">
        {(["users", "pacePartners"] as const).map((key) => (
          <Button
            key={key}
            role="tab"
            aria-selected={tab === key}
            variant={tab === key ? "default" : "outline"}
            size="sm"
            onClick={() => setTab(key)}
          >
            {key === "users" ? t("admin.tabUsers") : t("admin.tabPacePartners")}
          </Button>
        ))}
      </div>
      <div className={cn(tab !== "users" && "hidden")} role="tabpanel">
        <UsersPanel
          pacePartnerId={pacePartnerFilter}
          onClearPacePartner={() => setPacePartnerFilter(undefined)}
        />
      </div>
      <div className={cn(tab !== "pacePartners" && "hidden")} role="tabpanel">
        <PacePartnersPanel onShowLearners={showLearners} />
      </div>
    </div>
  );
}

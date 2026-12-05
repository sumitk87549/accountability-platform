"use client";

import { useState } from "react";

import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { t } from "@/lib/i18n/messages/en";

import { OverviewTab } from "./tabs/overview-tab";
import { MyLearningTab } from "./tabs/my-learning-tab";
import { AccountabilityTab } from "./tabs/accountability-tab";

export function LearnerDashboard() {
  const [activeTab, setActiveTab] = useState("overview");

  return (
    <Tabs value={activeTab} onValueChange={setActiveTab}>
      <TabsList className="w-full justify-start border-b border-border bg-transparent p-0">
        <TabsTrigger
          value="overview"
          className="rounded-none border-b-2 border-transparent px-4 py-3 data-[state=active]:border-primary data-[state=active]:bg-transparent data-[state=active]:shadow-none"
        >
          {t("dashboard.tabs.overview")}
        </TabsTrigger>
        <TabsTrigger
          value="learning"
          className="rounded-none border-b-2 border-transparent px-4 py-3 data-[state=active]:border-primary data-[state=active]:bg-transparent data-[state=active]:shadow-none"
        >
          {t("dashboard.tabs.myLearning")}
        </TabsTrigger>
        <TabsTrigger
          value="accountability"
          className="rounded-none border-b-2 border-transparent px-4 py-3 data-[state=active]:border-primary data-[state=active]:bg-transparent data-[state=active]:shadow-none"
        >
          {t("dashboard.tabs.accountability")}
        </TabsTrigger>
      </TabsList>

      <TabsContent value="overview" className="mt-6">
        <OverviewTab />
      </TabsContent>

      <TabsContent value="learning" className="mt-6">
        <MyLearningTab />
      </TabsContent>

      <TabsContent value="accountability" className="mt-6">
        <AccountabilityTab />
      </TabsContent>
    </Tabs>
  );
}

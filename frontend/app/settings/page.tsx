import { PageHeader } from "@/components/page-header";
import { SettingsPanel } from "@/features/settings/settings-panel";

export const metadata = { title: "Settings" };

export default function Page() {
  return (
    <>
      <PageHeader
        title="Settings"
        description="Access token, feature status, your stored data, and backups."
      />
      <SettingsPanel />
    </>
  );
}

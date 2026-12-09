import { PageHeader } from "@/components/page-header";
import { PlatformList } from "@/features/platforms/platform-list";

export const metadata = { title: "Platforms" };

export default function PlatformsPage() {
  return (
    <>
      <PageHeader
        title="Platforms"
        description="Survey platforms you use and what is actually known about integrating with each. Automatic modes appear only for integrations with verified code."
      />
      <PlatformList />
    </>
  );
}

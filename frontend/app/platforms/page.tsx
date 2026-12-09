import { PageHeader } from "@/components/page-header";
import { PlatformList } from "@/features/platforms/platform-list";

export const metadata = { title: "Platforms" };

export default function PlatformsPage() {
  return (
    <>
      <PageHeader
        title="Platforms"
        description="Survey platforms you use. Every platform is in manual mode until an integration is verified against the provider's terms."
      />
      <PlatformList />
    </>
  );
}

import { PageHeader } from "@/components/page-header";
import { ProfileManager } from "@/features/profile/profile-manager";

export const metadata = { title: "My Profile" };

export default function ProfilePage() {
  return (
    <>
      <PageHeader
        title="My Profile"
        description="Facts about you that you have checked are true, and what the AI may see."
      />
      <ProfileManager />
    </>
  );
}

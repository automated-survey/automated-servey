import { PageHeader } from "@/components/page-header";
import { EarningsPage } from "@/features/earnings/earnings-page";

export const metadata = { title: "Earnings" };

export default function Page() {
  return (
    <>
      <PageHeader
        title="Earnings"
        description="Rewards you recorded, what is confirmed, and what you took out. Estimates on surveys are not counted here."
      />
      <EarningsPage />
    </>
  );
}
